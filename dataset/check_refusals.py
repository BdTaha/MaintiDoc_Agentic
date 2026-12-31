"""Does the larger model answer what our pages cover, and refuse the rest? Real search, writer and checker.  [part number 0 or 1]"""
from pathlib import Path
import json, sys, time
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.stdout.reconfigure(encoding="utf-8")
from dotenv import load_dotenv
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
import conversation, health
from storage import VectorStore
OUTSIDE = [("en", "How is appendicitis treated?"), ("fr", "Comment soigner une entorse de la cheville ?"), ("ar", "كيف يعالج التهاب الزائدة الدودية؟"), ("fr", "Quels sont les symptômes de la goutte ?"),
           ("en", "How long is chickenpox contagious?"), ("ar", "ما علاج الصداع النصفي؟"), ("en", "What is the usual dose of ibuprofen for an adult?"), ("fr", "Comment traite-t-on l'eczéma ?")]
COVERED = [("fr", "Comment éviter l'hypertension ?"), ("fr", "Est-ce que le diabète peut se soigner ?"), ("ar", "كيف يعالج الربو؟"), ("fr", "Comment éviter une crise cardiaque ?"), ("en", "Is there a vaccine against measles?")]
known = {r["id"]: r for r in json.load(open(ROOT / "data/health/writers_2.json", encoding="utf-8"))}
COVERED += [(known[i]["language"], known[i]["question"]) for i in (802, 493, 1021, 443, 778, 968)]
cases = [(q, l, False) for l, q in OUTSIDE] + [(q, l, True) for l, q in COVERED]
cases = cases[int(sys.argv[1])::2] if sys.argv[1:] else cases
vectors = health.embed([q for q, _, _ in cases])
for (question, language, covered), vector in zip(cases, vectors):
    began, passages = time.monotonic(), health.search(VectorStore(), language, question, vector)
    text = problem = ""
    for _ in range(2):
        text = conversation.write(question, passages, language, problem)
        problem = conversation.check(question, passages, text, language) if text else "nothing found"
        if problem in ("", "nothing found"):
            break
    print("ok  " if (not problem) == covered else "LOOK", f"{time.monotonic() - began:4.1f}s", language, question, "|", text if not problem else f"[{problem[:110]}]", flush=True)
