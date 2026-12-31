"""A temporary public HTTPS address for one local port, through Cloudflare's free cloudflared program."""
from __future__ import annotations

import asyncio
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading

import httpx


def cloudflared():
    usual = Path(os.getenv("ProgramFiles(x86)", "")) / "cloudflared" / "cloudflared.exe"
    return shutil.which("cloudflared") or (str(usual) if usual.is_file() else None)


def open_tunnel(program, port):
    """Returns (process, address). The address changes at every start and dies with the process."""
    process = subprocess.Popen([program, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    for line in process.stderr:
        if found := re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line):
            # Keep reading, or the program would block on a full pipe.
            threading.Thread(target=lambda: [None for _ in process.stderr], daemon=True).start()
            return process, found.group()
    raise RuntimeError("cloudflared did not give a public address. Check the internet connection and try again.")


async def reachable(client, public, tries=20):
    """A new address needs a few seconds to exist everywhere. Asking too early makes some networks, such as phone
    hotspots, remember for minutes that it does not exist."""
    await asyncio.sleep(6)
    for _ in range(tries):
        try:
            if (await client.get(public.rstrip("/") + "/health")).status_code == 200:
                return True
        except httpx.HTTPError:
            pass
        await asyncio.sleep(2)
    return False
