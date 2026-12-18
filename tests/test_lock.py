import json
from datetime import datetime, timedelta

import pytest

from labcourse import lock
from labcourse.config import load_config
from labcourse.lock import Machine

A = Machine("a" * 32, "studio")
B = Machine("b" * 32, "casa")
T0 = datetime(2026, 11, 26, 9, 0)


def test_this_machine_is_stable(tmp_path, monkeypatch):
    monkeypatch.setenv("LABCOURSE_HOME", str(tmp_path / "home"))
    first = lock.this_machine()
    assert first == lock.this_machine() and len(first.id) == 32 and first.name


def test_lock_between_two_computers(tmp_path):
    db = tmp_path / "lab.db"
    assert lock.other_user(db, A) is None
    lock.acquire(db, A, T0)
    assert lock.other_user(db, A, T0) is None                   # our own lock
    other = lock.other_user(db, B, T0 + timedelta(minutes=1))
    assert other is not None and other.machine_name == "studio"
    assert lock.other_user(db, B, T0 + lock.STALE_AFTER + timedelta(minutes=1)) is None  # stale

    # refreshing keeps "since" and is throttled
    lock.acquire(db, A, T0 + timedelta(minutes=1))
    assert lock.read(db).seen == T0.isoformat()
    lock.acquire(db, A, T0 + timedelta(minutes=10))
    assert lock.read(db).since == T0.isoformat() and lock.read(db).seen == (T0 + timedelta(minutes=10)).isoformat()

    # B takes over; A's release does not remove B's lock
    lock.acquire(db, B, T0 + timedelta(hours=1))
    assert lock.other_user(db, A, T0 + timedelta(hours=1)).machine_name == "casa"
    lock.release(db, A)
    assert lock.read(db).machine_id == B.id
    lock.release(db, B)
    assert not lock.lock_path(db).exists()


def test_unreadable_lock_is_ignored(tmp_path):
    db = tmp_path / "lab.db"
    lock.lock_path(db).write_text("not json")
    assert lock.other_user(db, A) is None
    lock.lock_path(db).write_text(json.dumps({"machine_id": "x"}))
    assert lock.other_user(db, A) is None


def test_config_paths_expand_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "me"))
    monkeypatch.setenv("LAB_DRIVE", str(tmp_path / "drive"))
    toml = tmp_path / "course.toml"
    toml.write_text('database = "~/Drive/lab/lab.db"\nbackup_dir = "$LAB_DRIVE/backups"\n')
    cfg = load_config(toml)
    assert cfg.database == tmp_path / "me" / "Drive" / "lab" / "lab.db"
    assert cfg.backup_dir == tmp_path / "drive" / "backups"
    assert cfg.output_dir == tmp_path / "output"   # relative paths: next to course.toml, as before


def test_cli_warns_when_in_use_elsewhere(tmp_path, monkeypatch, fx):
    import shutil

    from test_legacy_and_cli import ok
    from typer.testing import CliRunner
    from labcourse.cli import app
    monkeypatch.chdir(tmp_path)
    for f in fx.iterdir():
        shutil.copy(f, tmp_path / f.name)
    runner = CliRunner()
    assert runner.invoke(app, ["init"]).exit_code == 0
    ok(runner, "cohort", "import", "students_2025.json")
    assert "another computer" not in ok(runner, "students", "list")
    lock.acquire(load_config(tmp_path / "course.toml").database, B)
    assert "in use on another computer (casa" in ok(runner, "students", "list")


def test_config_unset_variable_is_an_error(tmp_path, monkeypatch):
    monkeypatch.delenv("LAB_DRIVE", raising=False)
    toml = tmp_path / "course.toml"
    toml.write_text('database = "$LAB_DRIVE/lab/lab.db"\n')
    with pytest.raises(ValueError, match="LAB_DRIVE.*not set"):
        load_config(toml)


def test_missing_database_folder(tmp_path):
    from labcourse.config import missing_database_folder
    toml = tmp_path / "course" / "course.toml"
    toml.parent.mkdir()
    toml.write_text(f'database = "{tmp_path}/drive/lab/lab.db"\n')
    assert missing_database_folder(load_config(toml)) == tmp_path / "drive" / "lab"
    (tmp_path / "drive" / "lab").mkdir(parents=True)
    assert missing_database_folder(load_config(toml)) is None
    toml.write_text('database = "data/new/lab.db"\n')   # inside the course folder: created
    assert missing_database_folder(load_config(toml)) is None


def test_cli_stops_when_database_folder_is_missing(tmp_path, monkeypatch):
    from typer.testing import CliRunner
    from labcourse.cli import app
    (tmp_path / "course").mkdir()
    monkeypatch.chdir(tmp_path / "course")
    (tmp_path / "course" / "course.toml").write_text(f'database = "{tmp_path}/drive/lab.db"\n')
    for command in (["cohort", "list"], ["backup"]):
        result = CliRunner().invoke(app, command)
        assert result.exit_code == 1, command
        assert "database folder does not exist" in result.output
    assert not (tmp_path / "drive").exists()


def test_gui_stops_when_port_is_busy(tmp_path, monkeypatch):
    import socket

    from typer.testing import CliRunner
    from labcourse import cli
    monkeypatch.chdir(tmp_path)
    (tmp_path / "course.toml").write_text('database = "data/lab.db"\n')
    monkeypatch.setattr("subprocess.run", lambda *a, **k: pytest.fail("streamlit started"))
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        assert cli.port_in_use(port)
        result = CliRunner().invoke(cli.app, ["gui", "--port", str(port), "--no-browser"])
    assert result.exit_code == 1
    assert f"port {port} is already in use" in result.output
    assert not cli.port_in_use(port)
