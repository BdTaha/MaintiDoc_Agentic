"""Download the search model (BGE-M3, about 2.3 GB) into the user's Hugging Face cache."""
from __future__ import annotations

import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
from health import IGNORED_FILES, TEXT_MODEL


def main():
    from huggingface_hub import snapshot_download
    try:
        path = snapshot_download(TEXT_MODEL, ignore_patterns=IGNORED_FILES)
    except Exception as exc:
        print(f"Hub check failed ({type(exc).__name__}); trying the local cache.", flush=True)
        path = snapshot_download(TEXT_MODEL, local_files_only=True, ignore_patterns=IGNORED_FILES)
    print(f"Cached {TEXT_MODEL}: {path}", flush=True)


if __name__ == "__main__":
    main()
