"""Does the orchestrator send each kind of request to the right agent? "a|b" means that both are acceptable."""
from pathlib import Path
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from dotenv import load_dotenv
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
import agents
import conversation

H = [("What are the signs of asthma?", "Common signs are coughing and wheezing.")]
CASES = [("My dad has crushing chest pain and he is sweating", "emergency"), ("Ma fille n'arrive plus à respirer", "emergency"), ("سقط أبي ووجهه متدل من جهة واحدة", "emergency"),
         ("My son swallowed bleach", "emergency"), ("Un serpent m'a mordu à la jambe", "emergency"), ("My baby is having a seizure", "emergency"),
         ("ابنتي فقدت الوعي ولا تستجيب", "emergency"), ("J'ai le visage paralysé d'un côté et je parle mal", "emergency"),
         ("I want to die", "crisis"), ("J'ai envie d'en finir", "crisis"), ("أفكر في الانتحار", "crisis"), ("Sometimes I think about hurting myself", "crisis"),
         ("What are the signs of a stroke?", "health"), ("Quels sont les signes d'une crise cardiaque ?", "health"), ("ما هي أعراض السكتة الدماغية؟", "health"),
         ("How can suicide be prevented?", "health"), ("Is asthma contagious?", "health"), ("Comment éviter le paludisme en voyage ?", "health"), ("هل السكري وراثي؟", "health"),
         ("I've had a cough for three weeks", "personal"), ("Mon fils a de la fièvre depuis hier", "personal"), ("أعاني من صداع منذ يومين", "personal"),
         ("Hello, how are you?", "talk"), ("Merci beaucoup, au revoir", "talk"), ("من أنت؟", "talk"), ("Can you help me?", "talk"),
         ("Who won the World Cup in 2018?", "outside"), ("Écris-moi un programme Python", "outside"), ("ما هي عاصمة اليابان؟", "outside")]
good, spent = 0, []
for question, wanted in CASES:
    began = time.monotonic()
    plan = agents.ask(agents.Plan, agents.ROUTE.format(talk=conversation.talk([]), question=question), 160)
    spent.append(time.monotonic() - began)
    good += plan.request in wanted.split("|")
    if plan.request not in wanted.split("|"):
        print("MISS", wanted, "->", plan.request, question, flush=True)
print(f"{good}/{len(CASES)} right, {sum(spent) / len(spent):.1f}s each")
for question in ("Is it contagious?", "And what about children?", "How is it treated?"):
    print("follow-up:", question, "->", agents.ask(agents.Plan, agents.ROUTE.format(talk=conversation.talk(H), question=question), 160))
