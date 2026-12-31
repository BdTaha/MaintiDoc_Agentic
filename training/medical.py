"""QLoRA fine-tuning of a small model on French medical exam questions (MediQAl, CC-BY 4.0).

  medical.py train    train the adapter (resumes from the last checkpoint)
  medical.py eval     score the base and the fine-tuned model on unseen test questions
  medical.py merge    write the full fine-tuned model for Ollama

Run it with the separate training environment. The GPU must be free: stop Ollama first.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random
import re
import time
import urllib.request
import zipfile

import torch
from huggingface_hub import snapshot_download

BASE, REVISION = "Qwen/Qwen3-1.7B", "70d244cc86cc"
DATASET = "ANR-MALADES/MediQAl"
EXAM_URL = "https://huggingface.co/datasets/qanastek/frenchmedmcqa/resolve/main/DEFT-2023-FULL.zip"
OUT = Path(__file__).resolve().parents[1] / "data" / "medical"
SYSTEM = "Tu es un assistant de révision médicale en français. Réponds brièvement et avec exactitude à la question d'examen."
LETTERS = "abcde"
MAX_TOKENS = 448
# These questions make no sense without their options, so they are never trained as open questions.
NEEDS_OPTIONS = re.compile(r"suivant|proposition|parmi|laquelle|lequel|lesquel|ci-dessous|cochez|sauf|except|fausse?|exacte?|inexact", re.I)


def load(split):
    folder = Path(snapshot_download(DATASET, repo_type="dataset", allow_patterns=["README.md", "mcqu/*"], local_files_only=True))
    text = (folder / "mcqu" / f"{split}.json").read_text(encoding="utf-8")
    try:
        rows = json.loads(text)
    except json.JSONDecodeError:
        rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    if isinstance(rows, dict):
        rows = rows.get("data") or list(rows.values())
    return [row for row in rows if answer(row) in LETTERS and row.get(f"answer_{answer(row)}")]


def answer(row):
    value = str(row["correct_answers"]).strip().lower()
    return value if len(value) == 1 else "?"


def question(row, options=True):
    case = (row.get("clinical_case") or "").strip()
    text = f"{case}\n\n{row['question'].strip()}" if case else row["question"].strip()
    if options:
        text += "\n" + "\n".join(f"{x.upper()}. {row['answer_' + x]}" for x in LETTERS if row.get("answer_" + x))
    return text


def examples(rows):
    """Exam format for every question, plus an open format when the question stands on its own."""
    for row in rows:
        right = answer(row)
        solution = str(row["answer_" + right]).strip()
        yield question(row), f"Réponse {right.upper()} : {solution}"
        if not row.get("clinical_case") and not NEEDS_OPTIONS.search(row["question"]) and len(solution) > 3:
            yield question(row, options=False), solution


def encode(tokenizer, user, reply=None):
    prompt = tokenizer.apply_chat_template([{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                                           tokenize=False, add_generation_prompt=True, enable_thinking=False)
    start = tokenizer(prompt, add_special_tokens=False)["input_ids"]
    return start if reply is None else (start, tokenizer(reply + "<|im_end|>", add_special_tokens=False)["input_ids"])


def model_and_tokenizer(adapter=None, trainable=False):
    from peft import LoraConfig, PeftModel, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    path = snapshot_download(BASE, revision=REVISION, allow_patterns=["*.json", "*.safetensors", "*.txt", "LICENSE"], local_files_only=True)
    tokenizer = AutoTokenizer.from_pretrained(path, padding_side="left")
    model = AutoModelForCausalLM.from_pretrained(path, device_map={"": 0}, dtype=torch.bfloat16, attn_implementation="sdpa",
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                                               bnb_4bit_compute_dtype=torch.bfloat16))
    if adapter:
        model = PeftModel.from_pretrained(model, adapter, is_trainable=trainable)
    elif trainable:
        model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    if trainable:
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        model.enable_input_require_grads()
    return model, tokenizer


def answer_loss(model, ids, mask, labels):
    """Same loss as the model's own, but the 151,000-word output layer runs on the answer tokens only (saves about 1 GB)."""
    causal = model.get_base_model()
    hidden = causal.model(input_ids=ids, attention_mask=mask, use_cache=False).last_hidden_state[:, :-1]
    target = labels[:, 1:]
    wanted = target != -100
    return torch.nn.functional.cross_entropy(causal.lm_head(hidden[wanted]).float(), target[wanted])


