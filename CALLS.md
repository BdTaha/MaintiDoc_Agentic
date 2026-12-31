# Avatar calls

`calls.py` serves a local call page on `http://127.0.0.1:8504`. Health answers come from our WHO pages and are checked before they are spoken (see [README.md](README.md)).

## Start

```powershell
docker compose up -d --wait
```

Leave this one running in its own window:

```powershell
.\run_ollama.ps1
```

Then, in another window:

```powershell
.\run_calls.ps1
```

Open `http://127.0.0.1:8504` in Chrome or Edge and allow the microphone. The call starts by itself; if the browser refuses sound without a touch, tap the screen once. The red button hangs up (in Telegram, it also closes the page), then turns green to call again. The microphone button mutes you: nothing is captured until you press it again. The pencil, or a tap on the words it understood, corrects your last question: the current answer stops, and the corrected question replaces the wrong one in the conversation. While the models load, the page says so; `GET /health` reports `loading`, `ready` or `error`.

First-time setup of the speech models (about 900 MB, already done on the original machine):

```powershell
.\.venv\Scripts\python.exe scripts\setup_speech.py
```

## What happens during a call

1. The page detects the end of a sentence and sends that audio only. Speaking over the assistant interrupts it.
2. Whisper `small` detects French, English or Arabic and transcribes it locally on the CPU.
3. The agents search, write and check the answer, then Piper (Supertonic in Arabic) speaks it. If this takes more than four seconds, the assistant says that it is checking.
4. The sentence being spoken appears under the avatar, with the WHO page used. Click it to open the page.
5. Follow-up questions work: the last five exchanges are remembered. Say "recommencer" to start over.

There is no caller camera. To type instead of speaking, use the Telegram chat or Streamlit.

## Limits

- One caller at a time. A second caller gets a busy message. Idle calls end after ten minutes.
- Answers take about 7 to 27 seconds; emergencies about 2.
- Medical words can be misheard. The screen shows what was understood.
- Run only one of Streamlit, Telegram and calls at a time on a 16 GB machine, and close games or 3D editors.
- `run_calls.ps1` listens on localhost only and has no login: do not expose it. To call from a phone, use the Telegram bot, which checks who is calling ([MESSAGING.md](MESSAGING.md#avatar-calls-inside-telegram)).
- Audio stays in memory for the call and is not saved.

## Structure

| File | Role |
|---|---|
| `calls.py` | WebSocket protocol, one-call limit, conversation memory |
| `speech.py` | Whisper recognition, Piper voice, lip-sync cues |
| `web/avatar.js` | 2D character and its animation. Artwork: "ToonHead" by Johan Melin, CC BY 4.0, modified; keep the credit on the call page. Replace it by keeping `setMode(mode)`, `setMouth(opening, roundness)` and `setMood(mood)`. The first character is in `avatar-choices/previous-avatar.js` |
| `web/call.js` | Microphone, end-of-speech detection, playback |

The WebSocket accepts mono 16 kHz PCM16 audio (one utterance) or JSON `{"type":"text"|"language"|"edit"|"resume"}`.

## Languages

French, English and standard Arabic. In automatic mode, the language already in use is favoured, and doubtful cases are settled by comparing transcriptions. The page remembers the last language. The few words on screen follow the language of the call.

Service errors and Streamlit stay in French. Moroccan Darija is not supported: it is recognized as Arabic, with much lower accuracy. Nothing is translated: each language has its own WHO pages.

To record a call as a video: `python scripts/record_call.py demo/appel.mp4 "question 1" "question 2"`.

English voice: "Cori" from Hi-Fi TTS (<https://www.openslr.org/109/>), CC-BY 4.0.

Arabic voice: female voice F3 of [Supertonic 3](https://huggingface.co/Supertone/supertonic-3), under the OpenRAIL licence, which forbids some uses. Set `MAINTIDOC_ARABIC_VOICE` to F1, F2, F4 or F5 in `.env` to change it.

Voice: SIWIS French corpus, CC-BY 4.0 (<https://datashare.is.ed.ac.uk/handle/10283/2353>), through [Piper voices](https://huggingface.co/rhasspy/piper-voices). Piper itself is GPL-licensed: check this before distributing a closed-source product.
