"""Local stdio MCP server for read-only knowledge: the health pages of our own dataset. It holds no personal data.

Built on the low-level Server of the official MCP SDK: we describe each tool ourselves and answer the two MCP
requests, "which tools do you have?" (tools/list) and "run this one" (tools/call).
"""
from __future__ import annotations

import asyncio
from pathlib import Path

from dotenv import load_dotenv
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
import mcp.types as types
import numpy as np

import health
from storage import VectorStore

load_dotenv(Path(__file__).resolve().parent / ".env", encoding="utf-8-sig")
server = Server("maintidoc-knowledge")
store = VectorStore()
LANGUAGE = {"type": "string", "description": "fr, en or ar"}
READ_ONLY = types.ToolAnnotations(readOnlyHint=True)

# What an agent sees. The SDK checks the arguments against inputSchema before our code runs.
TOOLS = [
    types.Tool(
        name="list_health_topics",
        description="List the health topics of the dataset in one language (fr, en or ar), with the address and date of each page.",
        inputSchema={"type": "object", "properties": {"language": LANGUAGE}, "required": ["language"]},
        annotations=READ_ONLY),
    types.Tool(
        name="search_health_pages",
        description="Find the three passages that best match a question, by meaning (its BGE-M3 vector) and by words.",
        inputSchema={"type": "object", "required": ["language", "question", "embedding"], "properties": {
            "language": LANGUAGE,
            "question": {"type": "string", "description": "1 to 1000 characters"},
            "embedding": {"type": "array", "items": {"type": "number"}, "description": "The question's 1024 BGE-M3 values"}}},
        annotations=READ_ONLY),
]


def list_health_topics(language):
    with store.connection() as conn:
        rows = conn.execute("""SELECT topic, title, url, updated, count(*) AS passages FROM health_passages
            WHERE language=%s GROUP BY topic, title, url, updated ORDER BY topic""", (language,)).fetchall()
    return {"topics": rows}


def search_health_pages(language, question, embedding):
    if language not in ("fr", "en", "ar") or not question.strip() or len(question) > 1000 or len(embedding) != 1024:
        raise ValueError("Expected fr, en or ar, a question of 1-1000 characters and its 1024 values.")
    return {"passages": health.search(store, language, question, np.asarray(embedding, dtype="float32"))}


ACTIONS = {"list_health_topics": list_health_topics, "search_health_pages": search_health_pages}


@server.list_tools()
async def list_tools():
    return TOOLS


@server.call_tool()
async def call_tool(name, arguments):
    """The SDK sends the returned dictionary as JSON, and turns an exception into an MCP error."""
    if name not in ACTIONS:
        raise ValueError(f"Unknown tool: {name}")
    return ACTIONS[name](**arguments)


async def main():
    async with stdio_server() as (reading, writing):
        await server.run(reading, writing, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
