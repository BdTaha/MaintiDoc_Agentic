"""Make the final dataset: apply edits.py, add the hand-written conduct examples, keep whole passages aside for testing.

Writes data/health/train.jsonl and data/health/test.jsonl. A tested passage never appears in training, in the same language.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import random

import edits

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "health"
TEST_PER_LANGUAGE = 50


def main():
    lines = lambda name: [json.loads(line) for line in open(DATA / name, encoding="utf-8")]
    passages = {row["id"]: row for row in lines("passages.jsonl")}
    drafts = dict(enumerate(lines("drafts.jsonl"), 1))
    touched = edits.REMOVE | edits.ADD_EMERGENCY | edits.ADD_BREATHING | set(edits.REWRITE)
    unknown = [n for n in touched if n not in drafts or drafts[n]["rejected"]]
    assert not unknown, f"not kept pairs: {unknown}"
    assert not edits.REMOVE & (edits.ADD_EMERGENCY | edits.ADD_BREATHING | set(edits.REWRITE)), "removed and corrected"
    pairs = []
    for number, pair in drafts.items():
        if pair["rejected"] or number in edits.REMOVE:
            continue
        answer = edits.REWRITE.get(number, pair["answer"])
        answer += edits.EMERGENCY[pair["language"]] if number in edits.ADD_EMERGENCY else ""
        answer += edits.BREATHING[pair["language"]] if number in edits.ADD_BREATHING else ""
        pairs.append({"id": number, "language": pair["language"], "topic": pair["topic"], "url": pair["url"], "kind": "medical",
                      "question": pair["question"], "answer": answer, "passage_id": pair["passage"], "edited": answer != pair["answer"],
                      "passage": passages[pair["passage"]]["text"]})
    pick, held = random.Random(2026), set()
    for language in ("fr", "en", "ar"):  # corrected pairs stay in training: they carry the safety behaviour
        groups = defaultdict(list)
        for pair in pairs:
            if pair["language"] == language:
                groups[pair["passage_id"]].append(pair)
        order, count = sorted(key for key, group in groups.items() if not any(p["edited"] for p in group)), 0
        pick.shuffle(order)
        for key in order:
            if count >= TEST_PER_LANGUAGE:
                break
            held.add(key)
            count += len(groups[key])
    train = [p for p in pairs if p["passage_id"] not in held]
    test = [p for p in pairs if p["passage_id"] in held]
    for number, item in enumerate(json.loads((ROOT / "dataset" / "conduct.json").read_text(encoding="utf-8")), 1):
        for language in ("fr", "en", "ar"):
            question, answer = item[language]
            train.append({"id": f"conduct-{number}", "language": language, "topic": "", "url": "", "kind": item["kind"], "question": question,
                          "answer": answer, "passage_id": "", "edited": True, "passage": "", "context": item.get("context", False)})
    for name, rows in (("train", train), ("test", test)):
        (DATA / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(name, len(rows), dict(Counter(r["language"] for r in rows)), "topics", len({r["topic"] for r in rows if r["topic"]}))
    print("kept", len(pairs), "of", sum(not d["rejected"] for d in drafts.values()), "| corrected", sum(p["edited"] for p in pairs))


if __name__ == "__main__":
    main()
