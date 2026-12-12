import numpy as np
import webrtcvad


def rms(data):
    return float(np.sqrt(np.mean(np.frombuffer(data, dtype=np.int16).astype(float) ** 2)))


def calibrate(mic):
    vad = webrtcvad.Vad(2)
    floor = np.median([rms(mic.read(480)[0]) for _ in range(34)])
    threshold = max(25, floor * 1.7)
    return int(floor), lambda block: vad.is_speech(block, 16000) and rms(block) >= threshold
