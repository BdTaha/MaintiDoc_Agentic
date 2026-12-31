"""Collect the approved medical pages and cut them into passages that keep their source.

WHO fact sheets (French, English, Arabic): WHO publications are CC BY-NC-SA 3.0 IGO; non-commercial use only.
Pages are kept in data/health/pages, so a second run downloads nothing.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "health"
WHO = """anaemia animal-bites antimicrobial-resistance anxiety-disorders asthma autism-spectrum-disorders bipolar-disorder
breast-cancer burns cancer cardiovascular-diseases-(cvds) cervical-cancer chlamydia cholera
chronic-obstructive-pulmonary-disease-(copd) coronavirus-disease-(covid-19) deafness-and-hearing-loss dementia
dengue-and-severe-dengue depression diabetes diarrhoeal-disease endometriosis epilepsy falls healthy-diet hepatitis-a
hepatitis-b hepatitis-c hiv-aids hypertension influenza-(seasonal) kidney-disease leishmaniasis low-back-pain lung-cancer
malaria measles meningitis menopause mental-disorders multiple-sclerosis obesity-and-overweight oral-health osteoarthritis
parkinson-disease physical-activity pneumonia polycystic-ovary-syndrome pre-eclampsia rabies rheumatoid-arthritis
schizophrenia sepsis sickle-cell-disease snakebite-envenoming stroke tetanus tobacco tuberculosis""".split()
LICENCE = "CC BY-NC-SA 3.0 IGO (WHO)"
SKIP = re.compile(r"(?i)who response|who’s response|action de l|riposte de l|l.oms|réponse de l|références?$|references?$|استجابة|عمل المنظمة|"
                  r"منظمة الصحة|المراجع|related")


class Article(HTMLParser):
    """Headings, paragraphs and list items of a WHO article."""
    def __init__(self):
        super().__init__()
        self.lines, self.text, self.depth, self.on = [], "", 0, False

    def flush(self, kind=""):
        text = re.sub(r"\s+", " ", self.text).strip()
        if text:
            self.lines.append((kind, text))
        self.text = ""

    def handle_starttag(self, tag, attrs):
        if tag == "article":
            self.on = True
        elif self.on and tag in ("p", "li", "h2", "h3", "h4", "div", "ul", "ol", "table"):
            self.flush()

    def handle_endtag(self, tag):
        if not self.on:
            return
        if tag == "article":
            self.flush()
            self.on = False
        elif tag in ("h2", "h3", "h4"):
            self.flush("h")
        elif tag in ("p", "li", "div"):
            self.flush("li" if tag == "li" else "")

    def handle_data(self, data):
        if self.on:
            self.text += data


def fetch(client, name, url):
    path = DATA / "pages" / name
    if not path.exists():
        response = client.get(url)
        if response.status_code == 404:
            print("missing page:", url)
            return ""
        response.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
        time.sleep(0.5)  # stay gentle with free public sites
    return path.read_text(encoding="utf-8")


def who(client, job):
    topic, language = job
    prefix = "" if language == "en" else language + "/"
    url = f"https://www.who.int/{prefix}news-room/fact-sheets/detail/{topic}"
    page = fetch(client, f"who-{topic}-{language}.html", url)
    parser = Article()
    parser.feed(page)
    if not page:
        return {}, []
    title = re.search(r'property="og:title" content="([^"]*)"', page) or re.search(r"<title>([^<]*)", page)
    stamp = re.findall(r'class="timestamp">([^<{#]*)<', page)
    return {"topic": topic, "language": language, "url": url, "title": unescape(title.group(1)).strip(" ,\u200e\u200f"),
            "updated": unescape(stamp[0]).strip() if stamp else ""}, parser.lines


def passages(meta, lines, target=700, longest=1100):
    """Group lines of one section into passages of a readable size."""
    found, section, skipped, buffer, intro = [], meta["title"], False, [], ""

    def close():
        text = "\n".join(buffer).strip()
        buffer.clear()
        right_language = bool(re.search(r"[\u0621-\u064a]{3}", text)) == (meta["language"] == "ar")  # some pages are partly untranslated
        if len(text) >= 120 and not skipped and right_language:
            found.append({**meta, "section": section, "text": text, "licence": LICENCE,
                          "id": f"{meta['topic']}-{meta['language']}-{hashlib.sha256(text.encode()).hexdigest()[:8]}"})
    for kind, text in lines:
        text = re.sub(r"\s*\((?:\d+[,;–-]?\s*)+\)", "", text)       # reference marks
        text = re.sub(r"\[[^\]]{0,25}\]", "", text).strip()
        if kind == "h":
            close()
            section, skipped, intro = text, bool(SKIP.search(text)), ""
            continue
        for part in ([text] if len(text) <= longest else re.split(r"(?<=[.!?؟])\s+", text)):
            if sum(map(len, buffer)) + len(part) > (longest if len(buffer) < 2 else target):
                close()
                if kind == "li" and intro:  # a list cut in two keeps the sentence that introduces it
                    buffer.append(intro)
            buffer.append(("- " if kind == "li" else "") + part)
        if kind != "li":
            intro = text if text.endswith(":") and len(text) < 300 else ""
    close()
    return found


def main():
    jobs = [(topic, language) for topic in WHO for language in ("fr", "en", "ar")]
    with httpx.Client(headers={"User-Agent": "study-dataset-collector/1.0"}, timeout=40,
                      follow_redirects=True) as client, ThreadPoolExecutor(4) as pool:
        pages = list(pool.map(lambda job: who(client, job), jobs))
    rows = {}
    for meta, lines in pages:
        if not lines:
            print("no text:", meta.get("url", "missing page"))
            continue
        for row in passages(meta, lines):
            rows.setdefault(row["id"], row)
    with open(DATA / "passages.jsonl", "w", encoding="utf-8") as out:
        out.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows.values())
    size = sum(path.stat().st_size for path in (DATA / "pages").iterdir())
    print(f"{len(pages)} pages, {size / 1e6:.1f} MB, {len(rows)} passages")


if __name__ == "__main__":
    main()
