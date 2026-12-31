"""LangSmith tracing for agents, tools and model calls.

Off unless MAINTIDOC_LANGSMITH_TRACING=true and a key is present. MAINTIDOC_LANGSMITH_CONTENT=full
sends questions, manual excerpts and answers; any other value sends only names, order and timings.
Credentials, approval tokens and pictures are removed in both modes.
"""
from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache, wraps
import os
import re

from langsmith import Client, traceable as _traceable, tracing_context

MAX_TEXT = 4000
_SECRET_KEY = re.compile(r"credential|token(?!s)|password|secret|api_?key|authorization|idempotency", re.I)
_SECRET_NAME = re.compile(r"TOKEN|PASSWORD|SECRET|API_KEY")


def full_content():
    return os.getenv("MAINTIDOC_LANGSMITH_CONTENT", "").strip().lower() == "full"


def scrub(value):
    """Copy a value without secrets, binary data or very long text."""
    if isinstance(value, dict):
        return {str(key): "[removed]" if _SECRET_KEY.search(str(key)) else scrub(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [scrub(item) for item in value]
    if isinstance(value, (bytes, bytearray, memoryview)):
        return f"[{len(value)} bytes removed]"
    if hasattr(value, "model_dump"):
        return scrub(value.model_dump())
    if value is None or isinstance(value, (bool, int, float)):
        return value
    text = str(value)
    for name, secret in os.environ.items():
        if _SECRET_NAME.search(name) and len(secret) >= 8:
            text = text.replace(secret, "[removed]")
    return text if len(text) <= MAX_TEXT else f"{text[:MAX_TEXT // 2]}\n[… {len(text) - MAX_TEXT} characters …]\n{text[-MAX_TEXT // 2:]}"


@lru_cache(maxsize=2)
def client(api_key, full):
    if full:
        return Client(api_key=api_key, hide_inputs=scrub, hide_outputs=scrub, omit_traced_runtime_info=True)
    return Client(api_key=api_key, hide_inputs=True, hide_outputs=True, hide_metadata=True,
                  omit_traced_runtime_info=True)


def enabled():
    return (os.getenv("MAINTIDOC_LANGSMITH_TRACING", "").strip().lower() == "true"
            and bool(os.getenv("LANGSMITH_API_KEY", "").strip()))


@contextmanager
def session(**metadata):
    """Trace everything inside when enabled. Never relies on the global LANGSMITH_TRACING switch."""
    active = enabled()
    project = os.getenv("LANGSMITH_PROJECT", "").strip() or "MaintiDoc-Agentic"
    chosen = client(os.environ["LANGSMITH_API_KEY"].strip(), full_content()) if active else None
    with tracing_context(enabled=active, client=chosen, project_name=project,
                         metadata=metadata if full_content() else None):
        yield


def traceable(function=None, **options):
    """Record a run in full mode only: LangSmith cannot mask the text of an error raised inside a run."""
    if function is None:
        return lambda f: traceable(f, **options)
    recorded = _traceable(**options)(function) if options else _traceable(function)

    @wraps(function)
    def call(*args, **kwargs):
        return (recorded if full_content() else function)(*args, **kwargs)
    return call
