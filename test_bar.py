import queue
import unittest
from unittest.mock import Mock, patch

from bar_session import supervise
from core import Router


class BarTest(unittest.TestCase):
    @patch("bar_session.threading.Thread")
    @patch("bar_session.subprocess.Popen")
    def test_scribe_default_and_local_override(self, spawn, thread):
        for commands, expected in [
            (["voice"], ["voice", "--tapra", "scribe"]),
            (["local", "voice"], ["voice"]),
        ]:
            events, emit = queue.Queue(), Mock()
            for command in [*commands, "quit"]:
                events.put({"control": command})
            supervise(Router(Mock(), Mock(), Mock()), events, [["head"]], emit)
            self.assertEqual(emit.call_args_list[0].kwargs["tier"], "scribe")
            args = spawn.call_args.args[0]
            self.assertEqual(args[args.index("voice"):], expected)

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


    @patch("bar_session.threading.Thread")
    @patch("bar_session.subprocess.Popen")
    def test_repeat_pause_and_late_transcript(self, spawn, thread):
        events = queue.Queue()
        camera, mic = Mock(), Mock()
        spawn.side_effect = [camera, mic]
        for cmd in ("pause", "pause"):
            events.put({"control": cmd})
        for data in [dict(type="speech_start", start_ms=1),
                     dict(type="reset", source="voice", text="bonjour", reason="Recognition too slow")]:
            events.put({"worker": "voice", "process": mic, "data": data})
        events.put({"control": "quit"})
        messages = []
        router = Router(Mock(), Mock(), lambda text, mood: messages.append(text))
        supervise(router, events, [["head"], ["voice"]],
                  lambda kind, **data: messages.append(data["text"]) if kind == "heard" else None)
        self.assertEqual(router.mode, "paused")
        self.assertIn(["bonjour", "Recognition too slow · Try again"],
                      [messages[i:i+2] for i in range(len(messages))])

    @patch("bar_session.threading.Thread")
    @patch("bar_session.subprocess.Popen")
    def test_mute_and_recovery_keep_manual_control(self, spawn, thread):
        events = queue.Queue()
        camera, mic = Mock(), Mock()
        spawn.side_effect = [camera, mic]
        for data in [dict(type="ready"), dict(type="mic_signal", available=False),
                     dict(type="mic_signal", available=True)]:
            events.put({"worker": "voice", "process": mic, "data": data})
        events.put({"control": "quit"})
        emit = Mock()
        router = Router(Mock(), Mock(), Mock())
        supervise(router, events, [["head"], ["voice"]], emit)
        states = [c.kwargs["voice"] for c in emit.call_args_list if c.args[0]=="controls"]
        self.assertEqual(states, ["starting", "live", "silent", "live"])
        self.assertEqual(router.mode, "manual")

    def test_center_requires_a_steady_window(self):
        from nadhra.vision.calibration import Neutral
        neutral = Neutral()
        for i in range(25):
            neutral.observe((0.3 + i * .006, .45))
        self.assertIsNone(neutral.origin)
        for i in range(16):
            neutral.observe((.55 + .001 * (i % 2), .48))
        self.assertAlmostEqual(neutral.origin[0], .5505)
        self.assertAlmostEqual(neutral.origin[1], .48)
