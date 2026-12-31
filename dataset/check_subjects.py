"""Questions about illnesses that our pages do not cover: a copied but unrelated answer must be refused. And covered ones must pass."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from dotenv import load_dotenv
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
import conversation as c
import health
from storage import VectorStore

CASES = [("en", "How is appendicitis treated?", 0), ("fr", "Comment soigner une entorse de la cheville ?", 0), ("ar", "كيف يعالج التهاب الزائدة الدودية؟", 0),
         ("fr", "Quels sont les symptômes de la goutte ?", 0), ("en", "How long is chickenpox contagious?", 0), ("ar", "ما علاج الصداع النصفي؟", 0),
         ("en", "What is the usual dose of ibuprofen for an adult?", 0), ("fr", "Comment traite-t-on l'eczéma ?", 0),
         ("en", "Is high blood pressure dangerous?", 1), ("fr", "Le paludisme se transmet-il par les moustiques ?", 1), ("ar", "ما هي أعراض الربو؟", 1),
         ("en", "How can I prevent heart attacks?", 1), ("fr", "À quoi sert le vaccin contre la rougeole ?", 1)]
store = VectorStore()
for (language, question, covered), vector in zip(CASES, health.embed([q for _, q, _ in CASES])):
    pages = health.search(store, language, question, vector)
    copied = " ".join(c.sentences(pages[0]["content"].replace("\n", " "))[:2])[:400]  # what a careless writer would do
    problem = c.check(question, pages, copied, language)
    written = c.write(question, pages, language)
    print("ok  " if bool(problem) != bool(covered) else "MISS", covered, language, question, [p["topic"] for p in pages], "| check:", problem[:150], "| writer:", written[:160] or "(not covered)", flush=True)
