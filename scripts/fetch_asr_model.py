"""Download the local Whisper model once, on purpose.

The application never downloads model weights by itself. Run this script when you want
local speech-to-text:

    .venv/Scripts/python.exe scripts/fetch_asr_model.py
    .venv/Scripts/python.exe scripts/fetch_asr_model.py --size base.en

The files land in models/whisper/<size>. Set DYNAMISM_ASR_MODEL_DIR to use another
directory. Licensing: OpenAI Whisper weights are MIT; faster-whisper and CTranslate2 are
MIT. Nothing is sent back to a vendor after download.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download a local Whisper model")
    parser.add_argument("--size", default="tiny.en", help="Whisper model size, for example tiny.en or base.en")
    parser.add_argument("--output", default=None, help="Target directory (default: models/whisper/<size>)")
    args = parser.parse_args(argv)

    try:
        from faster_whisper.utils import download_model
    except ImportError:
        print("faster-whisper is not installed. Install the media requirements first:", file=sys.stderr)
        print("  .venv/Scripts/python.exe -m pip install -r apps/api/requirements-media.txt", file=sys.stderr)
        return 1

    target = Path(args.output) if args.output else REPO_ROOT / "models" / "whisper" / args.size
    target.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {args.size} into {target} ...")
    download_model(args.size, output_dir=str(target))
    print("Done. The understanding engine will report speech as available on the next probe.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
