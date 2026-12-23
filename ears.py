import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from voice import speak
from wake import MIC, wait_for_wake

RATE = 16000
FRAME_SAMPLES = 1280
COMMAND_TIMEOUT_SECONDS = 10
SILENCE_SECONDS = 0.7
MAX_COMMAND_SECONDS = 15

whisper_model = WhisperModel("base", device="cpu", compute_type="int8")


def _record_command(stream):
    frames = []
    elapsed_samples = 0
    speech_samples = 0
    silence_samples = 0
    speech_started = False

    while True:
        chunk, overflowed = stream.read(FRAME_SAMPLES)
        if overflowed:
            print("Audio input overflow; some samples may be lost.")

        audio = chunk[:, 0].copy()
        chunk_samples = len(audio)
        elapsed_samples += chunk_samples
        level = float(np.sqrt(np.mean(audio.astype(np.float32) ** 2))) / 32768
        is_speech = level >= 0.01

        if is_speech:
            speech_started = True
            speech_samples += chunk_samples
            silence_samples = 0
            frames.append(audio)
        elif speech_started:
            frames.append(audio)
            silence_samples += chunk_samples
            if silence_samples >= RATE * SILENCE_SECONDS:
                if speech_samples >= RATE * 0.2:
                    return np.concatenate(frames)
                frames = []
                speech_samples = 0
                silence_samples = 0
                speech_started = False

        if speech_started and elapsed_samples >= RATE * MAX_COMMAND_SECONDS:
            return np.concatenate(frames)
        if not speech_started and elapsed_samples >= RATE * COMMAND_TIMEOUT_SECONDS:
            return None


def _transcribe(audio):
    audio_float = audio.astype(np.float32) / 32768
    segments, _ = whisper_model.transcribe(
        audio_float,
        language="en",
        beam_size=5,
        vad_filter=True,
        initial_prompt="Tick Tock, Miss Minutes, Loki, Marvel, Kaju, Dhairy, Diodes.",
    )
    return " ".join(segment.text for segment in segments).strip()


WAKE_WORD_CONFIRMATIONS = [
    "Yes?",
    "I'm listening.",
    "What can I do for you?",
    "How can I help?",
    "Yes, what is it?",
]


def listen():
    while True:
        print("Waiting for 'Hey Jarvis'...")
        wait_for_wake()
        print("Wake word detected. Speak your command.")
        speak(np.random.choice(WAKE_WORD_CONFIRMATIONS))
        with sd.InputStream(
            device=MIC,
            samplerate=RATE,
            channels=1,
            dtype="int16",
            blocksize=FRAME_SAMPLES,
        ) as stream:
            command_audio = _record_command(stream)
        if command_audio is None:
            print("No command heard; waiting for the wake word again.")
            continue

        command = _transcribe(command_audio)
        if command:
            print(f"Transcribed: {command}")
            return command
        print("I didn't catch that; waiting for the wake word again.")
