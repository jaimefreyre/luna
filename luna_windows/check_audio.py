import runpy
import sys
from pathlib import Path
import sounddevice

root = Path(sys.argv[1])
flow = runpy.run_path(str(root / "flujo.py"))
voice = runpy.run_path(str(root / "voz-luna.py"))
for recognizer in [flow["recognizer"]("ES"), flow["recognizer"]("EN"), voice["make_rec"]()[0]]:
    recognizer.AcceptWaveform(bytes(32000))
    print(recognizer.FinalResult())
assert not any("cinejuntos" in str(path).lower() for path in sys.path)
print("PortAudio", sounddevice.get_portaudio_version())
