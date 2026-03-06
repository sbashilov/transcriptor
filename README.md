# Python Voice Transcriber Agent

A lightweight Python voice recording and transcription application using faster-whisper. Records audio on hotkey press (Command+Shift) and sends transcribed text to the active window.

## Features

- **Hotkey Triggered Recording**: Press `Command+Shift` (⌘⇧) to start/stop recording by default
- **Local Offline Transcription**: Uses cached faster-whisper models (no internet required after setup)
- **Text Injection**: Automatically sends transcribed text to the active window
- **Fast Inference**: Loads model once, reuses for subsequent recordings
- **Cross-Platform Audio**: Uses PyAudio for reliable recording on macOS
- **Device Support**: CPU, CUDA, or Apple Silicon (MPS) acceleration

## Prerequisites

- Python 3.9+
- macOS (for text injection via osascript)
- PortAudio (installed via Homebrew: `brew install portaudio`)

## Setup

1. **Install dependencies** (choose one):

   **Option A: Using `uv` (recommended)**:
   ```bash
   uv venv
   uv sync
   ```

   **Option B: Using `pip`**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -e .
   ```

2. **Download and cache models** (one-time setup):
   ```bash
   cp .env.example .env
   ./setup.sh
   ```
   
   This downloads the Whisper model to the local `models/` directory. The default model is `small`; you can change this in `.env` before running setup. Available models: tiny, small, base, medium, large. See [faster-whisper models](https://huggingface.co/collections/Systran/faster-whisper) for details.

3. **Configure (optional)**:
   Edit `.env` to customize:
   - `FW_MODEL`: Model size (default: small)
   - `FW_DEVICE`: cpu, mps (Apple Silicon), or cuda
   - `FW_COMPUTE`: int8 or float16 for faster inference
   - `FW_OFFLINE`: true to use only cached models

## Usage

```bash
./run.sh
```

The app will start listening for the hotkey. By default press `Command+Shift` (⌘⇧) to record, then release to stop and transcribe. The text will appear in the active window automatically.

### Customizing the hotkey

You can override the recording hotkey combination by setting the `RECORD_HOTKEY`
environment variable before launching the application. The value should be a `+`
separated list of key names. Examples (macOS-centric):

```bash
# Use Option+R instead of Command+Shift
RECORD_HOTKEY="alt+r" ./run.sh

# Use Command+Option+T
RECORD_HOTKEY="cmd+alt+t" ./run.sh

# Single-key trigger (just "f9")
RECORD_HOTKEY="f9" ./run.sh
```

Valid tokens are the names of `pynput.keyboard.Key` members (`cmd`, `ctrl`,
`shift`, `alt`, `option`, `f1`–`f12`, etc.) or regular characters. Case is ignored.
The application logs the configured combination on startup.

If `RECORD_HOTKEY` is not set, the default is `cmd+shift`.

### Example Workflow

1. Open Terminal with Claude CLI
2. Press `Command+Shift` (⌘⇧)
3. Speak your message
4. Release any key
5. Text appears in the terminal (you can press Enter to send)

## Environment Variables

```dotenv
# Model configuration
FW_MODEL=small              # Model size: tiny, small, base, medium, large
FW_DEVICE=cpu               # Device: cpu, mps (Apple Silicon), cuda
FW_COMPUTE=int8             # Optional: int8, float16 for faster inference
FW_OFFLINE=true             # true = offline only (cached models)

# Optional
FW_LANG=en                  # Language code for transcription
```

## Offline Operation

By default, the app runs in **offline mode** (`FW_OFFLINE=true`). This means:
- No internet connection required after initial setup
- Models are cached in the `models/` directory
- If models are missing, the app will error and tell you to run `./setup.sh`

To allow online model downloads (not recommended), set `FW_OFFLINE=false` in `.env`.

## Architecture

- **Recording**: PyAudio streams 44.1kHz mono PCM16 to a buffer
- **Hotkey**: pynput listens for simultaneous key combinations (default: Command+Shift)
- **Transcription**: faster-whisper transcribes locally using cached models
- **Text Injection**: osascript sends text via keystroke to active window
- **File Cleanup**: Temporary WAV files are deleted after transcription

## Troubleshooting

### "No models found" error
Run `./setup.sh` to download and cache models to the `models/` directory.

### Hotkey not working
Check that the app has input monitoring permissions (macOS: System Settings → Privacy & Security → Input Monitoring).

### Slow transcription on first run
The model loads and caches on first use (~10-30s depending on model size). Subsequent recordings are faster.

### Text not appearing in window
Ensure the target application is active and has text input focus. The osascript keystroke command simulates keyboard input.

## Files

- `main.py`: Main application logic
- `setup.sh`: Script to download and cache models
- `run.sh`: Launcher script with venv activation
- `.env.example`: Configuration template
- `pyproject.toml`: Project metadata
- `uv.lock`: Locked dependency versions for `uv`
- `models/`: Local model cache (created during setup)
