"""Search in our health pages (WHO fact sheets in French, English and Arabic).

  python health.py index   store the passages of data/health/passages.jsonl with their BGE-M3 vectors

Meaning and exact words are both used. Every passage keeps its page address, title and date.
"""
from __future__ import annotations

import functools
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
PASSAGES = ROOT / "data" / "health" / "passages.jsonl"
TEXT_MODEL = "BAAI/bge-m3"
# Duplicate weight formats that are never loaded.
IGNORED_FILES = ["onnx/*", "openvino/*", "imgs/*", "*.h5", "*.msgpack"]
VECTORS = PASSAGES.with_name("vectors.npz")     # optional, from dataset/embed_gpu.py
# Below this similarity, the pages do not talk about the question. Measured by dataset/measure_search.py.
MIN_SIMILARITY = 0.50
SCHEMA = """
CREATE TABLE IF NOT EXISTS health_passages (
  passage_id text PRIMARY KEY,
  topic text NOT NULL,
  language text NOT NULL CHECK (language IN ('fr', 'en', 'ar')),
  title text NOT NULL,
  section text NOT NULL,
  url text NOT NULL,
  updated text NOT NULL,
  content text NOT NULL,
  words tsvector NOT NULL,
  embedding vector(1024) NOT NULL
);
CREATE INDEX IF NOT EXISTS health_passages_words ON health_passages USING gin (words);
"""
_CONFIG = {"fr": "french", "en": "english", "ar": "arabic"}


@functools.lru_cache(maxsize=1)
def encoder():
    from huggingface_hub import snapshot_download
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(snapshot_download(TEXT_MODEL, local_files_only=True, ignore_patterns=IGNORED_FILES), device="cpu")
    model.max_seq_length = 512
    return model


def embed(texts):
    return encoder().encode(texts, normalize_embeddings=True, batch_size=16, show_progress_bar=False)


def index(store):
    """Replace the whole index in one transaction, so that a failure keeps the previous one."""
    rows = [json.loads(line) for line in open(PASSAGES, encoding="utf-8")]
    vectors = {}
    if VECTORS.exists():
        import numpy as np
        saved = np.load(VECTORS)
        known = dict(zip(saved["ids"].tolist(), saved["vectors"]))
        vectors = {i: known[row["id"]] for i, row in enumerate(rows) if row["id"] in known}
    order = sorted(set(range(len(rows))) - set(vectors), key=lambda i: len(rows[i]["text"]))
    for at in range(0, len(order), 64):
        chunk = order[at:at + 64]
        vectors.update(zip(chunk, embed([f"{rows[i]['title']} - {rows[i]['section']}\n{rows[i]['text']}" for i in chunk])))
        print(f"{at + len(chunk)}/{len(order)}", flush=True)
    with store.connection() as conn:
        conn.execute(SCHEMA)
        conn.execute("DELETE FROM health_passages")
        for i, row in enumerate(rows):
            conn.execute("""INSERT INTO health_passages VALUES (%s,%s,%s,%s,%s,%s,%s,%s,to_tsvector(%s::regconfig,%s),%s)""",
                         (row["id"], row["topic"], row["language"], row["title"], row["section"], row["url"], row["updated"], row["text"],
                          _CONFIG[row["language"]], f"{row['title']} {row['section']} {row['text']}", vectors[i]))
    return len(rows)


# What people ask about, and the words of the section titles that answer it.
_INTENTS = [
    (r"\bsigns?\b|symptom|signes?\b|symptôme|reconna[iî]t|أعراض|علامات", r"sign|symptom|symptôme|manifestation|أعراض|علامات"),
    (r"treat|cure|medicine|medication|therap|trait|soign|guéri|médicament|علاج|يعالج|دواء|أدوية|شفاء", r"treat|manag|care|therap|trait|prise en charge|soin|علاج|تدبير|رعاية"),
    (r"prevent|avoid|protect|vaccin|prév|évit|protég|وقاية|أحمي|تجنب|لقاح|أتجنب|الوقاية", r"prevent|vaccin|self-care|prév|autoprise|وقاية|الوقاية|لقاح|تطعيم|تمنيع|الذاتية"),
    (r"\bcauses?\b|why|risk|pourquoi|risque|سبب|أسباب|لماذا|خطر", r"cause|risk|factor|risque|facteur|سبب|أسباب|خطر|عوامل"),
    (r"contagi|spread|transmi|catch|attrap|معد|ينتقل|تنتقل|انتقال|عدوى", r"transmi|spread|propag|انتقال|سراية|العدوى"),
    (r"diagnos|test|screen|dépist|تشخيص|فحص|كشف", r"diagnos|test|screen|dépist|detect|تشخيص|فحص|كشف"),
]


def wanted_sections(question):
    """A pattern for the section titles that usually answer this question, or one that matches nothing."""
    return "|".join(titles for asked, titles in _INTENTS if re.search(asked, question, re.I)) or "^$"


def search(store, language, question, vector, top_k=3):
    """The best passages in the caller's language, by meaning and by words (reciprocal rank fusion)."""
    config = _CONFIG[language]
    terms = " or ".join(re.findall(r"\w{2,}", question)[:40])
    with store.connection() as conn:
        rows = conn.execute("""
            WITH dense AS (
              SELECT passage_id, 1 - (embedding <=> %(v)s) AS similarity, row_number() OVER (ORDER BY embedding <=> %(v)s) AS place
              FROM health_passages WHERE language=%(l)s ORDER BY embedding <=> %(v)s LIMIT 40),
            lexical AS (
              SELECT passage_id, row_number() OVER (ORDER BY ts_rank_cd(words, q) DESC, passage_id) AS place
              FROM health_passages, websearch_to_tsquery(%(c)s::regconfig, %(t)s) q
              WHERE language=%(l)s AND words @@ q ORDER BY ts_rank_cd(words, q) DESC, passage_id LIMIT 20)
            SELECT p.passage_id, p.topic, p.title, p.section, p.url, p.updated, p.content, d.similarity
            FROM dense d LEFT JOIN lexical x USING (passage_id) JOIN health_passages p USING (passage_id)
            ORDER BY (1.0 / (10 + d.place) + coalesce(0.3 / (10 + x.place), 0)) * CASE WHEN p.section ~* %(s)s THEN 1.3 ELSE 1 END DESC, p.passage_id LIMIT %(k)s""",
            {"v": vector, "l": language, "c": config, "t": terms, "k": top_k, "s": wanted_sections(question)}).fetchall()
    return [{**row, "similarity": round(float(row["similarity"]), 3)} for row in rows]


if __name__ == "__main__":
    from dotenv import load_dotenv
    from storage import VectorStore
    load_dotenv(ROOT / ".env", encoding="utf-8-sig")
    if sys.argv[1:] != ["index"]:
        raise SystemExit(__doc__)
    print("indexed", index(VectorStore()), "passages")
