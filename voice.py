import os
import wave
import winsound
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

HERE = Path(__file__).resolve().parent
load_dotenv(HERE / ".env")
client = genai.Client(
    api_key=os.environ.get("TTS_API_KEY") or os.environ["LLM_API_KEY"],
    http_options={"api_version": "v1beta"},
)
TTS_MODEL = os.environ["TTS_MODEL"]
VOICE = "Kore"
OUT = HERE / "out.wav"
PIPER_MODEL = Path(
    os.environ.get("PIPER_VOICE_MODEL", HERE / "en_US-libritts_r-medium.onnx")
)
if not PIPER_MODEL.is_absolute():
    PIPER_MODEL = HERE / PIPER_MODEL
_piper_voice = None


def speak(text, style="cheerfully"):
    try:
        r = client.models.generate_content(
            model=TTS_MODEL,
            contents=f"Say {style}: {text}",
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(
                            voice_name=VOICE
                        )
                    )
                ),
            ),
        )
        data = r.candidates[0].content.parts[0].inline_data.data
        if data[:4] == b"RIFF":
            OUT.write_bytes(data)
        else:
            with wave.open(str(OUT), "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(24000)
                f.writeframes(data)
        winsound.PlaySound(str(OUT), winsound.SND_FILENAME)
    except Exception as error:
        print(f"Google TTS failed; trying local Piper fallback: {error}")
        speak_piper(text)


def speak_piper(text):
    global _piper_voice
    if not PIPER_MODEL.is_file():
        raise FileNotFoundError(
            f"Piper voice model not found: {PIPER_MODEL}. "
            "Download a Piper voice model and its matching .onnx.json config, "
            "or set PIPER_VOICE_MODEL in .env."
        )

    if _piper_voice is None:
        from piper_tts import PiperVoice, SynthesisConfig

        _piper_voice = PiperVoice.load(str(PIPER_MODEL))

    synthesis_config = SynthesisConfig(
        volume=1.0,
        length_scale=1.3,
        normalize_audio=True,
        sentence_silence=0.4,
    )
    with wave.open(str(OUT), "wb") as wav_file:
        _piper_voice.synthesize_wav(text, wav_file, syn_config=synthesis_config)
    winsound.PlaySound(str(OUT), winsound.SND_FILENAME)
