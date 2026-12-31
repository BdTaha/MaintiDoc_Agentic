"""French, English and standard Arabic: fixed sentences and detection of the language of a typed message."""
from __future__ import annotations

import re

NAMES = {"fr": "français", "en": "anglais", "ar": "arabe standard moderne"}
DEFAULT = "fr"
TEXTS = {
    "greeting": {"fr": "Bonjour, ici MaintiDoc, votre assistante d’information santé. Que voulez-vous savoir ?",
                 "en": "Hello, this is MaintiDoc, your health information assistant. What would you like to know?",
                 "ar": "مرحبا، معك مينتي دوك للمعلومات الصحية. ماذا تود أن تعرف؟"},
    "waiting": {"fr": "Un instant, je vérifie.", "en": "One moment, let me check.", "ar": "لحظة من فضلك، سأتحقق."},
    "failed": {"fr": "Je n’ai pas pu répondre cette fois. Réessayez dans un instant.",
               "en": "I could not answer this time. Please try again in a moment.",
               "ar": "لم أتمكن من الإجابة هذه المرة. حاول مرة أخرى بعد قليل."},
    "reset": {"fr": "D’accord, on repart de zéro. Quelle est votre question ?",
              "en": "All right, let us start again. What is your question?",
              "ar": "حسنا، لنبدأ من جديد. ما هو سؤالك؟"},
}
_COMMON = {
    "fr": set("le la les un une des du de est que qui quel quelle quels quelles où ou pour dans sur avec peut on "
              "il elle je vous ce cette pas et à au aux comment combien pourquoi signifie sont faire si".split()),
    "en": set("the a an is are what which who where when how why does do can could of to in on for with from it "
              "this that and not i you we my mean means should if many much there".split()),
}
_ARABIC = re.compile(r"[\u0621-\u064a]")


def say(key, language):
    return TEXTS[key].get(language, TEXTS[key][DEFAULT])


def detect(text, default=DEFAULT):
    """Language of a typed message. A bare code or an unclear phrase keeps the current language."""
    if _ARABIC.search(text):
        return "ar"
    words = re.findall(r"[^\W\d_]+", text.casefold().replace("’", "'"))
    score = {name: sum(word in common for word in words) for name, common in _COMMON.items()}
    if score["fr"] == score["en"]:
        return "fr" if re.search(r"[éèêàùçœ]", text) else default
    return max(score, key=score.get)
