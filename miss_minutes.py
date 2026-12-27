"""
Set GEMINI_API_KEY in env
"""

import asyncio
import queue
import time
from pathlib import Path

import numpy as np
import openwakeword
import sounddevice as sd
import cv2

from google import genai
from google.genai import types
from openwakeword.model import Model

from alarms import alarm_clock, cancel_alarm_announcements
from memory import memory_context
from tools import TOOL_DECLARATIONS, handle_tool_call
from search import search

MODEL = "gemini-3.1-flash-live-preview"
IDLE_SECONDS = 10  # close the session after this much quiet
THRESHOLD = 0.5  # raise if it wakes by mistake
APP_DIR = Path(__file__).resolve().parent
base_system_file = APP_DIR / "./base.txt"
BASE_SYSTEM = base_system_file.read_text(encoding="utf-8").strip()
CONFIG = {
    "response_modalities": ["AUDIO"],
    "input_audio_transcription": {},
    "system_instruction": BASE_SYSTEM,
    "speech_config": {
        "voice_config": {"prebuilt_voice_config": {"voice_name": "Zephyr"}}
    },
    "output_audio_transcription": {},
    "tools": TOOL_DECLARATIONS,
}

mic = queue.Queue()


def on_audio(data, frames, time_info, status):
    mic.put(bytes(data))


# throw away everything currently waiting in the microphone queue
def flush():
    while not mic.empty():
        mic.get_nowait()


async def talk(client, speaker):
    config = {
        **CONFIG,
        "system_instruction": CONFIG["system_instruction"]
        + "\nAbout the user:\n"
        + memory_context(),
    }
    async with client.aio.live.connect(model=MODEL, config=config) as session:
        state = {"speaking": False, "last": time.monotonic(), "output_started": False}

        async def send():
            while True:
                try:
                    chunk = await asyncio.to_thread(mic.get, True, 0.5)
                except queue.Empty:
                    continue
                if state["speaking"] == False:  # make sure she doesnt hear herself
                    await session.send_realtime_input(
                        audio=types.Blob(data=chunk, mime_type="audio/pcm;rate=16000")
                    )

        async def video():
            # for windows
            cam = cv2.VideoCapture(0)
            try:
                while True:
                    ok, frame = cam.read()
                    if ok:
                        _, jpg = cv2.imencode(".jpg", cv2.resize(frame, (640, 480)))
                        await session.send_realtime_input(
                            video=types.Blob(data=jpg.tobytes(), mime_type="image/jpeg")
                        )
                    await asyncio.sleep(0.2)
            finally:
                cam.release()

        async def receive():
            while True:
                async for msg in session.receive():  # one turn
                    if msg.tool_call:
                        replies = []
                        for call in msg.tool_call.function_calls:
                            result = await handle_tool_call(call.name, call.args)
                            replies.append(
                                types.FunctionResponse(
                                    id=call.id,
                                    name=call.name,
                                    response=result,
                                )
                            )
                        await session.send_tool_response(function_responses=replies)
                        continue
                    content = msg.server_content
                    if not content:
                        continue
                    if content.input_transcription:
                        state["last"] = time.monotonic()
                        print(
                            "[boi(you)]", content.input_transcription.text, flush=True
                        )
                    if content.output_transcription:
                        if not state["output_started"]:
                            print("[miss_minutes] ", end="", flush=True)
                            state["output_started"] = True
                        print(content.output_transcription.text, end="", flush=True)
                    if content.model_turn:
                        for part in content.model_turn.parts:
                            if part.inline_data:
                                state["speaking"] = True
                                await asyncio.to_thread(
                                    speaker.write, part.inline_data.data
                                )
                    if content.turn_complete:
                        if state["output_started"]:
                            print()
                            state["output_started"] = False
                        await asyncio.sleep(0.5)  # let the speaker finish
                        flush()
                        state["speaking"] = False
                        state["last"] = time.monotonic()

        async def idle():
            while state["speaking"] or time.monotonic() - state["last"] < IDLE_SECONDS:
                await asyncio.sleep(0.5)

        tasks = [asyncio.create_task(f()) for f in (send, receive, idle, video)]
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in pending:
            t.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        for t in done:
            t.result()  # show errors


def success():
    print(r"""
    
           /-------\
     |    /   12    \
      \   |    |    |
       \  | 9  |  3 |
          |     \   |
          |         |
          |    6    /
           ---------
            |     |
           _|     |_
           """)
    print(f'\r{time.strftime("%I:%M:%S %p")}', end="\n", flush=True)
    print("Miss Minutes is active!")
    print("by nytly0")


async def main():
    openwakeword.utils.download_models()
    wake = Model(wakeword_models=["minutes.onnx"], inference_framework="onnx")
    client = genai.Client(http_options={"api_version": "v1beta"})
    success()

    with sd.RawInputStream(
        samplerate=16000,
        channels=1,
        dtype="int16",
        blocksize=1280,
        callback=on_audio,
        device=2,
    ), sd.RawOutputStream(samplerate=24000, channels=1, dtype="int16") as speaker:
        clock_task = asyncio.create_task(alarm_clock(client, speaker, MODEL, CONFIG))
        try:
            while True:
                print('Say "Minutes"')
                while True:
                    try:
                        chunk = await asyncio.to_thread(mic.get, True, 0.5)
                    except queue.Empty:
                        continue
                    frame = np.frombuffer(chunk, dtype=np.int16)
                    if max(wake.predict(frame).values()) > THRESHOLD:
                        break
                print("Listening...")
                flush()

                try:
                    await talk(client, speaker)
                except Exception as e:
                    print("Session error:", e)

                # Reset wake-word detection and clear old mic chunks
                wake.reset()
                flush()
        # runs regardless of whether an error occurred or not
        finally:
            clock_task.cancel()
            await asyncio.gather(clock_task, return_exceptions=True)
            await cancel_alarm_announcements()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nKeyboardInterrupt Detected")
