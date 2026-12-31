"""Download the pinned local speech models (recognition and voice) used by calls."""
from __future__ import annotations

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
from speech import (PIPER_FILES, PIPER_REPO, PIPER_REVISION, SUPERTONIC_FILES, SUPERTONIC_REPO, SUPERTONIC_REVISION, WHISPER_REPO,
                    WHISPER_REVISION)


def main():
    from huggingface_hub import hf_hub_download, snapshot_download
    print(f"Checking {WHISPER_REPO}…", flush=True)
    print("Cached", snapshot_download(WHISPER_REPO, revision=WHISPER_REVISION), flush=True)
    for name in PIPER_FILES:
        print("Cached", hf_hub_download(PIPER_REPO, name, revision=PIPER_REVISION), flush=True)
    print("Cached", snapshot_download(SUPERTONIC_REPO, revision=SUPERTONIC_REVISION, allow_patterns=SUPERTONIC_FILES), flush=True)


if __name__ == "__main__":
    main()
