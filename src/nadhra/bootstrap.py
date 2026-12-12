import contextlib
import json
import sys
import time

from .adapters.transport.jsonl import JsonLines
from .application.lifecycle import ms, worker
from .config.settings import ROOT, Settings, tapra_key
from .interfaces.cli import parse


def vision(settings, head, emit, session=None, controlled=False):
    from .adapters.camera.eyetrax import eye_frames
    from .adapters.camera.mediapipe_face import track
    from .adapters.camera.opencv_camera import get_screen_size
    from .application.vision_pipeline import run
    from .vision.gestures import Hold

    preview = None
    if settings.preview:
        from .interfaces import preview
    gesture = Hold()
    options = (settings.sensitivity, settings.mouth)
    if controlled:
        import threading

        def watch():
            nonlocal options
            for line in sys.stdin:
                data = json.loads(line)
                options = (data["speed"], data["mouth"])

        threading.Thread(target=watch, daemon=True).start()
    device = settings.device or 0
    frames = (
        track(device, ms, gesture, lambda: options[0], lambda active: emit("centering", active=active) if controlled else None)
        if head
        else eye_frames(device, ms, settings.saved)
    )
    if session:
        frames = session.combine(frames, emit)
        preview = session.with_status(preview)
    run(
        frames,
        gesture,
        get_screen_size(),
        head,
        (settings.mouth or controlled) and head,
        emit,
        preview,
        blocked=lambda: bool(session and session.speaking) or (controlled and not options[1]),
    )


def voice(device, tier, sample, emit):
    from functools import partial

    import requests

    from .adapters.speech.tapra import Hosted, tapra
    from .adapters.speech.vosk import Local, speech_model
    from .application.voice_pipeline import listen

    online = tier is not None
    key = tapra_key() if online else None
    if online and not key:
        if not sys.stdin.isatty():
            raise SystemExit("Set TAPRA_API_KEY or run from a terminal")
        from getpass import getpass

        key = getpass("Tapra API key (hidden): ").strip()
        if not key:
            raise SystemExit("Key required")
    if sample:
        import wave

        with wave.open(str(ROOT / "models/sample.wav")) as audio:
            pcm = audio.readframes(80000)
        print("Sending 5 seconds of sample.wav to Tapra (metered)", file=sys.stderr)
        start = ms()
        try:
            print(tapra(pcm, key, read_timeout=20, tier=tier), ms() - start, "ms", file=sys.stderr)
        except (requests.RequestException, KeyError, TypeError, ValueError) as error:
            raise SystemExit(str(error))
        return
    if online:
        print("Sending detected speech to Tapra. Ctrl+C stops.", file=sys.stderr)

    from .adapters.audio.microphone import drain, microphone
    from .adapters.audio.webrtc_vad import calibrate

    factory = partial(Hosted, key, tier) if online else partial(Local, speech_model())
    with worker(emit, "voice"), microphone(device) as mic:
        try:
            listen(mic, calibrate, drain, factory, online, ms, emit)
        except (requests.RequestException, KeyError, TypeError, ValueError) as error:
            raise SystemExit(f"Transcription failed: {error}")


def dispatch(args, emit):
    if args.mode == "demo":
        from .application.session import Demo

        with Demo(args.tapra) as session:
            vision(Settings(args.device, args.sensitivity, True, True), True, emit, session)
    elif args.mode == "voice":
        voice(args.device, args.tapra, args.sample, emit)
    elif args.mode in ("gaze", "head"):
        vision(
            Settings(args.device, args.sensitivity, args.mouth, args.preview, args.saved),
            args.mode == "head",
            emit,
            controlled=args.controlled,
        )
    elif args.mode == "devices":
        import sounddevice

        print(sounddevice.query_devices())
    elif args.mode == "mock":
        start = ms()
        emit("gaze", capture_ms=start, x=400, y=300, width=1280, height=720, stable=True)
        emit("speech_start", start_ms=start)
        time.sleep(0.5)
        emit("intent", intent="select", start_ms=start, end_ms=start + 100, delay_ms=400)
        emit("reset", source="gaze")
    else:
        import numpy as np
        import sounddevice
        import vosk
        import webrtcvad

        webrtcvad.Vad(2)
        assert callable(sounddevice.RawInputStream)

        from .adapters.camera.eyetrax import estimator
        from .adapters.speech.vosk import speech_model
        from .voice.intent_matcher import match

        assert match("وقّف") == "pause" and match("لا توقف") is None
        estimator().extract_features(np.zeros((480, 640, 3), np.uint8))
        emit("check", source="gaze")
        rec = vosk.KaldiRecognizer(speech_model(), 16000)
        rec.AcceptWaveform(bytes(32000))
        assert not json.loads(rec.FinalResult())["text"]
        emit("check", source="voice")


def main():
    args = parse()
    emit = JsonLines(sys.stdout, ms)
    with contextlib.redirect_stdout(sys.stderr):
        try:
            dispatch(args, emit)
        except KeyboardInterrupt:
            pass
