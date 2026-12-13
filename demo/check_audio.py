"""Replay a fixed clip with quieter trailing speech. No mic, network or actions."""
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nadhra.adapters.audio.webrtc_vad import calibrate
from nadhra.voice.segmentation import Segment


class Replay:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def read(self, n):
        chunk = self.data[self.pos:self.pos + 2*n]
        self.pos += len(chunk)
        return chunk, False


def endpoint(samples, ratio):
    tail = (np.tile(samples, 5) * ratio).astype(np.int16)
    mic = Replay(bytes(960*36) + samples.tobytes() + tail.tobytes())
    _, detect = calibrate(mic)
    segment = Segment()
    while mic.pos + 960 <= len(mic.data):
        block, active, _ = detect(mic.read(480)[0])
        now = mic.pos // 32
        if segment.start is None and segment.begin(block, active, now) is None:
            continue
        state = segment.state(now, active)
        if state != "listening":
            return state, now - (36*30 + 3000)
    return "no endpoint", None


if __name__ == "__main__":
    with wave.open(str(ROOT / "models/sample.wav")) as audio:
        assert audio.getparams()[:3] == (1, 2, 16000)
        samples = np.frombuffer(audio.readframes(48000), np.int16)
    for gain in (0, .025, .05, .1):
        print(f"Trailing amplitude {gain:.1%}:", *endpoint(samples, gain), "ms after clip")
