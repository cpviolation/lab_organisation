#!/bin/bash

# Resolve project root from this script location.
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$PROJECT_ROOT/.venv"
# Add this line specifically for Zsh themes
export VIRTUAL_ENV_PROMPT="lborg"

if [ ! -d "$VENV_DIR" ]; then
    set -e  # Enable strict error checking for the installation
    
    echo "Creating virtual environment..."
    python3 -m venv "$VENV_DIR" --prompt "$VIRTUAL_ENV_PROMPT"
    source "$VENV_DIR/bin/activate"
    
    pip install --upgrade pip
    pip install -e "$PROJECT_ROOT[dev,gui]"
    
    set +e  # Disable strict error checking after installation is successful
else
    source "$VENV_DIR/bin/activate"
    pip install -e "$PROJECT_ROOT[dev,gui]"
fi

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