import io
import json
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from nadhra.adapters.transport.jsonl import JsonLines
from nadhra.application.vision_pipeline import run
from nadhra.application.voice_pipeline import listen
from nadhra.bootstrap import voice
from nadhra.config.settings import read_key, tapra_key
from nadhra.domain.types import Frame
from nadhra.vision.gestures import Hold


class Workers(unittest.TestCase):
    def test_key_precedence(self):
        with (
            patch.object(Path, "is_file", return_value=True),
            patch.object(
                Path, "read_text", return_value="TAPRA_API_KEY=fixture\nGEMINI_API_KEY=other"
            ),
            patch.dict(os.environ, TAPRA_API_KEY="", GEMINI_API_KEY=""),
        ):
            root = Path("fixture")
            self.assertEqual(tapra_key(root), "fixture")
            self.assertEqual(read_key("GEMINI_API_KEY", root), "other")
            os.environ["TAPRA_API_KEY"] = "override"
            self.assertEqual(tapra_key(root), "override")

    def test_tracking(self):
        out = io.StringIO()
        frames = (
            Frame(t * 50, (0.5, 0.5) if t < 17 else None, 0.5 if t >= 6 else 0) for t in range(18)
        )
        run(frames, Hold(), (801, 601), True, True, JsonLines(out, lambda: 900))
        events = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertTrue(all(e["v"] == 1 for e in events))
        self.assertEqual([e["x"] for e in events if e["type"] == "gesture"], [400])
        self.assertIsNone(events[-2]["x"])
        self.assertFalse(events[-2]["stable"])
        self.assertEqual(events[-1]["type"], "reset")

    def test_mouth_open_at_start_requires_close_before_click(self):
        events = []
        frames = (Frame(t * 40, (.5, .5), 0 if 16 <= t < 23 else .7) for t in range(40))
        run(frames, Hold(), (1920, 1200), True, True,
            lambda kind, **data: events.append((kind, data)))
        clicks = [data["capture_ms"] for kind, data in events if kind == "gesture"]
        self.assertEqual(clicks, [32 * 40])
        rings = [data["capture_ms"] for kind, data in events if kind == "gaze" and data["hold"]]
        self.assertEqual(rings[0], 23 * 40)

    def test_stale(self):
        mic = Mock(read_available=0)
        mic.read.side_effect = [(b"x", False)] * 3 + [(b"", False)]
        emit = Mock()
        clock = iter([30, 60, 90, 690, 2500])
        with self.assertRaises(StopIteration):
            listen(
                mic,
                lambda m: (1, lambda b: (b, bool(b), 0.0)),
                Mock(),
                Mock,
                True,
                lambda: next(clock),
                emit,
            )
        self.assertEqual(
            [c.args[0] for c in emit.call_args_list],
            ["ready", "audio_level", "speech_start", "audio_level", "audio_level", "processing", "reset"],
        )

    def test_muted_input_warns_once_and_recovers_without_restarting(self):
        mic = Mock(read_available=0)
        quiet = b"\x01\x00\xff\xff" * 240
        sound = b"\x10" + bytes(959)
        mic.read.side_effect = [(quiet, False)] * 55 + [(sound, False)] * 4
        emit, factory = Mock(), Mock()
        clock = iter(range(0, 2000, 30))
        with self.assertRaises(StopIteration):
            listen(mic, lambda m: (0, lambda b: (b, False, 0)), Mock(), factory,
                   True, lambda: next(clock), emit)
        signals = [c.kwargs["available"] for c in emit.call_args_list if c.args[0]=="mic_signal"]
        self.assertEqual(signals, [False, True])
        factory.assert_not_called()

    @patch("nadhra.adapters.speech.tapra.requests.post")
    @patch("nadhra.adapters.audio.webrtc_vad.webrtcvad.Vad")
    def test_flash_finishes_over_quieter_background_speech(self, vad, post):
        import numpy as np
        from core import Router
        from nadhra.adapters.audio.webrtc_vad import calibrate
        from nadhra.adapters.speech.tapra import Hosted

        # VAD keeps hearing another speaker after the user stops.
        vad.return_value.is_speech.return_value = True
        post.return_value.json.return_value = {"text": "اهبط"}
        tone = np.sin(2 * np.pi * 440 * np.arange(480) / 16000)
        def frame(amplitude):
            return ((amplitude * tone).astype(np.int16).tobytes(), False)

        mic = Mock(read_available=0)
        mic.read.side_effect = [frame(0)] * 34 + [frame(4000)] * 24 + [frame(200)] * 30
        clock = iter(range(0, 3000, 30))
        now = lambda: next(clock)
        desktop = Mock()
        router = Router(desktop, Mock(), Mock(), now, "manual")
        events = []
        def emit(kind, **data):
            if kind != "audio_level":
                events.append(kind)
            router.handle(dict(type=kind, **data))

        with self.assertRaises(StopIteration):
            listen(mic, calibrate, Mock(), lambda: Hosted("fixture", "flash"), True, now, emit)
        self.assertEqual(events, ["ready", "speech_start", "processing", "intent"])
        post.assert_called_once()
        self.assertEqual(post.call_args.kwargs["data"]["model"], "tapra-scribe-flash-v1")
        desktop.press.assert_called_once_with("Page_Down")

    def test_idle_meter_does_not_send_audio(self):
        mic = Mock(read_available=0)
        mic.read.side_effect = [(b"x", False)] * 4
        emit, factory = Mock(), Mock()
        clock = iter([0, 30, 60, 120])
        with self.assertRaises(StopIteration):
            listen(mic, lambda m: (1, lambda b: (b, False, .35)), Mock(), factory,
                   True, lambda: next(clock), emit)
        factory.assert_not_called()
        self.assertEqual([c.args[0] for c in emit.call_args_list], ["ready", "audio_level", "audio_level"])
        emit.assert_called_with("audio_level", level=.35)

    def test_text(self):
        mic = Mock(read_available=0)
        mic.read.side_effect = [(b"x", False)] * 3 + [(b"", False)]
        emit = Mock()
        decoder = Mock(return_value=Mock(finish=lambda: "ouvre mon cours"))
        clock = iter([30, 60, 90, 690, 800])
        with self.assertRaises(StopIteration):
            listen(
                mic,
                lambda m: (1, lambda b: (b, bool(b), 0.0)),
                Mock(),
                decoder,
                False,
                lambda: next(clock),
                emit,
            )
        self.assertEqual(emit.call_args.args[0], "reject")
        self.assertEqual(emit.call_args.kwargs["text"], "ouvre mon cours")

    @patch("nadhra.bootstrap.tapra_key", return_value="fixture")
    @patch("nadhra.adapters.speech.tapra.tapra", return_value="pause")
    @patch("nadhra.adapters.speech.vosk.speech_model")
    @patch("nadhra.adapters.audio.microphone.microphone")
    @patch("nadhra.application.voice_pipeline.listen")
    def test_providers(self, listen, mic, model, api, key):
        voice(None, None, False, Mock())
        key.assert_not_called()
        model.assert_called_once()
        self.assertFalse(listen.call_args.args[4])
        voice(None, "flash", False, Mock())
        model.assert_called_once()
        decoder = listen.call_args.args[3]()
        decoder.feed(b"pcm")
        self.assertEqual(decoder.finish(), "pause")
        api.assert_called_once_with(b"pcm", "fixture", tier="flash")
