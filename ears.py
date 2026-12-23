import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from voice import speak
from wake import MIC, wait_for_wake

RATE = 16000
FRAME_SAMPLES = 1280
COMMAND_TIMEOUT_SECONDS = 2
SILENCE_SECONDS = 0.2
MAX_COMMAND_SECONDS = 3

whisper_model = WhisperModel("small.en", device="cpu", compute_type="int8")


def _record_command(stream):
    frames = []
    wait_samples = 0
    command_samples = 0
    speech_samples = 0
    silence_samples = 0
    speech_started = False

    while True:
        chunk, overflowed = stream.read(FRAME_SAMPLES)
        if overflowed:
            print("Audio input overflow; some samples may be lost.")

        audio = chunk[:, 0].copy()
        chunk_samples = len(audio)
        level = float(np.sqrt(np.mean(audio.astype(np.float32) ** 2))) / 32768
        is_speech = level >= 0.01

        if is_speech:
            if not speech_started:
                command_samples = 0
            speech_started = True
            command_samples += chunk_samples
            speech_samples += chunk_samples
            silence_samples = 0
            frames.append(audio)
        elif speech_started:
            command_samples += chunk_samples
            frames.append(audio)
            silence_samples += chunk_samples
            if silence_samples >= RATE * SILENCE_SECONDS:
                if speech_samples >= RATE * 0.2:
                    return np.concatenate(frames)
                frames = []
                speech_samples = 0
                silence_samples = 0
                speech_started = False
        else:
            wait_samples += chunk_samples

        if speech_started and command_samples >= RATE * MAX_COMMAND_SECONDS:
            return np.concatenate(frames)
        if not speech_started and wait_samples >= RATE * COMMAND_TIMEOUT_SECONDS:
            return None


def _transcribe(audio):
    audio_float = audio.astype(np.float32) / 32768
    segments, _ = whisper_model.transcribe(
        audio_float,
        language="en",
        beam_size=1,
        condition_on_previous_text=False,
        without_timestamps=True,
        initial_prompt="Tick Tock, Miss Minutes, Loki, Marvel, Kaju, Dhairy, Diodes.",
    )
    return " ".join(segment.text for segment in segments).strip()


WAKE_WORD_CONFIRMATIONS = [
    "Yes?",
    "Yes, what is it?",
]

convo = False
CONVERSATION_END_PHRASES = {"goodbye", "stop listening", "end conversation"}


def listen():
    global convo

    while True:
        if not convo:
            print("Waiting for 'Hey Jarvis'...")
            wait_for_wake()
            print("Wake word detected. Speak your command.")
            convo = True
            speak(np.random.choice(WAKE_WORD_CONFIRMATIONS))
        else:
            print("Listening for your next message...")

        with sd.InputStream(
            device=MIC,
            samplerate=RATE,
            channels=1,
            dtype="int16",
            blocksize=FRAME_SAMPLES,
        ) as stream:
            command_audio = _record_command(stream)
        if command_audio is None:
            convo = False
            print("Conversation timed out. Waiting for the wake word again.")
            continue

        command = _transcribe(command_audio)
        if command:
            print(f"Transcribed: {command}")
            if command.lower().strip(" .,!?:;") in CONVERSATION_END_PHRASES:
                convo = False
            return command
        print("I didn't catch that; waiting for the wake word again.")
