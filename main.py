#!/usr/bin/env python3
import os
import sys
import threading
import subprocess
import tempfile
import time
import pyaudio
import wave
from pynput import keyboard
from pynput.keyboard import Controller, Key
from faster_whisper import WhisperModel
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configuration
SAMPLE_RATE = 44100
CHANNELS = 1
CHUNK = 1024
FORMAT = pyaudio.paInt16

# Hotkey configuration. Provide a string like "cmd+shift" via
# the RECORD_HOTKEY environment variable or modify the default below.
# Valid tokens are the names of pynput.keyboard.Key members (ctrl,
# shift, alt, cmd, etc.) or single characters. Case is ignored.
DEFAULT_HOTKEY = "cmd+shift"

# Global state
recording = False
frames = []
audio_interface = None
stream = None
hotkey_pressed = False
model = None
pressed_keys = set()  # Track currently pressed keys

# Populated during startup
hotkey_combo = set()


def init_audio():
    """Initialize PyAudio interface."""
    global audio_interface, stream
    audio_interface = pyaudio.PyAudio()
    stream = audio_interface.open(
        format=FORMAT,
        channels=CHANNELS,
        rate=SAMPLE_RATE,
        input=True,
        frames_per_buffer=CHUNK,
        stream_callback=audio_callback
    )


def audio_callback(in_data, frame_count, time_info, status):
    """Callback for audio stream."""
    global recording, frames
    if recording:
        frames.append(in_data)
    return (in_data, pyaudio.paContinue)


def save_wav(filepath, frames):
    """Save audio frames to WAV file."""
    with wave.open(filepath, 'wb') as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(audio_interface.get_sample_size(FORMAT))
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b''.join(frames))
    logger.info(f"Recording saved to {filepath}")


def transcribe_audio(filepath):
    """Transcribe audio file using faster-whisper."""
    global model
    if model is None:
        model_name = os.environ.get("FW_MODEL", "small")
        device = os.environ.get("FW_DEVICE", "cpu")
        compute_type = os.environ.get("FW_COMPUTE", None)
        
        # Use local models directory for offline operation
        models_dir = os.path.join(os.path.dirname(__file__), "models")
        os.makedirs(models_dir, exist_ok=True)
        
        kwargs = {
            "download_root": models_dir,
            "local_files_only": os.environ.get("FW_OFFLINE", "true").lower() == "true"
        }
        if compute_type:
            kwargs["compute_type"] = compute_type
        
        logger.info(f"Loading whisper model: {model_name} on device: {device} from {models_dir}")
        model = WhisperModel(model_name, device=device, **kwargs)
    
    logger.info(f"Transcribing {filepath}")
    segments, info = model.transcribe(filepath, beam_size=5)
    text = "".join([seg.text for seg in segments]).strip()
    return text


def copy_to_clipboard(text):
    """Copy text to the clipboard on macOS."""
    subprocess.run(['pbcopy'], input=text.encode('utf-8'), check=True)


def send_text_to_window(text):
    """Send text to active window using clipboard paste.
    
    Copies text to clipboard via pbcopy and sends Cmd+V using physical key press,
    which is keyboard-layout independent.
    """
    if not text:
        return

    try:
        # Copy to clipboard via pbcopy
        copy_to_clipboard(text)
        
        # Send Cmd+V using physical key press (layout-independent)
        time.sleep(0.1)  # Small delay to ensure clipboard is ready
        controller = Controller()
        controller.press(Key.cmd)
        controller.press('v')
        controller.release('v')
        controller.release(Key.cmd)
        logger.info("Text pasted into active window via Cmd+V")
        
    except Exception as e:
        logger.error(f"Failed to paste text: {e}")


def normalize_key(key):
    """Return a normalized string for a pynput key or character."""
    if isinstance(key, keyboard.Key):
        # use the name property which is like 'ctrl_l', 'shift', etc.
        name = key.name or str(key)
        # drop trailing _l/_r for left/right variants
        name = name.replace("_l", "").replace("_r", "")
        return name.lower()
    elif hasattr(key, 'char') and key.char:
        return key.char.lower()
    else:
        return str(key).lower()


def on_press(key):
    """Handle hotkey press."""
    global recording, frames, hotkey_pressed, pressed_keys
    try:
        normalized = normalize_key(key)
        pressed_keys.add(normalized)

        # If all required keys are currently pressed, start recording.
        if not hotkey_pressed and hotkey_combo and pressed_keys >= hotkey_combo:
            hotkey_pressed = True
            recording = True
            frames = []
            stream.start_stream()
            logger.info(f"Recording started ({'+'.join(sorted(hotkey_combo))})")
    except Exception:
        pass


def on_release(key):
    """Handle hotkey release."""
    global recording, hotkey_pressed, frames, pressed_keys
    try:
        normalized = normalize_key(key)
        pressed_keys.discard(normalized)

        # If any key of the combo is released while we were recording,
        # stop the recording. It's enough that the released key is part
        # of the configured combo.
        if hotkey_pressed and normalized in hotkey_combo:
            hotkey_pressed = False
            recording = False
            stream.stop_stream()
            logger.info("Recording stopped")
            
            if frames:
                # Save and transcribe in a separate thread to avoid blocking
                threading.Thread(target=process_recording, args=(list(frames),), daemon=True).start()
    except Exception:
        pass


def process_recording(audio_frames):
    """Process recorded audio: save, transcribe, send to window."""
    try:
        # Create temporary WAV file
        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
            tmp_path = tmp.name
        
        save_wav(tmp_path, audio_frames)
        
        # Transcribe
        text = transcribe_audio(tmp_path)
        logger.info(f"Transcribed: {text}")
        
        # Send to window
        send_text_to_window(text)
        
        # Clean up
        os.remove(tmp_path)
        logger.info("Temporary file removed")
    except Exception as e:
        logger.error(f"Error processing recording: {e}")


def main():
    """Main function."""
    # Check if models are available when offline mode is enabled
    if os.environ.get("FW_OFFLINE", "true").lower() == "true":
        models_dir = os.path.join(os.path.dirname(__file__), "models")
        if not os.path.exists(models_dir) or not os.listdir(models_dir):
            logger.error(f"No models found in {models_dir}. Run './setup.sh' first to download models.")
            sys.exit(1)
    
    logger.info("Initializing audio recording...")
    init_audio()
    
    # Determine which combination will trigger recording.
    combo_str = os.environ.get("RECORD_HOTKEY", DEFAULT_HOTKEY)
    logger.info(f"Configured hotkey combination: {combo_str}")
    # Parse into a set of normalized tokens
    hotkey_combo.clear()
    for token in combo_str.split("+"):
        token = token.strip().lower()
        if token:
            hotkey_combo.add(token)
    
    logger.info(f"Hotkey listener started. Press {combo_str} to record.")
    
    try:
        # Use listener for hotkey (simpler than checking all keys)
        with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
            listener.join()
    except KeyboardInterrupt:
        logger.info("Exiting...")
    finally:
        if stream:
            stream.stop_stream()
            stream.close()
        if audio_interface:
            audio_interface.terminate()


if __name__ == "__main__":
    main()
