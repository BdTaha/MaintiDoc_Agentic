"""Does the checker reject answers that are known to be wrong, and accept correct ones?"""
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from dotenv import load_dotenv
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
import conversation as c

written = {row["id"]: row for row in json.load(open(ROOT / "data/health/evaluation_answers.json", encoding="utf-8"))}
test = {row["id"]: row for row in (json.loads(line) for line in open(ROOT / "data/health/test.jsonl", encoding="utf-8"))}
F, B, M = "fine_tuned_with_passage", "base_with_passage", "fine_tuned_without_passage"
WRONG = [(1014, F), (1094, F), (209, F), (1033, B), (416, B), (979, M), (1018, M), (12, M), (966, M), (570, M), (601, M), (138, M)]
RIGHT = [(n, F) for n in (979, 1399, 189, 534, 818, 532, 279, 789, 1404, 1018, 12, 966, 570, 138, 1033)]
for wanted, cases in (("wrong", WRONG), ("right", RIGHT)):
    good = 0
    for number, key in cases:
        row, began = test[number], time.monotonic()
        problem = c.check(row["question"], [{"title": row["topic"].replace("-", " "), "content": row["passage"]}], written[number][key], row["language"])
        ok = bool(problem) == (wanted == "wrong")
        good += ok
        print("ok  " if ok else "MISS", wanted, number, row["language"], f"{time.monotonic() - began:.1f}s", problem, "" if ok else "| " + written[number][key][:200], flush=True)
    print(f"== {wanted}: {good}/{len(cases)} judged correctly")
