import numpy as np
import sounddevice as sd
from openwakeword.model import Model
from openwakeword.utils import download_models

MIC = 2
WAKEWORD_NAME = "hey jarvis"
THRESHOLD = 0.35

download_models(model_names=["hey_jarvis"])
oww = Model(wakeword_models=[WAKEWORD_NAME], inference_framework="onnx")


def wait_for_wake() -> None:
    oww.reset()
    with sd.InputStream(
        device=MIC, samplerate=16000, channels=1, dtype="int16", blocksize=1280
    ) as s:
        while True:
            frame, overflowed = s.read(1280)
            if overflowed:
                print("Audio input overflow; some samples may be lost.")
            scores = oww.predict(frame[:, 0])
            if scores.get(WAKEWORD_NAME, 0.0) >= THRESHOLD:
                return
