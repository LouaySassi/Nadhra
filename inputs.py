"""Compatibility launcher for Core and run.cmd."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from nadhra.adapters.speech.vosk import speech_model
from nadhra.bootstrap import main
from nadhra.config.settings import ROOT

__all__ = ["ROOT", "main", "speech_model"]

if __name__ == "__main__":
    main()
