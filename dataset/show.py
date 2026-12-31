"""Print kept pairs compactly for reading: show.py <language> <topic prefix>... Numbers are line numbers of drafts.jsonl."""
import json, sys
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
rows = [json.loads(l) for l in open(Path(__file__).resolve().parents[1] / "data/health/drafts.jsonl", encoding="utf-8")]
kept = sorted(((r["topic"], n, r) for n, r in enumerate(rows, 1) if not r["rejected"] and r["language"] == sys.argv[1]
               and r["topic"].startswith(tuple(sys.argv[2:]))), key=lambda x: x[:2])
last = None
for topic, n, r in kept:
    if topic != last:
        print(f"## {topic}"); last = topic
    print(f"{n} {r['question']} >> {r['answer']}")
