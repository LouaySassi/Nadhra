import json

from nadhra.config.settings import ROOT


def speech_model():
    import vosk

    vosk.SetLogLevel(-1)
    mdl = next((ROOT / "models").rglob("final.mdl"), None)
    if mdl is None:
        raise FileNotFoundError("Missing Tunisian model. Finish setup.cmd first.")
    path = mdl.parent.parent if mdl.parent.name == "am" else mdl.parent
    return vosk.Model(str(path))


class Local:
    def __init__(self, model):
        from vosk import KaldiRecognizer

        self.rec = KaldiRecognizer(model, 16000)

    def feed(self, pcm):
        self.rec.AcceptWaveform(pcm)

    def finish(self):
        return json.loads(self.rec.FinalResult())["text"]
