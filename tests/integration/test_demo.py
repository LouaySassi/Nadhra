import sys
import unittest
from unittest.mock import Mock, patch

from nadhra.application.lifecycle import ms
from nadhra.application.session import Demo
from nadhra.application.vision_pipeline import run
from nadhra.domain.types import Frame
from nadhra.interfaces.cli import parse
from nadhra.vision.gestures import Hold


class DemoTests(unittest.TestCase):
    @patch.object(sys, "argv", ["inputs.py"])
    def test_default_local(self):
        args = parse()
        self.assertEqual(args.mode, "demo")
        self.assertIsNone(args.tapra)

    def test_speech_blocks_selection(self):
        session = Demo()
        emit = Mock()

        def frames():
            for n in range(20):
                if n == 6:
                    session.events.put(
                        {"type": "speech_start", "v": 1, "t_ms": ms(), "start_ms": ms()}
                    )
                yield Frame(n * 50, (0.5, 0.5), 0.6 if n >= 6 else 0)

        run(
            session.combine(frames(), emit),
            Hold(),
            (800, 600),
            True,
            True,
            emit,
            blocked=lambda: session.speaking,
        )
        kinds = [c.args[0] for c in emit.call_args_list]
        self.assertIn("speech_start", kinds)
        self.assertNotIn("gesture", kinds)
        session.failed = True
        session.poll(emit)
        self.assertFalse(session.speaking)
        emit.assert_called_with("reset", source="voice")

    @patch("nadhra.application.session.subprocess.Popen")
    def test_close(self, spawn):
        proc = spawn.return_value
        proc.stdout = Mock()
        proc.stdout.__iter__ = Mock(return_value=iter([]))
        proc.poll.return_value = None
        with Demo("flash"):
            pass
        self.assertEqual(spawn.call_args.args[0][-2:], ["--tapra", "flash"])
        proc.terminate.assert_called_once()
        proc.wait.assert_called_once()
