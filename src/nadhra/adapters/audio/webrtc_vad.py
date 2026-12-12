import os
from collections import deque

import numpy as np
import webrtcvad
from scipy.signal import butter, sosfilt


def rms(data):
    return float(np.sqrt(np.mean(np.frombuffer(data, dtype=np.int16).astype(float) ** 2)))


class CleanAudio:
    """Continuous 80 Hz high-pass followed by gentle near-floor attenuation."""

    def __init__(self):
        self.sos = butter(2, 80, btype="highpass", fs=16000, output="sos")
        self.state = np.zeros((len(self.sos), 2))
        self.floor = 0
        self.gain = 1.0
        self.enabled = os.getenv("NADHRA_AUDIO_FILTER", "1") != "0"

    def __call__(self, data):
        if not self.enabled:
            return bytes(data)
        samples, self.state = sosfilt(self.sos, np.frombuffer(data, dtype=np.int16), zi=self.state)
        if self.floor:
            ratio = np.sqrt(np.mean(samples * samples)) / max(1, self.floor)
            target = float(np.interp(ratio, [1.0, 2.5], [0.72, 1.0]))
            end = self.gain + (target - self.gain) * (0.95 if target > self.gain else 0.25)
            samples *= np.linspace(self.gain, end, len(samples))
            self.gain = end
        return np.clip(np.rint(samples), -32768, 32767).astype(np.int16).tobytes()


def calibrate(mic):
    vad = webrtcvad.Vad(2)
    clean = CleanAudio()
    floor = np.median([rms(clean(mic.read(480)[0])) for _ in range(34)])
    clean.floor = floor
    threshold = max(25, floor * 1.7)
    # A quiet first second can badly underestimate the room during a command.
    # Compare against recent speech as well. A percentile ignores brief peaks.
    recent = deque(maxlen=80)  # 2.4 seconds of 30 ms frames

    def analyze(data):
        block = clean(data)
        power = rms(block)
        recent.append(power)
        reference = sorted(recent)[int(.90 * (len(recent) - 1))] if len(recent) >= 10 else 0
        active = vad.is_speech(block, 16000) and power >= max(threshold, .13 * reference)
        level = min(1.0, float(np.log1p(max(0, power - floor) / 80) / 4))
        return block, active, level

    return int(floor), analyze
