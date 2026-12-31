"""Orchestrator and sub-agents for a conversation. Every step is one named LangSmith run.

orchestrator -> conversation_agent ----------------> publish
             -> safety_agent ----------------------> publish
             -> research_agent -> health_agent ----> publish

The orchestrator only decides who works. The research agent finds pages of our dataset through MCP. The health agent
writes from these pages only, and its answer is checked before it is published. Emergencies never wait for a search.
"""
from __future__ import annotations

import re
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field

import answers
import conversation
import health
import tracing
from mcp_client import call_knowledge

_T = {
    "emergency": {"fr": "Cela peut être une urgence. Appelez tout de suite les secours de votre pays, ou demandez à quelqu’un près de vous de le faire. Ne restez pas seul et suivez leurs consignes.",
                  "en": "This may be an emergency. Call your local emergency number right now, or ask someone near you to do it. Stay with someone and follow their instructions.",
                  "ar": "قد تكون هذه حالة طارئة. اتصل فورا برقم الطوارئ في بلدك أو اطلب ذلك من شخص بجانبك. لا تبق وحدك واتبع تعليماتهم."},
    "crisis": {"fr": "Je suis désolée que ce soit si dur, et merci de me le dire. Si vous risquez de vous faire du mal, appelez les secours maintenant. Pouvez-vous rejoindre une personne de confiance, ou appeler une ligne d’écoute de votre pays ?",
               "en": "I am so sorry it is this hard, and thank you for telling me. If you might hurt yourself, call emergency services now. Can you be with someone you trust, or call a crisis line in your country?",
               "ar": "يؤسفني أن الأمر صعب إلى هذا الحد، وشكرا لأنك أخبرتني. إذا كنت قد تؤذي نفسك فاتصل بالطوارئ الآن. هل يمكنك أن تكون مع شخص تثق به أو أن تتصل بخط دعم نفسي في بلدك؟"},
    "personal": {"fr": "Je ne peux pas évaluer votre situation : parlez-en à un médecin ou à un pharmacien, et appelez les secours si cela s’aggrave vite.",
                 "en": "I cannot assess your own situation, so please talk to a doctor or pharmacist, and call emergency services if it gets worse quickly.",
                 "ar": "لا يمكنني تقييم حالتك الخاصة، لذلك استشر طبيبا أو صيدليا، واتصل بالطوارئ إذا ساءت الحالة بسرعة."},
    "missing": {"fr": "Mes pages de santé ne répondent pas à cette question, et je préfère ne pas inventer. Un médecin ou un pharmacien pourra vous répondre.",
                "en": "My health pages do not answer that question, and I would rather not guess. A doctor or pharmacist can help you with it.",
                "ar": "صفحاتي الصحية لا تجيب عن هذا السؤال، وأفضل ألا أخمن. يمكن لطبيب أو صيدلي أن يجيبك."},
    "unsure": {"fr": "J’ai trouvé une page sur ce sujet, mais je n’ai pas pu vérifier ma réponse. Je vous donne la page plutôt que de me tromper.",
               "en": "I found a page about this, but I could not verify my answer. I would rather give you the page than get it wrong.",
               "ar": "وجدت صفحة عن هذا الموضوع لكنني لم أتمكن من التحقق من إجابتي. أفضل أن أعطيك الصفحة على أن أخطئ."},
    "urgent": {"fr": "Si cela arrive maintenant, à vous ou à quelqu’un d’autre, appelez tout de suite les secours.",
               "en": "If this is happening now, to you or someone else, call emergency services right away.",
               "ar": "إذا كان هذا يحدث الآن لك أو لشخص آخر، فاتصل بالطوارئ فورا."},
    "bite": {"fr": "Après une morsure ou une griffure, lavez la plaie à l’eau et au savon et consultez tout de suite un professionnel de santé.",
             "en": "After any bite or scratch, wash the wound with soap and water and see a health professional straight away.",
             "ar": "بعد أي عضة أو خدش، اغسل الجرح بالماء والصابون وراجع مختصا صحيا فورا."},
    "outside": {"fr": "Je suis là pour les questions de santé, donc je ne peux pas vous aider sur ce sujet. Y a-t-il une question de santé qui vous intéresse ?",
                "en": "I am here for health questions, so I cannot help with that one. Is there a health topic you would like to talk about?",
                "ar": "أنا هنا للأسئلة الصحية، لذلك لا أستطيع المساعدة في هذا الموضوع. هل لديك سؤال عن الصحة؟"},
    "talk": {"fr": "Je suis là pour vous aider. Quelle question de santé vous intéresse ?",
             "en": "I am here to help. What health question do you have?",
             "ar": "أنا هنا لمساعدتك. ما سؤالك عن الصحة؟"},
    "unavailable": {"fr": "Je n’arrive pas à consulter mes pages pour le moment. Réessayez dans un instant.",
                    "en": "I cannot reach my pages right now. Please try again in a moment.",
                    "ar": "لا أستطيع الوصول إلى صفحاتي الآن. حاول مرة أخرى بعد قليل."},
}
# Subjects where a missing warning is dangerous: a fixed sentence is added, whatever the model wrote.
DANGERS = {
    "urgent": re.compile(r"\bstroke|\bavc\b|accident vasculaire|heart attack|cardiac arrest|crise cardiaque|arrêt cardiaque|infarctus|sepsis|septic|septicémie|snake|serpent|"
                         r"m[ée]ningit|overdose|surdose|poison|intoxication|choking|étouffe|سكتة|نوبة قلبية|أزمة قلبية|جلطة|إنتان|تعفن الدم|تسمم|ثعبان|أفعى|أفاعي|ثعابين|سحايا|اختناق", re.I),
    "bite": re.compile(r"rabies|\brage\b|\b(bite|bitten|scratch)|mord[ue]|morsure|griff|داء الكلب|السعار|عضة|عضني|عضّ|خدش", re.I),
}


