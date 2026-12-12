import io
import wave

import requests


def tapra(pcm, key, read_timeout=3, *, tier="flash"):
    model = {"flash": "tapra-scribe-flash-v1", "scribe": "tapra-scribe-v1"}[tier]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        out.writeframes(pcm)
    response = requests.post(
        "https://api.tapra.tn/v1/audio/transcriptions",
        headers={"Authorization": "Bearer " + key},
        data={"model": model},
        files={"file": ("command.wav", buf.getvalue(), "audio/wav")},
        timeout=(2, read_timeout),
        allow_redirects=False,
    )
    if not response.ok:
        try:
            body = response.json()
            detail = body.get("error", body.get("detail", body.get("message", "No details")))
            if isinstance(detail, dict):
                detail = f"{detail.get('code', '')} {detail.get('message', '')}"
        except (ValueError, AttributeError):
            detail = response.text
        detail = " ".join(str(detail).replace(key, "[redacted]").split())[:250]
        raise ValueError(
            f"Tapra HTTP {response.status_code}, {len(pcm) / 32000:.2f}s audio: {detail}"
        )
    text = response.json()["text"]
    if not isinstance(text, str):
        raise TypeError("bad transcript")
    return text


class Hosted:
    def __init__(self, key, tier):
        self.key = key
        self.tier = tier
        self.pcm = bytearray()

    def feed(self, pcm):
        self.pcm.extend(pcm)

    def finish(self):
        return tapra(bytes(self.pcm), self.key, tier=self.tier)
