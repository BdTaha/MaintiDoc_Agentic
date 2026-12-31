"""Compare the two possible writers on unseen questions, with the passages the search really finds, and test the checker on known mistakes.

  compare_writers.py <questions per language> <offset>
"""
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from dotenv import load_dotenv
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
os.environ.setdefault("OLLAMA_HOST", "http://127.0.0.1:11435")
import random
import ollama
import answers
import conversation as c
import health
from storage import VectorStore

count, offset = int(sys.argv[1]), int(sys.argv[2])
test = [json.loads(line) for line in open(ROOT / "data/health/test.jsonl", encoding="utf-8")]
random.Random(7).shuffle(test)
rows = [row for language in ("fr", "en", "ar") for row in [r for r in test if r["language"] == language][offset:offset + count]]
vectors = health.embed([row["question"] for row in rows])
health.encoder.cache_clear()
store, out = VectorStore(), []
found = [health.search(store, row["language"], row["question"], vector, top_k=3) for row, vector in zip(rows, vectors)]


def unload(model):
    ollama.Client(host=os.environ["OLLAMA_HOST"]).generate(model=model, prompt="", keep_alive=0)


def timed(work):
    began = time.monotonic()
    try:
        result = work()
    except ValueError as exc:
        result = f"FAILED {exc}"
    return result, round(time.monotonic() - began, 1)


# One model at a time on the graphics card.
unload(answers.model_name())
os.environ["MAINTIDOC_HEALTH_NUM_GPU"] = "99"
tuned = [timed(lambda: c.write_tuned(row["question"], pages)) for row, pages in zip(rows, found)]
unload("maintidoc-health")
answers.warm_model()
large = [timed(lambda: c.write(row["question"], pages, row["language"])) for row, pages in zip(rows, found)]
for row, pages, *written in zip(rows, found, tuned, large):
    item = {"id": row["id"], "language": row["language"], "question": row["question"], "passages": [f["content"] for f in pages]}
    print(f"\n### {row['id']} {row['language']} {row['topic']} {[f['topic'] for f in pages]}\nQ {row['question']}\nREF {row['answer']}\nP " + "\nP ".join(p[:420] for p in item["passages"]))
    for name, (text, seconds) in zip(("tuned", "large"), written):
        problem = c.check(row["question"], pages, text, row["language"]) if text else "(says not covered)"
        item[name] = {"text": text, "seconds": seconds, "problem": problem}
        print(f"{name.upper()} {seconds}s [{problem}] > {text}", flush=True)
    out.append(item)
(ROOT / "data" / "health" / f"writers_{offset}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
