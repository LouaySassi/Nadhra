import queue
import unittest
from unittest.mock import Mock, patch

from bar_session import supervise
from core import Router


class BarTest(unittest.TestCase):
    @patch("bar_session.threading.Thread")
    @patch("bar_session.subprocess.Popen")
    def test_feedback(self, spawn, thread):
        from inputs import ms

        events = queue.Queue()
        camera, mic = Mock(), Mock()
        spawn.side_effect = [camera, mic]
        now = ms()
        point = dict(type="gaze", capture_ms=now, x=300, y=300, width=800, height=600, stable=True)
        events.put({"worker": "camera", "process": camera, "data": dict(point, hold=0.5)})
        for data in [
            dict(type="speech_start", start_ms=now),
            dict(type="audio_level", level=0.7),
            dict(type="processing"),
            dict(type="intent", intent="select", text="clique", start_ms=now, end_ms=now),
        ]:
            events.put({"worker": "voice", "process": mic, "data": data})
        events.put({"control": "quit"})
        desktop, emit = Mock(), Mock()
        desktop.size.return_value = (800, 600)
        supervise(Router(desktop, Mock(), Mock()), events, [["head", "--mouth"], ["voice"]], emit)
        desktop.click.assert_called_once()
        emitted = [c.args[0] for c in emit.call_args_list if c.args[0] != "controls"]
        self.assertEqual(emitted, ["hold", "audio_level", "processing", "heard", "ripple"])
        emit.assert_any_call("heard", text="clique")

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
