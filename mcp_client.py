"""Bounded MCP 1.30.0 stdio client for the local knowledge server."""
from __future__ import annotations

import asyncio
import concurrent.futures
import json
import os
import sys
import threading
from datetime import timedelta
from pathlib import Path

from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from tracing import traceable

ROOT = Path(__file__).resolve().parent
KNOWLEDGE_TOOLS = {"list_health_topics", "search_health_pages"}
CLIENT_TIMEOUT_SECONDS = 15


def _shown(inputs):
    """A question vector is 1,024 numbers that nobody can read in a trace."""
    return {key: f"[{len(value)} numbers]" if key == "embedding" else value for key, value in inputs.items()}


def _decode_result(result):
    if result.isError:
        message = " ".join(getattr(item, "text", "") for item in result.content).strip()
        raise RuntimeError(message or "The MCP server rejected the request.")
    structured = getattr(result, "structuredContent", None)
    if structured is not None:
        return structured
    for item in result.content:
        text = getattr(item, "text", "")
        if text:
            return json.loads(text)
    raise RuntimeError("The MCP server returned no structured result.")


class _Server:
    """One knowledge server that stays open: starting it for each question would add about three seconds.

    It lives in its own thread. After any transport problem it is closed, and the next question starts a new one."""

    def __init__(self):
        self.broken = False
        self.ready = concurrent.futures.Future()
        threading.Thread(target=lambda: asyncio.run(self._serve()), daemon=True).start()
        self.ready.result(timeout=2 * CLIENT_TIMEOUT_SECONDS)

    async def _serve(self):
        self.loop, self.calls = asyncio.get_running_loop(), asyncio.Queue()
        names = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "MAINTIDOC_DB_HOST", "MAINTIDOC_DB_PORT", "MAINTIDOC_DB_NAME",
                 "MAINTIDOC_DB_USER", "MAINTIDOC_DB_PASSWORD")
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "mcp_knowledge.py")], cwd=str(ROOT),
                                       env={key: os.environ[key] for key in names if key in os.environ})
        answer = None
        try:
            async with stdio_client(params) as streams, ClientSession(*streams) as session:
                await asyncio.wait_for(session.initialize(), timeout=CLIENT_TIMEOUT_SECONDS)
                listed = {item.name for item in (await asyncio.wait_for(session.list_tools(), timeout=CLIENT_TIMEOUT_SECONDS)).tools}
                if listed != KNOWLEDGE_TOOLS:
                    raise RuntimeError(f"Unexpected MCP tool set: {sorted(listed)}")
                self.ready.set_result(True)
                while True:
                    name, arguments, answer = await self.calls.get()
                    result = await asyncio.wait_for(session.call_tool(name, arguments, read_timeout_seconds=timedelta(
                        seconds=CLIENT_TIMEOUT_SECONDS)), timeout=CLIENT_TIMEOUT_SECONDS)
                    answer.set_result(result)
        except BaseException as exc:
            self.broken = True
            while isinstance(exc, BaseExceptionGroup) and exc.exceptions:  # the SDK wraps the original error
                exc = exc.exceptions[0]
            for future in (self.ready, answer):
                if future is not None and not future.done():
                    future.set_exception(exc if isinstance(exc, Exception) else RuntimeError("The MCP server stopped."))

    def call(self, name, arguments):
        answer = concurrent.futures.Future()
        self.loop.call_soon_threadsafe(self.calls.put_nowait, (name, arguments, answer))
        return answer.result(timeout=CLIENT_TIMEOUT_SECONDS + 5)


_server, _lock = None, threading.Lock()


def call_knowledge(calls: list[tuple[str, dict]]):
    """Run read-only knowledge tools, one after the other."""
    global _server
    output = []
    with _lock:
        for name, arguments in calls:
            if name not in KNOWLEDGE_TOOLS:
                raise ValueError("This client only permits the registered tools of that server.")
            if _server is None or _server.broken:
                _server = _Server()

            def request(**arguments):
                return _decode_result(_server.call(name, arguments))
            output.append(traceable(request, run_type="tool", name=f"MCP {name}", process_inputs=_shown)(**arguments))
    return output
