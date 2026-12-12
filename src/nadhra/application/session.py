"""Supervise the optional voice process while the camera owns the main thread."""

import json
import subprocess
import sys
from contextlib import closing
from queue import Empty, Full, Queue
from threading import Thread

from nadhra.config.settings import ROOT

from .lifecycle import ms


class Demo:
    def __init__(self, tier=None):
        self.tier = tier
        self.events = Queue(maxsize=32)
        self.label = "Starting microphone"
        self.speaking = False
        self.failed = False
        self.process = None

    def __enter__(self):
        args = [sys.executable, "-X", "utf8", "-u", str(ROOT / "inputs.py"), "voice"]
        if self.tier:
            args.extend(["--tapra", self.tier])
        try:
            self.process = subprocess.Popen(
                args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, encoding="utf-8"
            )
        except OSError as exc:
            print(f"Voice unavailable: {exc}", file=sys.stderr)
            self.failed = True
            return self
        self.reader = Thread(target=self._read, daemon=True)
        self.reader.start()
        return self

    def _read(self):
        try:
            for line in self.process.stdout:
                self.events.put_nowait(json.loads(line))
        except (Full, ValueError, OSError):
            if self.process.poll() is None:
                self.process.terminate()
        finally:
            self.failed = True

    def __exit__(self, *exc):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
            self.process.wait()
            self.reader.join()
            self.process.stdout.close()

    def poll(self, emit):
        while True:
            try:
                event = self.events.get_nowait()
            except Empty:
                break
            kind = event.pop("type")
            if kind in ("audio_level", "processing"):
                continue
            event.pop("v")
            age = ms() - event.pop("t_ms")
            if self.failed or age > 500:
                kind, event = "reset", {"source": "voice"}
            self.speaking = kind == "speech_start"
            self.label = {
                "ready": "Ready",
                "speech_start": "Listening - mouth click locked",
                "intent": str(event.get("intent", "")).upper(),
                "reject": "Unrecognized",
                "reset": "Reset",
            }.get(kind, kind)
            emit(kind, **event)
        if self.failed and self.label != "Offline - head only":
            self.speaking = False
            self.label = "Offline - head only"
            emit("reset", source="voice")

    def combine(self, frames, emit):
        with closing(frames):
            for frame in frames:
                self.poll(emit)
                yield frame

    def with_status(self, preview):
        self.preview = preview
        return self

    def show(self, *args):
        engine = f"Tapra {self.tier}" if self.tier else "Local Vosk"
        return self.preview.show(
            *args, status=f"Nadhra   |   {engine}   |   {self.label}   |   Esc to exit"
        )

    def close(self):
        self.preview.close()
