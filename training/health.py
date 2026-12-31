"""QLoRA fine-tuning of a small model on our own dataset: health questions with full answers in French, English and Arabic.

  health.py train   train the adapter (resumes from the last checkpoint)
  health.py eval    write the answers of the base and the fine-tuned model to the unseen questions, and compare them
  health.py merge   write the full fine-tuned model for Ollama

Run it with the separate training environment. The GPU must be free: stop Ollama first.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import random
import re
import time

import torch

import medical
from medical import answer_loss, merge, model_and_tokenizer

OUT = medical.OUT = Path(__file__).resolve().parents[1] / "data" / "health"
# The assistant must send exactly this text and this layout, or the model leaves the situation it was trained for.
SYSTEM = medical.SYSTEM = (
    "You are MaintiDoc, a friendly and professional health information assistant. Answer in the language of the question, in two to four "
    "natural sentences. When passages are given, use only their facts. You are not a doctor: do not diagnose, send personal problems to a "
    "health professional and emergencies to emergency services. If you do not know, say so.")
MAX_TOKENS = 1536


def prompt(question, passages=()):
    return "\n\n".join([f"Passage {n}:\n{text}" for n, text in enumerate(passages, 1)] + [f"Question: {question}"])


def rows(name):
    return [json.loads(line) for line in open(OUT / f"{name}.jsonl", encoding="utf-8")]


def examples(data, pick):
    """Every pair is seen with its passage (half the time next to an unrelated one) and without any passage."""
    texts = {}
    for row in data:
        if row["passage"]:
            texts.setdefault(row["language"], {})[row["topic"]] = row["passage"]
    other = lambda row: pick.choice([text for topic, text in sorted(texts[row["language"]].items()) if topic != row["topic"]])
    for row in data:
        if row["kind"] != "medical":  # few of them, and they carry the safety behaviour
            for _ in range(3):
                yield prompt(row["question"], [other(row)] if row["context"] or pick.random() < 0.5 else []), row["answer"]
            continue
        passages = [row["passage"]] + ([other(row)] if pick.random() < 0.5 else [])
        pick.shuffle(passages)
        yield prompt(row["question"], passages), row["answer"]
        yield prompt(row["question"]), row["answer"]


def train(args):
    pick = random.Random(0)
    torch.manual_seed(0)
    state_file = OUT / "adapter" / "state.pt"
    resume = state_file.exists() and not args.minutes_test
    model, tokenizer = model_and_tokenizer(str(OUT / "adapter") if resume else None, trainable=True)
    data, dropped = [], 0
    for epoch in range(args.epochs):
        part = []
        for user, reply in examples(rows("train"), pick):
            start, end = medical.encode(tokenizer, user, reply)
            if len(start) + len(end) <= MAX_TOKENS:
                part.append((start, end))
            else:
                dropped += 1
        part.sort(key=lambda pair: len(pair[0]) + len(pair[1]))
        batches, batch = [], []
        for pair in part:  # a batch holds a fixed amount of text, so long passages still fit in 4 GB
            if batch and (len(batch) + 1) * (len(pair[0]) + len(pair[1])) > MAX_TOKENS:
                batches.append(batch)
                batch = []
            batch.append(pair)
        batches.append(batch)
        pick.shuffle(batches)
        data += batches
    steps = len(data) // args.accumulate
    weights = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(weights, lr=args.lr, weight_decay=0.01)
    warm = max(1, steps // 20)
    schedule = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda s: min((s + 1) / warm, 0.5 * (1 + math.cos(math.pi * min(1, s / steps)))))
    step = 0
    if resume:
        saved = torch.load(state_file, weights_only=True)
        optimizer.load_state_dict(saved["optimizer"]); schedule.load_state_dict(saved["schedule"]); step = saved["step"]
    print(f"{sum(map(len, data))} examples in {args.epochs} epochs, {dropped} too long, {steps} steps, starting at {step}", flush=True)
    model.train()
    began, total, first = time.time(), 0.0, step

    def save():
        model.save_pretrained(OUT / "adapter")
        torch.save({"optimizer": optimizer.state_dict(), "schedule": schedule.state_dict(), "step": step}, state_file)

    while step < steps:
        for batch in data[step * args.accumulate:(step + 1) * args.accumulate]:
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
        speed = (time.time() - began) / (step - first)
        if step % 10 == 0:
            print(f"step {step}/{steps} loss {total / 10:.3f} | {speed:.1f}s/step, {speed * (steps - step) / 60:.0f} min left | "
                  f"peak {torch.cuda.max_memory_allocated() / 1e9:.2f} GB", flush=True)
            total = 0.0
        if args.minutes_test and time.time() - began > args.minutes_test * 60:
            print(f"trial: {speed:.1f}s/step over {step} steps, {speed * steps / 60:.0f} min in all, "
                  f"peak {torch.cuda.max_memory_allocated() / 1e9:.2f} GB", flush=True)
            return
        if step % 50 == 0:
            save()
    save()
    print("training finished", flush=True)


def overlap(text, reference):
    """Word F1 between an answer and the reference answer."""
    a, b = (Counter(re.findall(r"\w+", value.lower())) for value in (text, reference))
    shared = sum((a & b).values())
    return 0.0 if not shared else 2 * shared / (sum(a.values()) + sum(b.values()))


def right_language(text, language):
    if (len(re.findall(r"[\u0621-\u064a]", text)) > len(text) / 3) != (language == "ar"):
        return False
    words = re.findall(r"\w+", text.lower())
    french, english = (sum(w in group for w in words) for group in (
        {"le", "la", "les", "des", "est", "une", "et", "pour", "vous", "dans", "du"}, {"the", "is", "and", "of", "to", "you", "are", "in", "for", "with"}))
    return language == "ar" or (french > english) == (language == "fr")


@torch.inference_mode()
def write_answers(model, tokenizer, users, batch):
    replies = [""] * len(users)
    order = sorted(range(len(users)), key=lambda i: len(users[i]))
    for at in range(0, len(order), batch):
        chunk = order[at:at + batch]
        inputs = tokenizer.pad({"input_ids": [medical.encode(tokenizer, users[i]) for i in chunk]}, return_tensors="pt").to("cuda")
        out = model.generate(**inputs, max_new_tokens=220, do_sample=False, temperature=None, top_p=None, top_k=None,
                             eos_token_id=tokenizer.convert_tokens_to_ids("<|im_end|>"), pad_token_id=tokenizer.pad_token_id)
        for i, ids in zip(chunk, out[:, inputs["input_ids"].shape[1]:]):
            replies[i] = tokenizer.decode(ids, skip_special_tokens=True).strip()
    return replies


def evaluate(args):
    test = rows("test")[:args.count]
    model, tokenizer = model_and_tokenizer(str(OUT / "adapter"))
    model.eval()
    model.config.use_cache = True
    result, written = {}, [{k: row[k] for k in ("id", "language", "topic", "question", "answer")} for row in test]
    for mode in ("with_passage", "without_passage"):
        users = [prompt(row["question"], [row["passage"]] if mode == "with_passage" else []) for row in test]
        for name in ("base", "fine_tuned"):
            if name == "base":
                with model.disable_adapter():
                    replies = write_answers(model, tokenizer, users, args.batch)
            else:
                replies = write_answers(model, tokenizer, users, args.batch)
            for item, reply in zip(written, replies):
                item[f"{name}_{mode}"] = reply
            count = len(test)
            result[f"{mode}/{name}"] = {
                "questions": count,
                "word_overlap": round(sum(overlap(r, row["answer"]) for r, row in zip(replies, test)) / count, 3),
                "right_language": round(sum(right_language(r, row["language"]) for r, row in zip(replies, test)) / count, 3),
                "average_words": round(sum(len(r.split()) for r in replies) / count, 1),
                "lists_or_markdown": sum(bool(re.search(r"\*\*|^\s*(?:[-*#]|\d+\.)\s", r, re.M)) for r in replies)}
            print(mode, name, result[f"{mode}/{name}"], flush=True)
    (OUT / "evaluation.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (OUT / "evaluation_answers.json").write_text(json.dumps(written, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser("train"); p.set_defaults(run=train)
    p.add_argument("--epochs", type=int, default=3); p.add_argument("--accumulate", type=int, default=4)
    p.add_argument("--lr", type=float, default=2e-4); p.add_argument("--minutes-test", type=float, default=0)
    p = commands.add_parser("eval"); p.set_defaults(run=evaluate)
    p.add_argument("--count", type=int, default=None); p.add_argument("--batch", type=int, default=6)
    p = commands.add_parser("merge"); p.set_defaults(run=merge); p.add_argument("--to", required=True)
    args = parser.parse_args()
    args.run(args)
