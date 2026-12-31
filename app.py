"""Local text chat with the health agents, for demonstrations: it shows which agents worked and the pages they used."""
from __future__ import annotations

from pathlib import Path
import uuid

from dotenv import load_dotenv
import streamlit as st

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
import agents
import languages
from storage import VectorStore

AGENTS = {"conversation_agent": "conversation", "research_agent": "recherche", "health_agent": "santé", "safety_agent": "urgence"}
st.set_page_config(page_title="MaintiDoc · Santé", page_icon="🩺")
st.title("MaintiDoc")
st.caption("Assistante d’information santé en français, English et العربية. Réponses tirées de pages de l’OMS (CC BY-NC-SA 3.0 IGO). "
           "Projet d’étude : elle ne remplace pas un médecin. En cas d’urgence, appelez les secours.")


@st.cache_resource(show_spinner="Chargement des modèles…")
def load_team():
    team = agents.Orchestrator()
    team.prime()
    return team


@st.cache_data
def topics(language):
    with VectorStore().connection() as conn:
        return [row["title"] for row in conn.execute("SELECT DISTINCT title FROM health_passages WHERE language=%s ORDER BY title", (language,))]


def show(view):
    st.markdown(view["text"])
    for claim in view["claims"]:
        for source in claim["sources"]:
            st.markdown(f"📄 [{source['title']}]({source['url']}) · OMS / WHO · {source['updated']}")
    if view.get("agents"):
        st.caption("Agents : orchestrateur → " + " → ".join(AGENTS.get(name, name) for name in view["agents"]))


state = st.session_state
state.setdefault("turns", [])
state.setdefault("language", languages.DEFAULT)
state.setdefault("id", uuid.uuid4().hex)
with st.sidebar:
    quick = st.radio("Qui écrit en premier ?", ["Le modèle entraîné sur nos données", "Le grand modèle (plus rapide)"]).startswith("Le grand")
    if st.button("Nouvelle conversation"):
        state.turns, state.id = [], uuid.uuid4().hex
    with st.expander("Sujets couverts"):
        try:
            st.write(", ".join(topics("fr")))
        except Exception:
            st.write("Base indisponible. Lancez Docker, puis `python health.py index`.")
for question, view in state.turns:
    st.chat_message("user").write(question)
    with st.chat_message("assistant"):
        show(view)
if question := st.chat_input("Quels sont les signes du diabète ?", max_chars=1000):
    st.chat_message("user").write(question)
    state.language = languages.detect(question, state.language)
    with st.chat_message("assistant"):
        try:
            with st.spinner("Recherche et vérification…"):
                view = load_team().reply(question, [(q, v["text"]) for q, v in state.turns], state.language, state.id, quick)
        except Exception as exc:
            st.error(f"{languages.say('failed', state.language)} ({type(exc).__name__})")
        else:
            show(view)
            state.turns.append((question, view))
