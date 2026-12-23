import json
import os
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from voice import speak
from ears import listen

APP_DIR = Path(__file__).resolve().parent
load_dotenv(APP_DIR / ".env")

base_prompt_path = APP_DIR / "base.txt"
if not base_prompt_path.is_file():
    base_prompt_path = APP_DIR / "base.example.txt"
BASE_SYSTEM = base_prompt_path.read_text(encoding="utf-8").strip()

client = OpenAI(
    base_url=os.environ["LLM_BASE_URL"],
    api_key=os.environ["LLM_API_KEY"],
)
MODEL = os.environ["LLM_MODEL"]
NAME = "TICK-TOCK"
MEMORY_FILE = APP_DIR / "memory.csv"


def load_memory() -> list[str]:
    if not os.path.exists(MEMORY_FILE):
        return []
    df = pd.read_csv(MEMORY_FILE)
    if df.empty or "fact" not in df.columns:
        return []
    return df["fact"].dropna().tolist()


def save_memory(facts: list[str]):
    pd.DataFrame({"fact": facts}).to_csv(MEMORY_FILE, index=False)


def update_memory(user_text: str, current_facts: list[str]) -> list[str]:
    prompt = f"""
    Update the user's memory list based on their latest message.
    - Keep existing facts unless the user contradicts or updates them.
    - Extract new lasting facts (name, likes, pets, projects, preferences).
    - Ignore greetings, questions, or temporary chatter.
    - Return ONLY a JSON object like: {{"facts": ["fact 1", "fact 2"]}}

    Current facts: {json.dumps(current_facts)}
    Latest message: "{user_text}"
    """
    res = client.chat.completions.create(
        model=MODEL,
        response_format={"type": "json_object"},
        messages=[{"role": "user", "content": prompt}],
    )
    try:
        new_facts = json.loads(res.choices[0].message.content).get(
            "facts", current_facts
        )
        if new_facts != current_facts:
            save_memory(new_facts)
            print(f"{NAME} memory updated:", new_facts)
        return new_facts
    except Exception:
        return current_facts


memory = load_memory()
history = []
print(f"{NAME} memory:", memory)


def think(text: str) -> str:
    global memory
    # 1. Extract any new facts first so TICK-TOCK knows them immediately
    memory = update_memory(text, memory)

    # 2. Rebuild system prompt dynamically with latest memory
    mem_text = "\n".join(f"- {m}" for m in memory) if memory else "None yet."
    system_prompt = f"{BASE_SYSTEM}\n\nYour memory about the user:\n{mem_text}"

    # 3. Keep only the last 10 turns so history doesn't get bloated
    history.append({"role": "user", "content": text})
    recent_history = history[-10:]

    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=500,
        messages=[{"role": "system", "content": system_prompt}] + recent_history,
    )
    answer = response.choices[0].message.content
    history.append({"role": "assistant", "content": answer})
    return answer


if __name__ == "__main__":
    try:
        while True:
            text = listen()

            if text.lower() == "exit":
                break
            t = time.time()
            a = think(text)
            print(f"LLM: {time.time() - t:.1f}s")
            print(f"{NAME}:", a)
            speak(a)
    except KeyboardInterrupt:
        print(f"\n{NAME} stopped.")
