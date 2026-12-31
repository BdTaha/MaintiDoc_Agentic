"""Place a real call to a running run_calls.ps1: speak generated questions and time the replies.

  python scripts/check_call.py "Quels sont les signes du diabète ?"
"""
from __future__ import annotations

import asyncio
import io
import json
import os
from pathlib import Path
import sys
import time
import wave

import numpy as np
import websockets

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import languages
import speech

PORT = os.getenv("MAINTIDOC_CALL_PORT", "8504")


def spoken(question):
    """Synthetic caller voice as 16 kHz PCM16. A real voice and microphone can behave differently."""
    with wave.open(io.BytesIO(speech.synthesize(question, languages.detect(question))[0])) as wav:
        rate, samples = wav.getframerate(), np.frombuffer(wav.readframes(wav.getnframes()), "<i2")
    times = np.arange(0, len(samples) / rate, 1 / speech.INPUT_RATE)
    return np.interp(times, np.arange(len(samples)) / rate, samples).astype("<i2").tobytes()


async def main(questions):
    async with websockets.connect(f"ws://127.0.0.1:{PORT}/ws", origin=f"http://127.0.0.1:{PORT}", max_size=None) as socket:
        async def turn(started):
            while True:
                event = json.loads(await asyncio.wait_for(socket.recv(), 120))
                at = round(time.monotonic() - started, 1)
                if event["type"] in ("heard", "answer", "error", "unavailable"):
                    pages = sorted({s["url"] for c in event.get("claims", []) for s in c["sources"]})
                    print(f"{at:5.1f}s {event['type']:6} {event.get('status', '')} {event['text']} {pages or ''}", flush=True)
                elif event["type"] == "audio":
                    print(f"{at:5.1f}s voice  {event['duration']:.1f}s, {len(event['cues'])} lip-sync cues", flush=True)
                if event.get("value") == "listening" or event["type"] == "unavailable":
                    return
        await turn(time.monotonic())
        for question in questions:
            print(f"--- spoken: {question}")
            pcm = spoken(question)
            started = time.monotonic()
            await socket.send(pcm)
            await turn(started)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main(sys.argv[1:] or ["Quels sont les signes du diabète ?"]))
