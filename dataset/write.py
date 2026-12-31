"""Draft questions and full answers from the collected passages with the local model, then filter them.

  write.py            draft and check everything (continues where it stopped)
  write.py --limit 9  try a few passages first

Every pair keeps the ID of the passage that supports it. A pair is kept only if a second reading of the
passage confirms it and if simple rules hold: right language, no number absent from the passage, and a
question that makes sense on its own.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import re
import sys
import time

from pydantic import BaseModel, ConfigDict, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import answers

DATA = Path(__file__).resolve().parents[1] / "data" / "health"
NAMES = {"fr": "French", "en": "English", "ar": "Modern Standard Arabic"}
PER_TOPIC = 4            # passages per topic and language, two questions each
# Practical sections first: people ask about signs, causes, care and prevention, not about world statistics.
USEFUL = re.compile(r"(?i)sympt|sign|caus|risk|risque|treat|trait|prise en charge|manag|prevent|prévent|diagnos|dépist|transmi|propag|"
                    r"self-care|auto|living|vivre|first aid|premiers? soins|complicat|أعراض|علامات|أسباب|عوامل|علاج|وقاية|تشخيص|انتقال|رعاية|مضاعفات")
WRITE = """You create training data for a friendly medical information assistant. From one passage of a WHO page, write two different questions that ordinary people would really ask, each with a full answer.

Questions: the way someone speaks or types to an assistant, varied (some short, some with a little context), about what is useful to know. Each must name the condition or subject and make sense to someone who has not seen the passage. Never mention "the passage", "the text" or WHO.
Answers: two to four natural sentences that answer directly, warmly and clearly. Use only facts stated in the passage and keep its conditions and limits. No lists, no Markdown, no invented advice, no numbers that are not in the passage.
Write both only in {language}."""
CHECK = """You check training data for a medical information assistant against its source passage, strictly.
For each pair, supported is true only if every fact in the answer is stated in the passage, with nothing added, changed or exaggerated, and answers_it is true only if the answer really answers the question.
General politeness is fine."""
LEAKS = re.compile(r"(?i:passage|the text|le texte|this article|cet article|fact sheet|aide-mémoire|World Health|mondiale de la Santé)|\bWHO\b|\bOMS\b|النص|المقطع|المقال|منظمة الصحة")
VAGUE = re.compile(r"(?i)\b(?:this|that) (?:disease|condition|illness|virus|infection)\b|cette (?:maladie|affection|infection)|ce (?:virus|trouble)\b|هذا المرض|هذه الحالة|هذا الفيروس|هذه العدوى")
POLICY = re.compile(r"(?i)member states|états membres|world health assembly|assemblée mondiale|resolution|résolution|global strategy|stratégie mondiale|"
                    r"action plan|plan d.action|الدول الأعضاء|جمعية الصحة|القرار|الاستراتيجية العالمية|خطة العمل")
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


class Pair(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=8, max_length=300)
    answer: str = Field(min_length=40, max_length=900)


class Pairs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pairs: list[Pair] = Field(min_length=2, max_length=2)


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    supported: bool
    answers_it: bool


class Verdicts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pairs: list[Verdict] = Field(min_length=2, max_length=2)


def chosen(rows):
    """Useful, long enough passages from different sections of each page."""
    pages = defaultdict(list)
    for row in rows:
        if len(row["text"]) >= 300 and not POLICY.search(row["text"] + row["section"]):
            pages[row["topic"], row["language"]].append(row)
    picked = []
    for key, page in sorted(pages.items()):
        order, seen = random.Random(str(key)).sample(page, len(page)), Counter()
        for row in order:  # one passage per section before a second one from the same section
            row["_rank"] = (seen[row["section"]], not USEFUL.search(row["section"]))
            seen[row["section"]] += 1
        picked += sorted(order, key=lambda row: row["_rank"])[:PER_TOPIC]
    random.Random(7).shuffle(picked)  # an interrupted run is still balanced
    return picked


def problem(pair, row):
    """Reason to reject a pair without asking the model, or ''."""
    text, source = f"{pair.question} {pair.answer}", row["text"] + " " + row["title"] + " " + row["section"]
    if LEAKS.search(text):
        return "mentions the source"
    if any(bool(re.search(r"[\u0621-\u064a]{3}", part)) != (row["language"] == "ar") for part in (pair.question, pair.answer)):
        return "wrong language"
    if re.search(r"[\u3400-\u9fff\u0400-\u04ff]", text) or re.search(r"[*#_`]|\n", text):
        return "stray characters"
    if VAGUE.search(pair.question):
        return "unclear question"
    numbers = lambda value: set(re.findall(r"\d+", value.translate(DIGITS)))
    if not numbers(text) <= numbers(source):
        return "number not in the passage"
    if pair.answer.strip()[-1:] not in ".!?؟":
        return "unfinished"
    return ""


def ask(schema, system, prompt, tokens):
    content = answers._chat(schema=schema.model_json_schema(), max_output_tokens=tokens, timeout_seconds=90, messages=[
        {"role": "system", "content": system}, {"role": "user", "content": prompt}])
    return schema.model_validate_json(content)


def work(row):
    """[(pair, reason)] for one passage. An empty reason means the pair is kept."""
    source = f"Page: {row['title']}\nSection: {row['section']}\nPassage:\n{row['text']}"
    drafts = ask(Pairs, WRITE.format(language=NAMES[row["language"]]), source, 1100).pairs
    reasons = [problem(pair, row) for pair in drafts]
    if not all(reasons):
        listing = "\n\n".join(f"Pair {n}\nQuestion: {pair.question}\nAnswer: {pair.answer}" for n, pair in enumerate(drafts, 1))
        verdicts = ask(Verdicts, CHECK, f"{source}\n\n{listing}", 120).pairs
        reasons = [reason or ("" if v.supported and v.answers_it else "not supported" if not v.supported else "does not answer")
                   for reason, v in zip(reasons, verdicts)]
    return list(zip(drafts, reasons))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--out", default="drafts.jsonl")
    options = parser.parse_args()
    rows = [json.loads(line) for line in open(DATA / "passages.jsonl", encoding="utf-8")]
    path = DATA / options.out
    done = {json.loads(line)["passage"] for line in open(path, encoding="utf-8")} if path.exists() else set()
    todo = [row for row in chosen(rows) if row["id"] not in done][:options.limit]
    answers.warm_model()
    counts, started = Counter(), time.monotonic()
    with open(path, "a", encoding="utf-8") as out:
        for number, row in enumerate(todo, 1):
            try:
                results = work(row)
            except (ValueError, TimeoutError) as exc:
                counts[type(exc).__name__] += 1
                results = []
            for pair, reason in results:
                counts[reason or "kept"] += 1
                out.write(json.dumps({"passage": row["id"], "topic": row["topic"], "language": row["language"], "url": row["url"],
                                      "section": row["section"], **pair.model_dump(), "rejected": reason}, ensure_ascii=False) + "\n")
            out.flush()
            if number % 20 == 0 or number == len(todo):
                pace = (time.monotonic() - started) / number
                print(f"{number}/{len(todo)} passages, {pace:.1f}s each, {pace * (len(todo) - number) / 60:.0f} min left, {dict(counts)}", flush=True)


if __name__ == "__main__":
    main()
