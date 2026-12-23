import os, wave, winsound
from dotenv import load_dotenv
from google import genai
from google.genai import types
from piper import PiperVoice

load_dotenv()
client = genai.Client(
    api_key=os.environ["LLM_API_KEY"],
    http_options={"api_version": "v1beta"},
)
TTS_MODEL = os.environ["TTS_MODEL"]
VOICE = "Kore"  # one of Google's prebuilt voices; try others later
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out.wav")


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
            open(OUT, "wb").write(data)
        else:  # raw PCM, assume 24 kHz mono 16-bit
            with wave.open(OUT, "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(24000)
                f.writeframes(data)
        winsound.PlaySound(OUT, winsound.SND_FILENAME)
    except Exception as e:
        speak_piper(text)


from piper_tts import SynthesisConfig

syn_config = SynthesisConfig(
    volume=1,  # half as loud
    length_scale=1.3,  # twice as slow
    normalize_audio=True,  # use raw audio from voice
    sentence_silence=0.4,  # half a second of silence between sentences
)

HERE = os.path.dirname(os.path.abspath(__file__))
voice = PiperVoice.load(os.path.join(HERE, "en_US-libritts_r-medium.onnx"))
OUT = os.path.join(HERE, "out.wav")


def speak_piper(text):
    with wave.open(OUT, "wb") as wav_file:
        voice.synthesize_wav(text, wav_file, syn_config=syn_config)
    winsound.PlaySound(OUT, winsound.SND_FILENAME)
