import time
import wave
import vosk
from inputs import ROOT, speech_model

model = speech_model()
with wave.open(str(ROOT/"models/sample.wav")) as audio:
    assert audio.getnchannels()==1 and audio.getsampwidth()==2
    decoder = vosk.KaldiRecognizer(model,audio.getframerate())
    seconds = audio.getnframes()/audio.getframerate()
    start = time.perf_counter()
    while chunk := audio.readframes(1600):
        if decoder.AcceptWaveform(chunk):
            print(decoder.Result())
    print(decoder.FinalResult())
    elapsed = time.perf_counter()-start
    print(f"{seconds:.2f}s audio, {elapsed:.2f}s decode, RTF {elapsed/seconds:.3f}")
