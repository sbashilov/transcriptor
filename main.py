#!/usr/bin/env python3
import os
import sys
import threading
import subprocess
import tempfile
import pyaudio
import wave
from pynput import keyboard
from faster_whisper import WhisperModel
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configuration
SAMPLE_RATE = 44100
CHANNELS = 1
CHUNK = 1024
FORMAT = pyaudio.paInt16

# Global state
recording = False
frames = []
audio_interface = None
stream = None
hotkey_pressed = False
model = None
pressed_keys = set()  # Track currently pressed keys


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


def send_text_to_window(text):
    """Send text to active window using osascript."""
    if not text:
        return
    
    # Escape quotes and backslashes for osascript
    text = text.replace("\\", "\\\\").replace('"', '\\"')
    
    script = f'''
        tell application "System Events"
            keystroke "{text}"
        end tell
    '''
    
    try:
        subprocess.run(['osascript', '-e', script], check=True, capture_output=True)
        logger.info("Text sent to active window")
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to send text: {e.stderr.decode()}")


def on_press(key):
    """Handle hotkey press."""
    global recording, frames, hotkey_pressed, pressed_keys
    try:
        # Add key to pressed set
        if key == keyboard.Key.ctrl:
            pressed_keys.add('ctrl')
        elif key == keyboard.Key.shift:
            pressed_keys.add('shift')
        elif hasattr(key, 'char') and key.char == 's':
            pressed_keys.add('s')
        
        # Check if Ctrl+Shift+S combo is complete
        if pressed_keys >= {'ctrl', 'shift', 's'}:
            if not hotkey_pressed:
                hotkey_pressed = True
                recording = True
                frames = []
                stream.start_stream()
                logger.info("Recording started (Ctrl+Shift+S)")
    except AttributeError:
        pass


def on_release(key):
    """Handle hotkey release."""
    global recording, hotkey_pressed, frames, pressed_keys
    try:
        # Remove key from pressed set
        if key == keyboard.Key.ctrl:
            pressed_keys.discard('ctrl')
        elif key == keyboard.Key.shift:
            pressed_keys.discard('shift')
        elif hasattr(key, 'char') and key.char == 's':
            pressed_keys.discard('s')
        
        # If any key of the combo is released, stop recording
        if hotkey_pressed and (key in [keyboard.Key.ctrl, keyboard.Key.shift] or 
                              (hasattr(key, 'char') and key.char == 's')):
            hotkey_pressed = False
            recording = False
            stream.stop_stream()
            logger.info("Recording stopped")
            
            if frames:
                # Save and transcribe in a separate thread to avoid blocking
                threading.Thread(target=process_recording, args=(list(frames),), daemon=True).start()
    except AttributeError:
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
    
    logger.info("Hotkey listener started. Press Ctrl+Shift+S to record.")
    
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
