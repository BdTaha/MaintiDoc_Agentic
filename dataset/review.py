"""Pick 50 kept pairs at random and make a page to accept or reject them. Decisions go back into the dataset.

  review.py               write data/health/review.html
  review.py reject 3 17   record the numbers rejected on that page; all the others count as accepted
"""
from __future__ import annotations

from collections import defaultdict
import html
import json
from pathlib import Path
import random
import sys

DATA = Path(__file__).resolve().parents[1] / "data" / "health"
LABELS = {"fr": "Français", "en": "English", "ar": "العربية"}
PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Dataset review</title>
<style>:root{font:16px/1.55 "Segoe UI",system-ui,sans-serif;color:#16283b;background:#f6f8fa}body{max-width:820px;margin:0 auto;padding:24px 16px 120px}
article{background:#fff;border:1px solid #d7e0e8;border-radius:8px;padding:16px 20px;margin:14px 0}article.no{background:#fbeeeb;border-color:#b3402b}
.meta{color:#5a6b7d;font-size:.9rem;margin:0}.q{font-weight:600;margin:8px 0}.a{margin:0 0 10px}details{font-size:.92rem;color:#33485d}details p{white-space:pre-line}
button{font:inherit;min-height:44px;padding:0 16px;border:1px solid #9fb0be;border-radius:8px;background:#fff;cursor:pointer}button[aria-pressed=true]{background:#b3402b;color:#fff;border-color:#b3402b}
footer{position:fixed;inset:auto 0 0;background:#fff;border-top:1px solid #d7e0e8;padding:12px 16px;text-align:center}output{font-weight:600;user-select:all}</style>
<h1>Check these 50 examples</h1><p>Press <b>Reject</b> only if an answer is wrong, unclear or unnatural. Open the source to compare. When you finish, send the line at the bottom to Claude.</p>%s
<footer><output id="out">All 50 accepted</output></footer>
<script>const bad=new Set();document.querySelectorAll('button').forEach(b=>b.onclick=()=>{const n=+b.dataset.n,on=!bad.has(n);on?bad.add(n):bad.delete(n);b.setAttribute('aria-pressed',on);b.closest('article').className=on?'no':'';
document.getElementById('out').textContent=bad.size?'Reject: '+[...bad].sort((x,y)=>x-y).join(', '):'All 50 accepted'})</script></html>"""


def lines(name):
    return [json.loads(line) for line in open(DATA / name, encoding="utf-8")]


def build(count=50):
    passages = {row["id"]: row for row in lines("passages.jsonl")}
    groups = defaultdict(list)
    for pair in lines("drafts.jsonl"):
        if not pair["rejected"]:
            groups[pair["language"]].append(pair)
    pick, sample = random.Random(50), []
    for index, language in enumerate(LABELS):
        sample += pick.sample(groups[language], count // 3 + (index < count % 3))
    cards = []
    for number, pair in enumerate(sample, 1):
        source, e = passages[pair["passage"]], html.escape
        cards.append(f'<article><p class="meta">{number} · {LABELS[pair["language"]]} · {e(source["title"])}</p><p class="q" dir="auto">{e(pair["question"])}</p>'
                     f'<p class="a" dir="auto">{e(pair["answer"])}</p><details><summary>Source</summary><p dir="auto">{e(source["text"])}</p>'
                     f'<a href="{e(source["url"])}" target="_blank" rel="noreferrer">WHO page</a></details><button data-n="{number}" aria-pressed="false">Reject</button></article>')
    (DATA / "review.html").write_text(PAGE % "".join(cards), encoding="utf-8")
    (DATA / "review.json").write_text(json.dumps([{k: p[k] for k in ("passage", "question")} for p in sample], ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(sample)} pairs written to {DATA / 'review.html'}")


def reject(numbers):
    sample = json.loads((DATA / "review.json").read_text(encoding="utf-8"))
    for number, pair in enumerate(sample, 1):
        pair["accepted"] = number not in numbers
    (DATA / "reviewed.json").write_text(json.dumps(sample, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{sum(p['accepted'] for p in sample)} accepted, {len(numbers)} rejected")


if __name__ == "__main__":
    if sys.argv[1:2] == ["reject"]:
        reject({int(value) for value in sys.argv[2:]})
    else:
        build()
