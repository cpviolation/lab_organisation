#!/bin/bash

# Resolve project root from this script location.
# BASH_SOURCE is empty in zsh; use the zsh equivalent there.
if [ -n "$ZSH_VERSION" ]; then
    eval 'SCRIPT_PATH="${(%):-%x}"'
else
    SCRIPT_PATH="${BASH_SOURCE[0]}"
fi
PROJECT_ROOT="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
VENV_DIR="$PROJECT_ROOT/.venv"
# Add this line specifically for Zsh themes
export VIRTUAL_ENV_PROMPT="lborg"

# This script is sourced, so use `return` (not `exit` or `set -e`) on failure
# to stop without closing the user's shell.
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment..."
    python3 -m venv "$VENV_DIR" --prompt "$VIRTUAL_ENV_PROMPT" \
        || { echo "Failed to create virtual environment." >&2; return 1; }
    source "$VENV_DIR/bin/activate" || return 1
    pip install --upgrade pip || { echo "Failed to upgrade pip." >&2; return 1; }
else
    source "$VENV_DIR/bin/activate" || return 1
fi

pip install -e "${PROJECT_ROOT}[dev,gui]" \
    || { echo "Failed to install the project." >&2; return 1; }

export VIRTUAL_ENV="$VENV_DIR"
export PATH="$VENV_DIR/bin:$PATH"

# LAB_DRIVE (used by course.toml) = the "My Drive" folder of Google Drive for desktop,
# whatever its name in the language of this computer. Set it in ~/.zshrc to choose it yourself.
if [ -z "$LAB_DRIVE" ]; then
    drives="$(find "$HOME/Library/CloudStorage" -mindepth 2 -maxdepth 2 -type d \
        \( -name "My Drive" -o -name "Il mio Drive" \) 2>/dev/null)"
    if [ -n "$drives" ] && [ "$(printf '%s\n' "$drives" | wc -l)" -eq 1 ]; then
        export LAB_DRIVE="$drives"
        echo "LAB_DRIVE=$LAB_DRIVE"
    elif [ -n "$drives" ]; then
        echo "Warning: several Google Drive folders found, set LAB_DRIVE in ~/.zshrc:"
        printf '  %s\n' "$drives"
    else
        echo "Warning: Google Drive folder not found, set LAB_DRIVE in ~/.zshrc."
    fi
fi

echo "Environment ($VIRTUAL_ENV_PROMPT) is ready."