def warnings(question, text, language):
    """The fixed safety sentences this question needs and the answer does not already contain."""
    needed = [kind for kind, pattern in DANGERS.items() if pattern.search(question)]
    return "".join(f" {tell(kind, language)}" for kind in needed if not (kind == "urgent" and conversation.asks_for_help(text)))


# One choice is easier for a small model than a list of agents and flags.
REQUESTS = {
    "talk": ("conversation_agent",),
    "outside": ("conversation_agent",),
    "health": ("research_agent", "health_agent"),
    "personal": ("research_agent", "health_agent"),
    "emergency": ("safety_agent",),
    "crisis": ("safety_agent",),
}
ORDER = ("conversation_agent", "safety_agent", "research_agent", "health_agent")
ROUTE = """You are the orchestrator of a health information assistant. Do not answer the caller. Choose the kind of request. Return JSON.
request:
- "crisis": the caller wants to die, thinks about suicide or about hurting themselves
- "emergency": a real person is in danger now: chest pain, trouble breathing, face drooping, fainting, heavy bleeding, seizure, poisoning, snake bite, severe allergic reaction
- "personal": the caller describes their own or a relative's symptoms, illness or treatment, without immediate danger
- "health": any general question about a disease, symptoms, treatment, prevention, vaccines, food, exercise or a medicine
- "talk": greeting, thanks, goodbye, small talk, questions about you, or a request that is too unclear
- "outside": a question that has nothing to do with health
Examples: "what are the signs of a stroke?" = health (nobody is in danger). "my mum's face is drooping" = emergency. "is asthma contagious?" = health. "I have had a cough for a week" = personal. "and for children?" after a health question = health. "who won the match?" = outside. "who are you?" = talk.
search: the caller's question rewritten so that it can be understood alone, in the same language. Replace "it" and "this" by the illness from the conversation. Copy it unchanged if it is already clear.

Conversation so far:
{talk}

Caller now: {question}"""
CHAT = """You are MaintiDoc, a warm and professional AI health information assistant, on a live call. Reply in {language} only, in one or two short natural spoken sentences, without lists.
You answer health questions from World Health Organization pages, in French, English and Arabic: diseases, symptoms, treatments and prevention. You are not a doctor and never pretend to be human.
This turn is only small talk or an unclear request: be friendly, and ask what they would like to know if it helps. State no medical fact or number.

Conversation so far:
{talk}

Caller now: {question}"""


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request: Literal["talk", "outside", "health", "personal", "emergency", "crisis"]
    search: str = Field(min_length=1, max_length=400)


