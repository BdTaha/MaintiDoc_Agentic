"""One structured call to the language model: the local one, or Grok if it is enabled."""
from __future__ import annotations

import contextvars
import os
import time

import httpx

from tracing import traceable

XAI_RESPONSES_URL = "https://api.x.ai/v1/responses"
MODEL_TIMEOUT_SECONDS = 45
MODEL_CONTEXT_TOKENS = 8192
MODEL_BATCH_SIZE = 256
# Set during calls: an event that stops the current answer, when the caller corrects the question or hangs up.
STOP = contextvars.ContextVar("stop", default=None)


class Stopped(Exception):
    """The caller no longer wants this answer."""


def chat(client, **request):
    """client.chat, given up as soon as STOP is set, so that the model is free for the next question."""
    stop = STOP.get()
    if stop is None:
        return client.chat(**request)
    if stop.is_set():
        raise Stopped
    words, stream = [], client.chat(stream=True, **request)
    try:
        for part in stream:
            if stop.is_set():
                raise Stopped
            words.append(part.message.content or "")
    finally:
        stream.close()  # closing the connection makes Ollama stop writing
    part.message.content = "".join(words)
    return part


def _client(timeout_seconds=MODEL_TIMEOUT_SECONDS):
    import ollama
    return ollama.Client(host=os.getenv("OLLAMA_HOST", "http://127.0.0.1:11435"),
                         timeout=max(0.1, float(timeout_seconds)))


def model_provider():
    return os.getenv("MAINTIDOC_MODEL_PROVIDER", "ollama").strip().lower()


def model_name():
    if model_provider() == "xai":
        return os.getenv("XAI_MODEL", "").strip() or "grok-4.7"
    return os.getenv("OLLAMA_MODEL", "").strip() or "qwen3.5:4b-q4_K_M"


def _grok_chat(messages, schema, max_output_tokens, timeout_seconds):
    api_key = os.getenv("XAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Configurez XAI_API_KEY dans le fichier .env de MaintiDoc.")

    inputs = []
    for message in messages:
        content = [{"type": "input_text", "text": message["content"]}]
        inputs.append({"role": message["role"], "content": content})

    payload = {
        "model": model_name(), "input": inputs, "store": False,
        "reasoning": {"effort": "low"}, "max_output_tokens": max_output_tokens,
        "text": {"format": {"type": "json_schema", "name": "maintidoc_result", "schema": schema}},
    }
    try:
        response = httpx.post(XAI_RESPONSES_URL, json=payload,
                              headers={"Authorization": f"Bearer {api_key}"},
                              timeout=max(0.1, float(timeout_seconds)))
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(f"L’API Grok a renvoyé HTTP {exc.response.status_code}.") from exc
    except httpx.TransportError as exc:
        if isinstance(exc, httpx.TimeoutException):
            raise
        raise RuntimeError("Connexion à l’API Grok indisponible.") from exc

    try:
        result = response.json()
        if result["status"] != "completed":
            raise RuntimeError("L’API Grok n’a pas terminé la génération.")
        text = "".join(part["text"] for item in result["output"] if item["type"] == "message"
                       for part in item["content"] if part["type"] == "output_text")
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("Réponse inattendue de l’API Grok.") from exc
    if not text.strip():
        raise RuntimeError("L’API Grok n’a renvoyé aucun texte.")
    return text


def _ollama_options():
    # Keep one Ollama runner configuration across warm-up, planning, drafting and verification.
    return {"num_ctx": MODEL_CONTEXT_TOKENS, "num_batch": MODEL_BATCH_SIZE,
            "num_gpu": int(os.getenv("MAINTIDOC_OLLAMA_NUM_GPU", "-1")), "use_mmap": True}


def warm_model(timeout_seconds=120):
    """Load the local model before the timed graph. Returns seconds spent; sends nothing to a cloud API."""
    if model_provider() != "ollama":
        return 0.0
    started = time.monotonic()
    try:
        _client(timeout_seconds).generate(model=model_name(), prompt="", keep_alive="5m",
                                          options=_ollama_options())
    except Exception as exc:
        raise RuntimeError("Le modèle local ne répond pas. Lancez .\\run_ollama.ps1, attendez son "
                           "démarrage, puis réessayez.") from exc
    return time.monotonic() - started


@traceable(name="model", run_type="llm")
def _chat(*, messages, schema, max_output_tokens, timeout_seconds=MODEL_TIMEOUT_SECONDS):
    provider = model_provider()
    if provider not in ("ollama", "xai"):
        raise ValueError("MAINTIDOC_MODEL_PROVIDER doit être ollama ou xai.")
    try:
        if provider == "xai":
            return _grok_chat(messages, schema, max_output_tokens, timeout_seconds)
        result = chat(
            _client(timeout_seconds), model=model_name(), messages=messages, format=schema, think=False,
            keep_alive="5m", options={**_ollama_options(), "temperature": 0,
                                        "num_predict": max_output_tokens},
        )
    except httpx.TimeoutException as exc:
        label = "Grok" if provider == "xai" else "Ollama"
        raise TimeoutError(
            f"{label} n'a pas terminé la requête dans le délai de {timeout_seconds:.1f} secondes. "
            "Aucune réponse non vérifiée n'est publiée."
        ) from exc
    if result.done_reason == "length":
        raise ValueError("Ollama a atteint la limite de sortie; aucune réponse incomplète n'est publiée.")
    return result.message.content


def complete_sentences(text):
    """The schema caps the length, which can cut the last sentence. Keep only finished ones."""
    text = text.strip()
    end = max(text.rfind(mark) for mark in ".?!…؟")
    return text if end == len(text) - 1 or end < 0 else text[:end + 1]
