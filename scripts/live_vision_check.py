"""Live end-to-end check of the photo pipeline with a REAL vision API call.

Usage (from the repo root, with GEMINI_API_KEY or ANTHROPIC_API_KEY in .env):

    python scripts/live_vision_check.py path/to/handwritten_photo.jpg [second_photo.jpg]

It runs: photo -> vision transcription -> (you confirm) -> diagnosis -> first hint,
and prints each stage so you can see exactly what the model returned. Nothing is
mocked. Exit code 0 = the whole pipeline ran; 1 = a stage failed (message printed).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.tutor.session import create_session  # noqa: E402
from app.vision.images import UploadError, prepare_image  # noqa: E402
from app.vision.transcriber import VisionError, VisionNotConfigured, transcribe  # noqa: E402


def main(paths: list[str]) -> int:
    settings = get_settings()
    print(f"provider={settings.provider} model={settings.model}")
    try:
        images = [prepare_image(Path(p).read_bytes(), Path(p).name, settings.max_upload_mb) for p in paths]
        result = transcribe(images, settings)
    except (UploadError, VisionNotConfigured, VisionError) as exc:
        print(f"FAILED: {exc}")
        return 1
    print("\n--- transcription (exactly what the model returned, after validation) ---")
    print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    if not result.question_math or not result.lines:
        print("FAILED: no question or no lines were read")
        return 1
    try:
        answer = input("\nDoes this match the photo exactly (mistakes included)? [y/N] ").strip().lower()
    except EOFError:  # no terminal (CI / piped output): keep going, but never claim confirmation
        answer = ""
        print("(no interactive terminal — fidelity left unconfirmed)")
    print("transcription fidelity:", "CONFIRMED by you" if answer == "y" else "NOT confirmed — note the differences")
    session = create_session(result.question_math, result.task, result.lines, "en", "ai")
    print("\n--- diagnosis ---")
    d = session.diagnosis
    print("final status:", d.final_status, "| first error:",
          (d.first_error.line, d.first_error.type, d.first_error.confidence) if d.first_error else None)
    for turn in session.turns:
        print(f"\nTUTOR [{turn['kind']}]: {turn['text']}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1:]))
