import sys
import types
from types import SimpleNamespace
import importlib
import os

# Ensure project root is on sys.path so `main` can be imported when pytest runs
proj_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if proj_root not in sys.path:
    sys.path.insert(0, proj_root)

# Inject lightweight fakes for heavy external modules before importing main
pyaudio = types.SimpleNamespace(paInt16=8)
class FakePyAudio:
    def __init__(self):
        pass
    def open(self, *a, **k):
        # minimal stream-like object used by main
        return SimpleNamespace(start_stream=lambda: None,
                               stop_stream=lambda: None,
                               close=lambda: None)
pyaudio.PyAudio = FakePyAudio
sys.modules['pyaudio'] = pyaudio

# Fake pynput.keyboard with Key and Controller
keyboard_mod = types.ModuleType('pynput.keyboard')
class FakeKey:
    def __init__(self, name=None, char=None):
        self.name = name
        self.char = char
    def __str__(self):
        return f"<FakeKey name={self.name} char={self.char}>"
class Controller:
    def press(self, k):
        pass
    def release(self, k):
        pass
keyboard_mod.Key = FakeKey
keyboard_mod.Controller = Controller
# Ensure both 'pynput' and 'pynput.keyboard' are present
pynput_mod = types.ModuleType('pynput')
setattr(pynput_mod, 'keyboard', keyboard_mod)
sys.modules['pynput'] = pynput_mod
sys.modules['pynput.keyboard'] = keyboard_mod

# Fake faster_whisper.WhisperModel
fw = types.SimpleNamespace()
class FakeWhisperModel:
    def __init__(self, name, device=None, **kwargs):
        self.name = name
    def transcribe(self, filepath, beam_size=5):
        # return a segments-like list of objects with .text
        return [SimpleNamespace(text='hello world')], None
fw.WhisperModel = FakeWhisperModel
sys.modules['faster_whisper'] = fw

# Now import the project module
main = importlib.import_module('main')


def test_normalize_key_handling():
    # Key with left/right suffix
    k = main.keyboard.Key('ctrl_l')
    assert main.normalize_key(k) == 'ctrl'

    # character-like object
    char_like = SimpleNamespace(char='A')
    assert main.normalize_key(char_like) == 'a'

    # fallback to str
    assert main.normalize_key(123) == '123'


def test_transcribe_audio_uses_fake_model(monkeypatch, tmp_path):
    # Ensure global model is reset so code creates the fake WhisperModel
    if hasattr(main, 'model'):
        main.model = None

    # Create an empty file to pass as filepath
    f = tmp_path / "dummy.wav"
    f.write_bytes(b"")

    text = main.transcribe_audio(str(f))
    assert 'hello' in text


def test_process_recording_saves_transcribes_and_sends(monkeypatch, tmp_path):
    # Provide fake audio_interface.get_sample_size
    main.audio_interface = SimpleNamespace(get_sample_size=lambda fmt: 2)

    sent = {}
    monkeypatch.setattr(main, 'transcribe_audio', lambda p: 'transcribed text')
    monkeypatch.setattr(main, 'send_text_to_window', lambda t: sent.setdefault('text', t))

    # Call process_recording with minimal audio frames
    main.process_recording([b'\x00' * 100])

    assert sent.get('text') == 'transcribed text'