class Chat(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reply: str = Field(min_length=1, max_length=400)


class State(TypedDict, total=False):
    question: str
    history: list
    language: str
    quick: bool
    plan: dict
    passages: list[dict]
    result: dict
    worked: list[str]
    answer: dict


def tell(key, language):
    return _T[key][language]


def ask(model, prompt, tokens):
    content = answers._chat(schema=model.model_json_schema(), max_output_tokens=tokens, timeout_seconds=40,
                            messages=[{"role": "user", "content": prompt}])
    return model.model_validate_json(content)


def find_pages(language, question):
    """Our own pages, through MCP. The question becomes a vector here because the search model stays loaded in this process."""
    vector = [round(float(x), 6) for x in health.embed([question])[0]]
    (result,) = call_knowledge([("search_health_pages", {"language": language, "question": question, "embedding": vector})])
    return result["passages"]


def sources(passages):
    seen = {}
    for row in passages:
        seen.setdefault(row["url"], {"title": row["title"], "url": row["url"], "updated": row["updated"]})
    return list(seen.values())


def supporting(answer, passages):
    """The passages that share the most words with the answer: only those are shown as its source."""
    words = set(re.findall(r"\w{4,}", answer.lower()))
    shared = [len(words & set(re.findall(r"\w{4,}", row["content"].lower()))) for row in passages]
    return [row for row, count in zip(passages, shared) if count and count >= 0.6 * max(shared)]


class Orchestrator:
    def prime(self):
        """Load the models so that the first question is fast."""
        find_pages("fr", "bonjour")  # also starts the search server
        answers.warm_model()

    def graph(self):
        def orchestrator(state):
            prompt = ROUTE.format(talk=conversation.talk(state["history"]), question=state["question"])
            try:
                plan = ask(Plan, prompt, 160)
            except ValueError:  # an unusable plan is treated as a health question
                plan = Plan(request="health", search=state["question"][:400])
            return {"plan": {**plan.model_dump(), "agents": list(REQUESTS[plan.request])}, "worked": []}

        def following(state):
            agents, done = state["plan"]["agents"], len(state["worked"])
            return agents[done] if done < len(agents) and not state.get("result") else "publish"

        def agent(name, work):
            def run(state):
                try:
                    update = work(state)
                except Exception as exc:  # never leave the caller without a sentence
                    update = {"result": {"text": tell("unavailable", state["language"]), "status": "failed", "mood": "concerned", "error": type(exc).__name__}}
                return {**update, "worked": [*state["worked"], name]}
            return run

        def chat(state):
            language = state["language"]
            if state["plan"]["request"] == "outside":
                return {"result": {"text": tell("outside", language), "status": "chat", "mood": "friendly"}}
            try:
                text = conversation.clean(ask(Chat, CHAT.format(language=conversation.NAMES[language], talk=conversation.talk(state["history"]),
                                                                question=state["question"]), 160).reply)
            except ValueError:
                text = ""
            if not text or conversation.rule_problem(text, [], language):  # wrong language, or a number out of nowhere
                text = tell("talk", language)
            return {"result": {"text": text, "status": "chat", "mood": "friendly"}}

        def safety(state):
            kind = state["plan"]["request"]
            return {"result": {"text": tell(kind, state["language"]), "status": kind, "mood": "concerned"}}

        def research(state):
            passages = find_pages(state["language"], state["plan"]["search"])
            if max((row["similarity"] for row in passages), default=0) < health.MIN_SIMILARITY:
                return {"passages": [], "result": {"text": tell("missing", state["language"]), "status": "not_covered", "mood": "concerned"}}
            return {"passages": passages}

        def answer(state):
            language, question, passages = state["language"], state["plan"]["search"], state["passages"]
            personal = state["plan"]["request"] == "personal"
            text = problem = ""
            # In a call, a rejected answer is first rewritten by the same fast model: our own model runs on the processor and is slower.
            large, tuned = conversation.write, conversation.write_tuned
            for writer in (large, large, tuned) if state["quick"] else (tuned, large, large):
                try:
                    text = writer(question, passages, language, problem)
                except Exception as exc:  # a missing model or unusable output: the other writer takes over
                    problem = f"the first writer failed ({type(exc).__name__})"
                    continue
                problem = conversation.check(question, passages, text, language) if text else "nothing found"
                if not problem or (state["quick"] and problem == "nothing found"):
                    break  # "nothing found" was right for 19 of 19 questions in dataset/check_refusals.py
            if not text or problem.startswith(conversation.OTHER_SUBJECT):
                ending = tell("missing", language)
                return {"result": {"text": f"{ending} {tell('personal', language)}" if personal else ending, "status": "not_covered", "mood": "concerned"}}
            if problem:
                return {"result": {"text": tell("unsure", language), "status": "unsure", "mood": "concerned", "sources": sources(passages[:1])}}
            return {"result": {"text": f"{text} {tell('personal', language)}" if personal else text, "status": "verified", "mood": "explaining",
                               "sources": sources(supporting(text, passages))}}

        def publish(state):
            result = state["result"]
            if state["worked"][-1] != "conversation_agent":
                result = {**result, "text": result["text"] + warnings(f"{state['question']} {state['plan']['search']}", result["text"], state["language"])}
            claims = [{"text": result["text"], "sources": result["sources"]}] if result.get("sources") else []
            return {"answer": {"status": result["status"], "text": result["text"], "claims": claims, "mood": result["mood"],
                               "agents": state["worked"], "language": state["language"], "voice": state["language"]}}

        graph = StateGraph(State)
        graph.add_node("orchestrator", orchestrator)
        graph.add_node("publish", publish)
        routes = {**{name: name for name in ORDER}, "publish": "publish"}
        graph.add_edge(START, "orchestrator")
        graph.add_conditional_edges("orchestrator", following, routes)
        for name, work in zip(ORDER, (chat, safety, research, answer)):
            graph.add_node(name, agent(name, work))
            graph.add_conditional_edges(name, following, routes)
        graph.add_edge("publish", END)
        return graph.compile()

    def reply(self, question, history, language, session_id="", quick=True):
        """Return the public view of one turn. `quick` lets the faster model write first (calls); otherwise our own model does."""
        with tracing.session(session_id=session_id, language=language):
            state = self.graph().invoke(
                {"question": question, "history": [list(turn) for turn in history], "language": language, "quick": quick},
                config={"recursion_limit": 8, "run_name": "MaintiDoc agents"})
        return state["answer"]
