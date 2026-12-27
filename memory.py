from pathlib import Path
import time

import pandas as pd

MEMORY_FILE = Path(__file__).resolve().parent / "memory.csv"
if MEMORY_FILE.exists():
    memory = pd.read_csv(MEMORY_FILE)
else:
    memory = pd.DataFrame(columns=["timestamp", "fact"])
    memory.to_csv(MEMORY_FILE, index=False)


def remember(fact):
    memory.loc[len(memory)] = [time.strftime("%Y-%m-%d %H:%M:%S"), fact]
    memory.to_csv(MEMORY_FILE, index=False)


def memory_context():
    return memory.to_string(index=False, header=False)
