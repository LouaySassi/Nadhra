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
            ["ready", "speech_start", "audio_level", "audio_level", "processing", "reset"],
        )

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
