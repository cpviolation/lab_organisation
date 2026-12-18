# Lab Organisation

Tools to run a university lab course: load students from the e-learning export, split them into
groups, track attendance, record exam and report marks, and print signature sheets and reports.

Everything lives in one local SQLite database (`data/lab.db` by default). Student data is personal
data: `data/` and `output/` are git-ignored and must never be committed.

## Installation

```bash
source setup.sh          # creates .venv, installs the package and the `lab` command
```

or manually:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
```

PDF output needs `pdflatex` (TeX Live / MacTeX).

## Setup for a course

```bash
lab init                 # writes course.toml and creates the database
```

Edit `course.toml`: course title, `default_cohort`, attendance rules (minimum fraction, hour cap,
codes counted as present), exam rules (written pass mark, best/latest policy, report grade scale),
and the column names of the Excel attendance register. All commands read `course.toml` from the
current folder; use `lab -c path/to/course.toml ...` or `LAB_CONFIG` otherwise.

## Workflow

Every command that writes takes `--dry-run` (show what would change, write nothing), `-v` (list every
change) and `--strict` (write nothing if any row has a problem). A timestamped backup of the database
is made in `data/backups/` before each write. Imports are idempotent: re-running one after the
source changes only applies the differences.

```bash
# students (matched on matricola; a student repeating the course gets a second enrolment)
lab cohort import data/raw/partecipanti.json --cohort 2025/26 --dry-run
lab cohort import data/raw/partecipanti.json --cohort 2025/26

# groups: JSON/CSV/XLSX with `gruppo` and either `matricola` or `nome` + `cognome`
# (names are matched within the cohort, ignoring case, accents and apostrophes)
lab groups assign data/raw/gruppi.json
lab groups show

# lesson dates and hours: {"2025-10-01": 4, ...}
lab sessions add data/raw/date.json

# attendance from the Excel register (P/A/R/G per date column) or JSON
lab attendance import data/raw/registro.xlsx
lab attendance report                     # terminal table
lab attendance report --format pdf        # also csv, xlsx

# signature sheet for a lesson
lab sheet signature --date 2025-10-01

# marks
lab exams import data/raw/scritto.json --kind written   # {"2026-01-20": {"<matricola>": "27"}}
lab exams import data/raw/relazioni.json --kind report  # {"2025-12-01": {"<gruppo>": {"Pendolo": "B+"}}}
lab exams import data/raw/orale.json --kind oral
lab exams eligible                        # admitted to the oral; --all to include the others
lab exams eligible --format xlsx          # for the department office
lab exams eligible -m 100001 100002       # only these students, searched in every cohort
lab exams eligible --cohort all           # every cohort (ids not found are reported as warnings)

# written appelli: registered students and their marks
lab appelli import data/raw/iscritti_esse3.xlsx          # Esse3/e-learning list (XLSX, XLS, CSV), with or
lab appelli import data/raw/exams_20261117.json          #   without marks, or the results JSON
lab appelli add --date 2026-11-17 -m 100001 100002       # register by hand (also `lab appelli remove`)
lab appelli list
lab appelli show                                         # summary of the latest appello (-d for another)
lab appelli show -f pdf                                  # printable summary
lab appelli show --oral -f pdf                           # oral exam sheet: admitted students only

lab students search --surname dangelo
lab students list --format csv
```

An appello keeps every registered student, also those who are not in the database
(other turni or years): their name and mark come from the imported list. Marks of
students in the database are also stored as written results, so they count for the
admission to the oral. In an Esse3 export the header row is found automatically and
words such as *Assente*, *Ritirato*, *Respinto* and *30 e lode* are understood; the appello
date is taken from the title block or the file name, or given with `--date`.

Marks are stored as written: numbers 0–30, `30L` (cum laude), `A` (absent), `R` (withdrawn),
`I` (insufficient). Every exam sitting is kept; `exams.written_policy` decides whether the best or the
most recent paper counts. Report grades are copied to each group member when imported, so a later
group change does not alter grades already earned.

Attendance fraction = hours attended (codes in `present_codes`) / hours of the sessions held so far,
with the denominator capped at `max_counted_hours`.

## Graphical interface

```bash
lab gui
```

opens the browser on a local page (http://localhost:8501) with the same functions as the command
line: student lists and search across cohorts, imports with preview (nothing is written until you
press *Importa*; a backup is made first), lessons, attendance with the students below the minimum
highlighted, signature sheets and attendance PDFs, students admitted to the oral, appelli, and CSV/Excel
downloads. The *Statistiche* page shows mark distributions per cohort, results per appello (also
against the time since the end of the lessons), correlations between written, oral, reports and
attendance, and how long students wait before the written and the oral exam; the same numbers are
available in Python from `labcourse.stats`. It reads `course.toml` from the current folder (or `-c`/`LAB_CONFIG`). Stop it with
Ctrl+C. It needs `streamlit`, installed by `setup.sh` or `pip install -e '.[gui]'`.

## Sharing the database between computers

The database is a single SQLite file, so it can live in a folder synced by Google Drive (use the
institutional Drive: it holds students' personal data). The sync cannot merge changes made on two
computers, so **use one computer at a time**: close the GUI and let Drive finish syncing before
opening it on the other computer.

- In Google Drive for desktop, use *Mirror files* or make the folder *Available offline*.
- Point `course.toml` to the file; `~` and environment variables are expanded, so the same
  `course.toml` works on computers with different home folders and Drive languages
  (*My Drive* / *Il mio Drive*):
  ```toml
  database = "$LAB_DRIVE/LaboratorioI/data/lab.db"
  ```
  `source setup.sh` sets `LAB_DRIVE` to the Drive folder of the computer if it finds exactly one;
  otherwise (or to use `lab` without `setup.sh`) set it in `~/.zshrc`:
  ```bash
  export LAB_DRIVE="$HOME/Library/CloudStorage/GoogleDrive-<account>/My Drive"
  ```
- If the database folder does not exist (Drive not running, wrong path, `LAB_DRIVE` not set),
  `lab` and the GUI stop with an error instead of creating an empty database elsewhere.
- The GUI writes `lab.db.lock` next to the database. If another computer used the database in the
  last 12 hours, the GUI shows a warning and waits for confirmation before continuing (the `lab`
  command prints a warning). The lock is removed when the GUI stops. It is only as up to date as the
  sync: it protects against forgetting, not against using both computers at the same moment.

## Migrating from the old scripts

The previous `lborg` scripts have been removed (they are in the git history before this
version). To copy the data of their databases into the new one:

```bash
lab migrate-legacy --students data/students.db --attendance data/attendance.db \
                   --exams data/exams.db --dry-run
```

`dates_YYYY_YY.db` files next to `students.db` are picked up automatically (or pass
`--dates 2025/26=path/to/dates.db`). Duplicate student rows are merged. The migration is safe to
re-run. Check the dry-run output before running it for real.

## Development

```bash
pytest
```

Code layout (`src/labcourse/`): `db.py` schema and migrations, `marks.py` mark parsing, `rules.py`
attendance and eligibility rules (pure functions), `importers.py` file adapters with reconciliation,
`repo.py` data access, `analysis.py` report rows, `render.py` LaTeX (Jinja2 templates in
`templates/`) and CSV/XLSX output, `legacy.py` migration, `cli.py` the `lab` command.
