#!/bin/bash

# Configuration
VENV_DIR=".venv"
APP_FILE="app.py" # Use main.py for CLI version if preferred

# Navigate to the script's directory
cd "$(dirname "$0")"

# Check for virtual environment
if [ ! -d "$VENV_DIR" ]; then
    echo "Virtual environment '$VENV_DIR' not found."
    if [ -d "venv" ]; then
        VENV_DIR="venv"
        echo "Found 'venv' directory, using that instead."
    else
        echo "Please ensure a virtual environment exists in .venv or venv."
        exit 1
    fi
fi

# Activate virtual environment
source "$VENV_DIR/bin/activate"

# Run the application
echo "Starting YouTube Downloader..."
python "$APP_FILE"