def train(args):
    random.seed(0)
    torch.manual_seed(0)
    state_file = OUT / "adapter" / "state.pt"
    resume = state_file.exists() and not args.minutes_test
    model, tokenizer = model_and_tokenizer(str(OUT / "adapter") if resume else None, trainable=True)
    data = []
    held_out = {question(row).lower() for row in load("test")}
    for user, reply in examples([row for row in load("train") if question(row).lower() not in held_out]):
        start, end = encode(tokenizer, user, reply)
        if len(start) + len(end) <= MAX_TOKENS:
            data.append((start, end))
    # Similar lengths together waste little padding; the order of the batches stays random.
    data.sort(key=lambda pair: len(pair[0]) + len(pair[1]))
    batches = [data[i:i + args.batch] for i in range(0, len(data), args.batch)]
    random.shuffle(batches)
    steps = len(batches) // args.accumulate
    weights = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(weights, lr=args.lr, weight_decay=0.01)
    warm = max(1, steps // 20)
    schedule = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda s: min((s + 1) / warm, 0.5 * (1 + math.cos(math.pi * min(1, s / steps)))))
    step = 0
    if resume:
        saved = torch.load(state_file, weights_only=True)
        optimizer.load_state_dict(saved["optimizer"]); schedule.load_state_dict(saved["schedule"]); step = saved["step"]
    print(f"{len(data)} examples, {steps} steps, starting at {step}", flush=True)
    model.train()
    began, total = time.time(), 0.0
    first = step

    def save():
        model.save_pretrained(OUT / "adapter")
        torch.save({"optimizer": optimizer.state_dict(), "schedule": schedule.state_dict(), "step": step}, state_file)

    while step < steps:
        for batch in batches[step * args.accumulate:(step + 1) * args.accumulate]:
            width = max(len(s) + len(e) for s, e in batch)
            ids = torch.full((len(batch), width), tokenizer.pad_token_id)
            labels, mask = torch.full_like(ids, -100), torch.zeros_like(ids)
            for i, (start, end) in enumerate(batch):
                size = len(start) + len(end)
                ids[i, :size] = torch.tensor(start + end); mask[i, :size] = 1
                labels[i, len(start):size] = torch.tensor(end)
            loss = answer_loss(model, ids.cuda(), mask.cuda(), labels.cuda()) / args.accumulate
            loss.backward()
            total += loss.item()
        torch.nn.utils.clip_grad_norm_(weights, 1.0)
        optimizer.step(); schedule.step(); optimizer.zero_grad(set_to_none=True)
        step += 1
        if step % 10 == 0:
            speed = (time.time() - began) / (step - first)
            print(f"step {step}/{steps} loss {total / 10:.3f} | {speed:.1f}s/step, {speed * (steps - step) / 60:.0f} min left | "
                  f"peak {torch.cuda.max_memory_allocated() / 1e9:.2f} GB", flush=True)
            total = 0.0
        if args.minutes_test and time.time() - began > args.minutes_test * 60:
            print(f"trial: {(time.time() - began) / (step - first):.1f}s/step over {step - first} steps, "
                  f"peak {torch.cuda.max_memory_allocated() / 1e9:.2f} GB", flush=True)
            return
        if step % 100 == 0:
            save()
    save()
    print("training finished", flush=True)


def independent_exam():
    """Single-answer questions of FrenchMedMCQA (Apache 2.0), a pharmacy exam that was not used for training."""
    path = OUT / "frenchmedmcqa.zip"
    if not path.exists():
        path.write_bytes(urllib.request.urlopen(EXAM_URL, timeout=60).read())
    rows = []
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            for item in json.loads(archive.read(name).decode("utf-8")):
                if len(item.get("correct_answers") or []) == 1:
                    rows.append({"question": item["question"], "correct_answers": item["correct_answers"][0],
                                 **{"answer_" + x: text for x, text in item["answers"].items()}})
    return rows


