import sounddevice as sd


def microphone(device):
    return sd.RawInputStream(
        device=device, samplerate=16000, channels=1, dtype="int16", blocksize=480
    )


def drain(mic):
    count = mic.read_available
    if count:
        mic.read(count)
