"""Record a real call from the call page to an MP4, with both voices. Needs run_calls.ps1, Chrome and ffmpeg.

  python scripts/record_call.py demo/appel.mp4 "Quels sont les signes du diabète ?" "What is asthma?"

The caller is a generated voice fed to the page as its microphone. Waiting times are not cut.
"""
from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request

import websockets

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_call import spoken

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 9333
INJECT = """
const Native = window.AudioContext;
window.AudioContext = class extends Native { constructor(...a) { super(...a); window.__ctx = this;
  window.__rec = this.createMediaStreamDestination(); window.__mic = this.createMediaStreamDestination(); } };
const connect = AudioNode.prototype.connect;
AudioNode.prototype.connect = function (to, ...rest) {
  if (window.__ctx && to === __ctx.destination) connect.call(this, __rec);
  return connect.call(this, to, ...rest); };
navigator.mediaDevices.getUserMedia = async () => {
  window.__chunks = []; window.__recorder = new MediaRecorder(__rec.stream, { mimeType: 'audio/webm;codecs=opus' });
  __recorder.ondataavailable = e => __chunks.push(e.data);
  __recorder.onstart = () => { window.__began = Date.now() / 1000; };
  __recorder.start(1000); return __mic.stream; };
window.__speak = data => { const raw = Uint8Array.from(atob(data), c => c.charCodeAt(0)), pcm = new Int16Array(raw.buffer);
  const buffer = __ctx.createBuffer(1, pcm.length, 16000); buffer.getChannelData(0).set(Array.from(pcm, v => v / 32768));
  const node = new AudioBufferSourceNode(__ctx, { buffer }); connect.call(node, __mic); connect.call(node, __rec); node.start(); };
window.__finish = () => new Promise(done => { __recorder.onstop = () => { const r = new FileReader();
  r.onload = () => done(r.result.split(',')[1]); r.readAsDataURL(new Blob(__chunks)); }; __recorder.stop(); });
"""


class Page:
    def __init__(self, socket, folder):
        self.socket, self.folder, self.waiting, self.frames, self.last = socket, folder, {}, [], 0

    async def pump(self):
        async for raw in self.socket:
            message = json.loads(raw)
            if message.get("id") in self.waiting:
                self.waiting.pop(message["id"]).set_result(message)
            elif message.get("method") == "Page.screencastFrame":
                data = message["params"]
                name = f"{len(self.frames):05}.jpg"
                (self.folder / name).write_bytes(base64.b64decode(data["data"]))
                self.frames.append((data["metadata"]["timestamp"], name))
                asyncio.create_task(self.call("Page.screencastFrameAck", sessionId=data["sessionId"]))

    async def call(self, method, **params):
        self.last += 1
        future = self.waiting[self.last] = asyncio.get_running_loop().create_future()
        await self.socket.send(json.dumps({"id": self.last, "method": method, "params": params}))
        return (await asyncio.wait_for(future, 30)).get("result", {})

    async def js(self, code):
        result = await self.call("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"])
        return result["result"].get("value")

    async def quiet(self, limit):
        """Wait until the assistant has been listening, silently, for one second."""
        calm, end = 0, time.monotonic() + limit
        while calm < 5:
            if time.monotonic() > end:
                raise TimeoutError("The assistant did not finish its turn")
            calm = calm + 1 if await self.js("document.body.dataset.state") == "listening" else 0
            await asyncio.sleep(0.2)


async def record(output, questions, folder):
    voices = [base64.b64encode(spoken(question)).decode() for question in questions]
    for _ in range(50):
        try:
            tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=2))
            break
        except OSError:
            await asyncio.sleep(0.2)
    url = next(tab["webSocketDebuggerUrl"] for tab in tabs if tab["type"] == "page")
    async with websockets.connect(url, max_size=None) as socket:
        page = Page(socket, folder)
        pump = asyncio.create_task(page.pump())
        await page.call("Page.enable")
        await page.call("Page.addScriptToEvaluateOnNewDocument", source=INJECT)
        await page.call("Page.startScreencast", format="jpeg", quality=80, maxWidth=1280, maxHeight=720, everyNthFrame=3)
        await page.call("Page.navigate", url="http://127.0.0.1:8504/")  # the call starts by itself
        await asyncio.sleep(3)
        await page.quiet(30)
        for question, voice in zip(questions, voices):
            begun = time.monotonic()
            await page.js(f"__speak('{voice}')")
            await asyncio.sleep(len(voice) * 0.75 / 32000 + 1.5)
            await page.quiet(110)
            print(f"{time.monotonic() - begun:.0f}s turn: {question}", flush=True)
            print("  last words:", await page.js("document.getElementById('caption').innerText"), flush=True)
        await asyncio.sleep(2)
        began = await page.js("__began")
        (folder / "voice.webm").write_bytes(base64.b64decode(await page.js("__finish()")))
        await page.call("Page.stopScreencast")
        pump.cancel()
    frames = page.frames
    ends = [stamp for stamp, _ in frames[1:]] + [frames[-1][0] + 0.1]
    (folder / "frames.txt").write_text("".join(
        f"file '{name}'\nduration {max(end - stamp, 0.001):.4f}\n" for (stamp, name), end in zip(frames, ends)))
    output.parent.mkdir(parents=True, exist_ok=True)
    delay = max(0, round((began - frames[0][0]) * 1000))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", "frames.txt", "-i", "voice.webm",
                    "-af", f"adelay={delay}:all=1", "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,"
                    "pad=1280:720:-1:-1,fps=25,format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
                    "-c:a", "aac", "-movflags", "+faststart", str(output.resolve())], cwd=folder, check=True)
    print(f"{len(frames)} frames -> {output}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        browser = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={temp}\\profile",
                                    "--window-size=1280,720", "--mute-audio", "--no-first-run", "--disable-extensions",
                                    "--autoplay-policy=no-user-gesture-required", "about:blank"])
        try:
            asyncio.run(record(Path(sys.argv[1]), sys.argv[2:], Path(temp)))
        finally:
            browser.terminate()
            browser.wait(10)
