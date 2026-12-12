"""Compatibility launcher for Core and run.cmd."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from nadhra.adapters.speech.vosk import speech_model
from nadhra.adapters.transport.jsonl import JsonLines
from nadhra.application.lifecycle import ms
from nadhra.bootstrap import main
from nadhra.config.settings import ROOT, read_key
from nadhra.voice.normalization import normalize

__all__ = ["ROOT", "JsonLines", "main", "ms", "normalize", "read_key", "speech_model"]

if __name__ == "__main__":
    main()
