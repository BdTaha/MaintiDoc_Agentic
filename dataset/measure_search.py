"""How often does the search find the page a held-out question was written from? And how similar are unrelated questions?"""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from dotenv import load_dotenv
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
import health
from storage import VectorStore

OUTSIDE = {"fr": ["Qui a gagné la Coupe du monde 2018 ?", "Comment réparer un pneu crevé ?", "Quelle est la capitale du Japon ?", "Comment soigner une entorse ?"],
           "en": ["What is the capital of Japan?", "How do I bake sourdough bread?", "What does error AL-03 mean?", "How is appendicitis treated?"],
           "ar": ["ما هي عاصمة اليابان؟", "كيف أصلح إطار السيارة؟", "كيف أتعلم البرمجة؟", "كيف يعالج التهاب الزائدة الدودية؟"]}
store = VectorStore()
test = [json.loads(line) for line in open(ROOT / "data/health/test.jsonl", encoding="utf-8")]
vectors = health.embed([row["question"] for row in test])
hits, lows = Counter(), []
for row, vector in zip(test, vectors):
    found = health.search(store, row["language"], row["question"], vector)
    ids = [f["passage_id"] for f in found]
    for k in (1, 2, 3):
        hits[k, row["language"]] += row["passage_id"] in ids[:k]
        hits["topic", k, row["language"]] += row["topic"] in [f["topic"] for f in found[:k]]
    lows.append((max(f["similarity"] for f in found), row["language"], row["question"]))
    if row["topic"] not in [f["topic"] for f in found]:
        print("OTHER TOPIC", row["language"], row["topic"], "|", row["question"], "->", [f["topic"] for f in found])
total = Counter(row["language"] for row in test)
for key, value in sorted(hits.items(), key=str):
    print(key, f"{value}/{total[key[-1]]}")
print("lowest similarities", sorted(lows)[:12])
for language, questions in OUTSIDE.items():
    for question, vector in zip(questions, health.embed(questions)):
        best = max(health.search(store, language, question, vector), key=lambda f: f["similarity"])
        print("OUTSIDE", language, question, best["similarity"], best["topic"])
