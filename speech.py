"""Local speech for calls in French, English and Arabic: Whisper recognition, and Piper or Supertonic voices with lip-sync cues."""
from __future__ import annotations

import functools
import io
import os
import re
import wave

import numpy as np

WHISPER_REPO = "Systran/faster-whisper-small"
WHISPER_REVISION = "536b0662742c02347bc0e980a01041f333bce120"
PIPER_REPO = "rhasspy/piper-voices"
PIPER_REVISION = "97f2183611472245675bc257b5849a85ad0e853e"
# Female voices, both CC-BY 4.0: SIWIS (French), Hi-Fi TTS "Cori" (English).
PIPER_VOICES = {"fr": "fr/fr_FR/siwis/medium/fr_FR-siwis-medium.onnx",
                "en": "en/en_GB/cori/medium/en_GB-cori-medium.onnx"}
PIPER_FILES = tuple(name for voice in PIPER_VOICES.values() for name in (voice, voice + ".json"))
# Piper has no female Arabic voice. Supertonic 3 has five (F1 to F5), under the OpenRAIL licence.
SUPERTONIC_REPO = "Supertone/supertonic-3"
SUPERTONIC_REVISION = "3cadd1ee6394adea1bd021217a0e650ede09a323"
SUPERTONIC_FILES = ["onnx/*", "voice_styles/F*.json", "config.json", "LICENSE"]
ARABIC_VOICES = ("F1", "F2", "F3", "F4", "F5")
LANGUAGES = ("fr", "en", "ar")

INPUT_RATE = 16_000
MAX_UTTERANCE_SECONDS = 30
CUE_SECONDS = 0.04
MIN_WINDOW = 1500
# Bias recognition towards health questions.
VOCABULARY = {
    "fr": ("Question de santé posée à MaintiDoc. Diabète, asthme, paludisme, hypertension, AVC, dépression, VIH, "
           "tuberculose, cholestérol, vaccin, antibiotiques, symptômes et traitement."),
    "en": ("Health question for MaintiDoc. Diabetes, asthma, malaria, high blood pressure, stroke, depression, HIV, "
           "tuberculosis, cholesterol, vaccine, antibiotics, symptoms and treatment."),
    "ar": "سؤال صحي إلى MaintiDoc. السكري والربو والملاريا وارتفاع ضغط الدم والسكتة الدماغية والاكتئاب واللقاح والمضادات الحيوية والأعراض والعلاج.",
}
_NUMBERS = {"fr": "zéro un deux trois quatre cinq six sept huit neuf".split(),
            "en": "zero one two three four five six seven eight nine".split(),
            "ar": "صفر واحد اثنان ثلاثة أربعة خمسة ستة سبعة ثمانية تسعة".split()}
_LETTERS = {"fr": {"H": "ache", "W": "double vé", "Y": "i grec"}, "en": {},
            "ar": dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                "إيه بي سي دي إي إف جي إتش آي جيه كيه إل إم إن أو بي كيو آر إس تي يو في دبليو إكس واي زد".split()))}
_ARABIC_TERMS = {"MaintiDoc": "مينتي دوك"}


@functools.lru_cache(maxsize=1)
def load_recognizer():
    from faster_whisper import WhisperModel
    from huggingface_hub import snapshot_download
    try:
        path = snapshot_download(WHISPER_REPO, revision=WHISPER_REVISION, local_files_only=True)
    except Exception as exc:
        raise RuntimeError("Modèle vocal absent. Lancez scripts/setup_speech.py.") from exc
    # The 4 GB GPU is reserved for the answer model.
    return WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=6)


@functools.lru_cache(maxsize=2)
def load_piper(language="fr"):
    from huggingface_hub import hf_hub_download
    from piper_tts import PiperVoice
    voice = PIPER_VOICES[language]
    try:
        model, config = (hf_hub_download(PIPER_REPO, name, revision=PIPER_REVISION,
                                         local_files_only=True) for name in (voice, voice + ".json"))
    except Exception as exc:
        raise RuntimeError(f"Voix absente ({language}). Lancez scripts/setup_speech.py.") from exc
    return PiperVoice.load(model, config_path=config)


