#!/bin/bash
set -e

# Setup script to download Whisper models for offline use

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODELS_DIR="$SCRIPT_DIR/models"

# Load .env if it exists
if [ -f "$SCRIPT_DIR/.env" ]; then
    export $(cat "$SCRIPT_DIR/.env" | grep -v '#' | xargs)
fi

MODEL_NAME="${FW_MODEL:-small}"
DEVICE="${FW_DEVICE:-cpu}"

echo "Setting up local Whisper models..."
echo "Model directory: $MODELS_DIR"
echo "Model: $MODEL_NAME"
echo "Device: $DEVICE"

# Create models directory
mkdir -p "$MODELS_DIR"

# Activate virtual environment if it exists
if [ -f "$SCRIPT_DIR/.venv/bin/activate" ]; then
    source "$SCRIPT_DIR/.venv/bin/activate"
fi

# Download the model using faster-whisper
python3 << 'EOF'
import os
import sys
from faster_whisper import WhisperModel

script_dir = os.path.dirname(os.path.abspath(__file__))
models_dir = os.path.join(script_dir, "models")
model_name = os.environ.get("FW_MODEL", "small")
device = os.environ.get("FW_DEVICE", "cpu")

os.makedirs(models_dir, exist_ok=True)

print(f"Downloading model '{model_name}' to {models_dir}...")
try:
    model = WhisperModel(
        model_name,
        device=device,
        download_root=models_dir,
        local_files_only=False  # Allow download during setup
    )
    print(f"✓ Model '{model_name}' downloaded successfully!")
    print(f"✓ Models are now cached in {models_dir}")
    print(f"✓ The app will work offline (FW_OFFLINE=true)")
except Exception as e:
    print(f"✗ Error downloading model: {e}", file=sys.stderr)
    sys.exit(1)
EOF

echo "Setup complete! You can now run './run.sh' for offline transcription."