class Seen:
    """Find test questions that share most of their words with a training question."""

    def __init__(self, rows):
        self.words = [self.split(row) for row in rows]
        self.index = defaultdict(list)
        for i, words in enumerate(self.words):
            for word in words:
                self.index[word].append(i)

    @staticmethod
    def split(row):
        return frozenset(re.findall(r"\w{4,}", question(row).lower()))

    def similarity(self, row):
        words, shared = self.split(row), Counter()
        for word in words:
            if len(self.index[word]) < 400:
                shared.update(self.index[word])
        return max((len(words & self.words[i]) / len(words | self.words[i]) for i, _ in shared.most_common(5)), default=0)


@torch.inference_mode()
def score(model, tokenizer, rows, native=False, batch=16):
    """Share of questions whose most probable option letter is right. `native` asks the base model in plain chat style."""
    options = [tokenizer.encode(("" if native else " ") + x.upper(), add_special_tokens=False)[0] for x in LETTERS]
    if native:
        ask = "\n\nUne seule réponse est exacte. Réponds uniquement par la lettre de la bonne réponse."
        encoded = [tokenizer(tokenizer.apply_chat_template([{"role": "user", "content": question(row) + ask}], tokenize=False,
                   add_generation_prompt=True, enable_thinking=False), add_special_tokens=False)["input_ids"] for row in rows]
    else:
        encoded = [encode(tokenizer, question(row)) + tokenizer.encode("Réponse", add_special_tokens=False) for row in rows]
    order = sorted(range(len(rows)), key=lambda i: len(encoded[i]))
    right = 0
    for at in range(0, len(order), batch):
        chunk = order[at:at + batch]
        inputs = tokenizer.pad({"input_ids": [encoded[i] for i in chunk]}, return_tensors="pt").to("cuda")
        logits = model(**inputs, logits_to_keep=1).logits[:, -1, options]
        for i, pick in zip(chunk, logits.argmax(-1).tolist()):
            right += LETTERS[pick] == answer(rows[i])
    return round(right / len(rows), 3)


def evaluate(args):
    seen = Seen(load("train"))
    model, tokenizer = model_and_tokenizer(str(OUT / "adapter"))
    model.eval()
    result = {}
    # MediQAl's test split keeps only questions that three 7-8B models all answered wrongly, so it is reported as "hard".
    for name, rows in (("FrenchMedMCQA (independent)", independent_exam()), ("MediQAl validation", load("validation")),
                       ("MediQAl test (hard questions only)", load("test"))):
        random.Random(0).shuffle(rows)
        chosen = []
        for row in rows:
            if len(question(row)) < 1100 and seen.similarity(row) <= 0.4:
                chosen.append(row)
            if len(chosen) == args.count:
                break
        with model.disable_adapter():
            before = max(score(model, tokenizer, chosen, native=True), score(model, tokenizer, chosen))
        result[name] = {"questions": len(chosen), "base_best_format": before, "fine_tuned": score(model, tokenizer, chosen)}
        print(name, result[name], flush=True)
    (OUT / "evaluation.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


def merge(args):
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer
    path = snapshot_download(BASE, revision=REVISION, allow_patterns=["*.json", "*.safetensors", "*.txt", "LICENSE"], local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(path, dtype=torch.bfloat16, device_map="cpu")
    model = PeftModel.from_pretrained(model, str(OUT / "adapter")).merge_and_unload()
    model.save_pretrained(args.to)
    AutoTokenizer.from_pretrained(path).save_pretrained(args.to)
    print("merged into", args.to)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser("train"); p.set_defaults(run=train)
    p.add_argument("--batch", type=int, default=4); p.add_argument("--accumulate", type=int, default=4)
    p.add_argument("--lr", type=float, default=2e-4); p.add_argument("--minutes-test", type=float, default=0)
    p = commands.add_parser("eval"); p.set_defaults(run=evaluate); p.add_argument("--count", type=int, default=600)
    p = commands.add_parser("merge"); p.set_defaults(run=merge); p.add_argument("--to", required=True)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    args.run(args)