@functools.lru_cache(maxsize=1)
def load_arabic():
    """(engine, voice). Speech recognition understood F3 best; MAINTIDOC_ARABIC_VOICE chooses another."""
    from huggingface_hub import snapshot_download
    from supertonic import TTS
    try:
        path = snapshot_download(SUPERTONIC_REPO, revision=SUPERTONIC_REVISION, allow_patterns=SUPERTONIC_FILES, local_files_only=True)
    except Exception as exc:
        raise RuntimeError("Voix absente (ar). Lancez scripts/setup_speech.py.") from exc
    engine = TTS(model_dir=path, auto_download=False, intra_op_num_threads=6)
    name = os.getenv("MAINTIDOC_ARABIC_VOICE", "").strip().upper()
    return engine, engine.get_voice_style(name if name in ARABIC_VOICES else "F3")


def decode_audio(data: bytes) -> bytes:
    """Any compressed voice message (Telegram sends OGG/Opus) as the mono 16 kHz PCM16 `transcribe` expects."""
    from faster_whisper.audio import decode_audio as decode
    samples = decode(io.BytesIO(data), sampling_rate=INPUT_RATE)
    return (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()


def encode_voice(wav: bytes) -> bytes:
    """OGG/Opus, the only format that chat apps show as a voice message."""
    import av
    output = io.BytesIO()
    with av.open(io.BytesIO(wav)) as source, av.open(output, "w", format="ogg") as target:
        stream = target.add_stream("libopus", rate=48_000, layout="mono")
        stream.bit_rate = 32_000
        resampler = av.AudioResampler(format="s16", layout="mono", rate=48_000, frame_size=960)
        for frame in [*source.decode(audio=0), None]:
            for part in resampler.resample(frame):
                target.mux(stream.encode(part))
        target.mux(stream.encode(None))
    return output.getvalue()


def normalize(text):
    """Restore the assistant's name, which speech recognition spells in many ways."""
    return re.sub(r"\bm(?:ain|in|en)t[iy][\s-]?do(?:c|ck|que)s?\b", "MaintiDoc", text, flags=re.I)


def _decode(model, features, language):
    """Decode one already encoded utterance in one language. Returns (text, average log-probability)."""
    from faster_whisper.tokenizer import Tokenizer
    tokenizer = Tokenizer(model.hf_tokenizer, True, task="transcribe", language=language)
    prompt = model.get_prompt(tokenizer, tokenizer.encode(" " + VOCABULARY[language]), without_timestamps=True)
    result = model.model.generate(features, [prompt], beam_size=3, max_length=len(prompt) + 160,
                                  return_scores=True, return_no_speech_prob=True)[0]
    # Whisper can invent text on noise.
    if result.no_speech_prob > 0.6 or result.scores[0] < -1.0:
        return "", -9.0
    return tokenizer.decode(result.sequences_ids[0]).strip(), result.scores[0]


def _mismatched(text, language):
    """Words of one language transcribed as another: "Can you tell me..." as French, or Latin words in Arabic."""
    if language == "ar":
        return not re.search(r"[\u0621-\u064a]", text) or len(re.findall(r"\b[a-z]{3,}\b", text)) >= 2
    from languages import detect
    return detect(text, language) != language


def choose_language(probabilities, decode, current=None):
    """Pick (text, language). `decode` returns (text, score) and is called as little as possible.

    An accent easily fools language detection, so the language already in use is favoured and close
    calls are settled by which transcription the recognizer itself finds most plausible.
    """
    weights = {name: probabilities.get(name, 0.0) * (4 if name == current else 1) + 1e-6 for name in LANGUAGES}
    total = sum(weights.values())
    ranked = sorted(weights, key=weights.get, reverse=True)
    text, score = decode(ranked[0])
    if weights[ranked[0]] / total >= 0.9 and text and not _mismatched(text, ranked[0]):
        return text, ranked[0]
    options = [(ranked[0], text, score)] + [(name, *decode(name)) for name in ranked[1:]]

    def merit(option):
        name, words, value = option
        return value + 0.12 * float(np.log(weights[name] / total)) - (2 if _mismatched(words, name) else 0) - (0 if words else 5)
    name, text, _ = max(options, key=merit)
    return text, name


def transcribe(pcm16: bytes, language=None, current=None) -> tuple[str, str]:
    """Return (text, language) for one mono 16 kHz PCM16 utterance. Text is empty for non-speech.

    `language` fixes the language. Otherwise choose between French, English and Arabic, favouring
    `current`. Moroccan Darija is recognized as Arabic, with much lower accuracy.
    """
    from faster_whisper.audio import pad_or_trim
    from faster_whisper.vad import get_speech_timestamps
    if len(pcm16) % 2:
        raise ValueError("Audio PCM16 invalide.")
    audio = np.frombuffer(pcm16, dtype="<i2").astype(np.float32) / 32768.0
    if len(audio) > INPUT_RATE * MAX_UTTERANCE_SECONDS:
        raise ValueError("Phrase trop longue.")
    if len(audio) < INPUT_RATE * 0.25 or not get_speech_timestamps(audio):
        return "", language or current or "fr"
    model = load_recognizer()
    # One encoder pass (the slow part) serves detection and every decoding attempt.
    window = min(3000, max(MIN_WINDOW, int(len(audio) / 160) + 150))  # 10 ms frames: skip most of the silent padding
    features = model.encode(pad_or_trim(model.feature_extractor(audio), window))
    decode = functools.partial(_decode, model, features)
    if language:
        text = decode(language)[0]
    else:
        ranking = model.model.detect_language(features)[0]
        text, language = choose_language({name[2:-2]: score for name, score in ranking}, decode, current)
    return normalize(text), language


def _speak_code(match, language):
    words = []
    for char in match.group(0):
        if char.isdigit():
            words.append(_NUMBERS[language][int(char)])
        elif char.isalpha():
            words.append(_LETTERS[language].get(char, char))
    return " ".join(words)


def spoken_text(text, language="fr"):
    """Make identifiers pronounceable without changing the published written answer."""
    speak = lambda match: _speak_code(match, language)
    if language == "ar":
        for term, sound in _ARABIC_TERMS.items():
            text = re.sub(rf"(?<![A-Za-z]){term}(?![A-Za-z])", sound, text)
        text = re.sub(r"[A-Z]+(?:-?[A-Z0-9]+)*", speak, text)
        text = text.replace("/", " أو ")
    else:
        text = text.replace("/", " or " if language == "en" else " ou ")
    return re.sub(r"\s+", " ", text.replace("_", " ")).strip()


def _cues(samples, rate):
    """Mouth opening (0-1) every 40 ms, plus a roundness hint from the spectral balance."""
    step = int(rate * CUE_SECONDS)
    cues = []
    for start in range(0, len(samples), step):
        frame = samples[start:start + step]
        level = float(np.sqrt(np.mean(frame ** 2)))
        crossings = float(np.mean(np.abs(np.diff(np.signbit(frame).astype(np.int8))))) if len(frame) > 1 else 0.0
        cues.append((level, crossings))
    peak = max((level for level, _ in cues), default=0.0) or 1.0
    # Few zero crossings: rounded vowels (o, ou). Many: s, ch, with a nearly closed wide mouth.
    return [[round(min(1.0, (level / peak) ** 0.7 * (0.35 if zc > 0.3 else 1.0)), 2),
             round(max(0.0, 1.0 - zc / 0.12), 2)] for level, zc in cues]


def _with_pauses(parts, rate):
    pause = np.zeros(int(rate * 0.18), dtype=np.float32)
    return np.concatenate([piece for part in parts for piece in (np.asarray(part, dtype=np.float32).ravel(), pause)])


def speak_arabic(text):
    """(samples, rate). The engine refuses a whole text for one unknown character, so those are left out."""
    engine, voice = load_arabic()
    for character in engine.model.text_processor.validate_text(text)[1]:
        text = text.replace(character, " ")
    if not re.search(r"\w", text):
        raise ValueError("Aucun texte à prononcer.")
    return _with_pauses([engine.synthesize(text, voice_style=voice, lang="ar")[0]], engine.sample_rate), engine.sample_rate


def speak_piper(text, language):
    chunks = list(load_piper(language).synthesize(text))
    if not chunks:
        raise ValueError("Aucun texte à prononcer.")
    return _with_pauses([chunk.audio_float_array for chunk in chunks], chunks[0].sample_rate), chunks[0].sample_rate


def synthesize(text, language="fr"):
    """Return (wav bytes, lip-sync cues, duration in seconds) for a short text."""
    text = spoken_text(text, language)
    samples, rate = speak_arabic(text) if language == "ar" else speak_piper(text, language)
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return output.getvalue(), _cues(samples, rate), len(samples) / rate
