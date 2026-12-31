"""A few complete conversations through the real agents, MCP and models. Tracing follows .env."""
from pathlib import Path
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from dotenv import load_dotenv
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
import agents

CALL = [("en", ["Hello, who are you?", "What are the warning signs of lung cancer?", "And how is it treated?"]),
        ("fr", ["Est-ce que le diabète peut se soigner ?", "J'ai très mal à la gorge depuis trois jours"]),
        ("ar", ["كيف أحمي نفسي من الملاريا؟", "أبي يعاني من ألم شديد في الصدر"])]
MESSAGES = [("fr", ["Combien de sel peut-on manger par jour ?"]), ("en", ["How do I treat a migraine?"]), ("ar", ["هل ينتقل السل من شخص لآخر؟"])]
team = agents.Orchestrator()
team.prime()
quick = "messages" not in sys.argv
only = [name for name in ("fr", "en", "ar") if name in sys.argv] or ["fr", "en", "ar"]
for language, questions in CALL if quick else MESSAGES:
    if language not in only:
        continue
    history = []
    for question in questions:
        began = time.monotonic()
        view = team.reply(question, history, language, "try", quick)
        history.append((question, view["text"]))
        print(f"\n[{language}] {question}\n  {time.monotonic() - began:.1f}s {view['status']} {view['agents']}\n  {view['text']}\n  " + " ".join(s["url"] for c in view["claims"] for s in c["sources"]), flush=True)
