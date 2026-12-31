"""Compute the BGE-M3 vectors of all passages on the graphics card (training environment, Ollama model unloaded).

Optional: `health.py index` reuses data/health/vectors.npz and computes only what is missing.
"""
import json
from pathlib import Path

import numpy as np
import torch
from huggingface_hub import snapshot_download
from transformers import AutoModel, AutoTokenizer

DATA = Path(__file__).resolve().parents[1] / "data" / "health"
rows = sorted((json.loads(line) for line in open(DATA / "passages.jsonl", encoding="utf-8")), key=lambda row: len(row["text"]))
path = snapshot_download("BAAI/bge-m3", local_files_only=True, ignore_patterns=["onnx/*", "openvino/*", "imgs/*", "*.h5", "*.msgpack"])
tokenizer = AutoTokenizer.from_pretrained(path)
model = AutoModel.from_pretrained(path, dtype=torch.float16).cuda().eval()
vectors = []
with torch.inference_mode():
    for at in range(0, len(rows), 16):
        texts = [f"{row['title']} - {row['section']}\n{row['text']}" for row in rows[at:at + 16]]
        inputs = tokenizer(texts, padding=True, truncation=True, max_length=512, return_tensors="pt").to("cuda")
        vectors.append(torch.nn.functional.normalize(model(**inputs).last_hidden_state[:, 0].float(), dim=-1).cpu().numpy())
np.savez(DATA / "vectors.npz", ids=[row["id"] for row in rows], vectors=np.concatenate(vectors))
print("vectors", len(rows))
