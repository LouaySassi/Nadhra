import queue
import unittest
from unittest.mock import Mock, patch

from bar_session import supervise
from core import Router


class BarTest(unittest.TestCase):
    @patch("bar_session.threading.Thread")
    @patch("bar_session.subprocess.Popen")
    def test_controls(self, spawn, thread):
        events = queue.Queue()
        for cmd in ("faster", "mouth", "pause", "flash", "voice", "voice", "camera", "quit"):
            events.put({"control": cmd})
        router = Router(Mock(), Mock(), Mock())
        emit = Mock()
        camera, mic = Mock(), Mock()
        spawn.side_effect = [camera, mic]
        supervise(router, events, [["head", "--mouth"]], emit)
        states = [c.kwargs for c in emit.call_args_list]
        self.assertEqual(states[0]["mode"], "manual")
        self.assertEqual(states[1]["speed"], 1.1)
        self.assertFalse(states[2]["mouth"])
        self.assertEqual(states[3]["mode"], "paused")
        self.assertEqual(states[-1]["camera"], "off")
        self.assertEqual(states[-1]["voice"], "off")
        self.assertEqual(spawn.call_args.args[0][-2:], ["--tapra", "flash"])
        self.assertEqual(camera.stdin.write.call_count, 2)
        camera.wait.assert_called_once()
        mic.wait.assert_called_once()
