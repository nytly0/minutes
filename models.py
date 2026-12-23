import subprocess, sys, os, winsound

HERE = os.path.dirname(os.path.abspath(__file__))
VOICE = os.path.join(HERE, "en_US-amy-medium.onnx")
OUT = os.path.join(HERE, "out.wav")


def speak(text):
    r = subprocess.run(
        [sys.executable, "-m", "piper", "-m", VOICE, "-f", OUT],
        input=text.encode("utf-8"),
        capture_output=True,
    )
    if r.returncode != 0:
        print("PIPER ERROR:", r.stderr.decode(errors="ignore"))
        return
    winsound.PlaySound(OUT, winsound.SND_FILENAME)
