import unittest
from unittest.mock import patch

from nadhra.adapters.speech.tapra import tapra
from nadhra.vision.gestures import Hold
from nadhra.voice.intent_matcher import match


class Tests(unittest.TestCase):
    def test_reach(self):
        from nadhra.vision.head_tracking import axis

        self.assertEqual(axis(0, 1), 0.5)
        self.assertEqual(axis(1 / 3, 1), 1)
        self.assertAlmostEqual(axis(-1 / 3, 1), 0)
        self.assertGreater(axis(0.2, 1.2), axis(0.2, 1))

    @patch("nadhra.adapters.speech.tapra.requests.post")
    def test_sample_timeout(self, post):
        post.return_value.json.return_value = {"text": "ok"}
        tapra(bytes(16000), "dummy", read_timeout=20)
        self.assertEqual(post.call_args.kwargs["timeout"], (2, 20))

    def test_hold(self):
        h = Hold()
        self.assertEqual(
            [
                h.update(t, j, True, (10, 20))
                for t, j in [(0, 0), (50, 0.6), (500, 0.6), (610, 0.6), (1300, 0.6)]
            ],
            [False, False, True, False, False],
        )

    def test_move(self):
        h = Hold()
        h.update(0, 0, True, (10, 20))
        h.update(30, 0.6, True, (10, 20))
        self.assertFalse(h.update(650, 0.6, True, (150, 20)))

    def test_jaw_shift(self):
        h = Hold()
        h.update(0, 0, True, (10, 20))
        h.update(30, 0.21, False, (30, 20))
        h.update(90, 0.32, False, (65, 20))
        self.assertTrue(h.update(450, 0.26, False, (72, 20)))
        self.assertEqual(h.anchor, (10, 20))
        self.assertFalse(h.update(510, 0.4, True, (72, 20)))
        h.update(600, 0.1, True, (72, 20))
        self.assertIsNone(h.anchor)

    def test_jaw_tilt_keeps_pre_open_target_through_brief_instability(self):
        h = Hold()
        h.update(0, .05, True, (960, 600))
        h.update(33, .17, False, (965, 685))
        h.update(66, .35, False, (968, 733))
        self.assertEqual(h.start, 66)
        self.assertFalse(h.update(395, .50, True, (970, 770)))
        self.assertTrue(h.update(430, .50, True, (970, 770)))
        self.assertEqual(h.anchor, (960, 600))
        self.assertFalse(h.update(810, .50, True, (970, 770)))

    def test_old_target_and_large_tilt_cannot_click(self):
        for delay, shift in [(200, 15), (33, 250)]:
            h = Hold()
            h.update(0, .05, True, (960, 600))
            h.update(delay, .40, False, (960, 600 + shift))
            self.assertFalse(h.update(delay + 400, .50, True, (960, 600 + shift)))
            self.assertIsNone(h.anchor)

    @patch("nadhra.adapters.speech.tapra.requests.post")
    def test_error(self, post):
        post.return_value.ok = False
        post.return_value.status_code = 400
        post.return_value.json.return_value = {"error": {"message": "bad audio secret"}}
        with self.assertRaisesRegex(ValueError, "400.*bad audio") as exc:
            tapra(bytes(16000), "secret")
        self.assertNotIn("secret", str(exc.exception))

    @patch("nadhra.adapters.speech.tapra.requests.post")
    def test_cloud(self, post):
        post.return_value.json.return_value = {"text": "إهبط."}
        self.assertEqual(match(tapra(bytes(16000), "dummy")), "down")
        self.assertEqual(post.call_args.kwargs["files"]["file"][1][:4], b"RIFF")
        self.assertEqual(post.call_args.args[0], "https://api.tapra.tn/v1/audio/transcriptions")
        self.assertEqual(post.call_args.kwargs["data"]["model"], "tapra-scribe-flash-v1")
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer dummy")
        tapra(bytes(16000), "dummy", tier="scribe")
        self.assertEqual(post.call_args.kwargs["data"]["model"], "tapra-scribe-v1")
        self.assertIsNone(match("لا توقف"))
