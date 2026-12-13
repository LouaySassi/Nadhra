import os
import unittest
from unittest.mock import patch

import numpy as np

from nadhra.adapters.audio.webrtc_vad import CleanAudio, rms
from nadhra.voice.intent_matcher import match, request


class FeedbackTests(unittest.TestCase):
    def test_allowed(self):
        for phrase in (
            "Please scroll down!",
            "بالله، إهبط شوية",
            "descends un peu s’il vous plaît",
        ):
            self.assertEqual(match(phrase), "down")
        self.assertEqual(match("اعمل كليك"), "select")

    def test_close_tab(self):
        for text in ("Close the tab.", "please close this tab", "ferme l’onglet", "سكر التاب", "سكر الصفحة"):
            self.assertEqual(match(text), "close", text)
        for text in ("close", "don't close the tab", "close the tab then click", "سكر"):
            self.assertIsNone(match(text), text)

    def test_no_embedded_commands(self):
        for text in (
            "don't click",
            "oh hey close that thing",
            "ما تهبطش",
            "scroll down then click",
            "Nadhra don't open Gmail",
            "Nadhra, لا تفتح جوجل",
        ):
            self.assertIsNone(match(text))
            self.assertIsNone(request(text))

    def test_wake_spellings(self):
        task = "حل YouTube و لوّج على تونس"
        for name in ("نظرة", "نظرا", "نظره", "نَظْرَة", "نظراا", "نضرة", "نضرا",
                     "نذرا", "نزرة", "ندرا", "يا نظرا", "Nadhraa", "Nadra", "Nazra",
                     "Nadhrah", "Nadhara", "Nathra", "Ya NADHRA"):
            with self.subTest(name=name):
                self.assertEqual(request(name + "، " + task), task)
        for phrase in ("نظرا", "نظرا حل", "نظرات حل يوتيوب", "قال نظرا حل يوتيوب",
                       "نظرا لا تفتح يوتيوب", "Nadhraa don't open Chrome", "Nadhraopen my slides"):
            self.assertIsNone(request(phrase))

    def test_task(self):
        text = "حل Gmail و لوج على le cours"
        self.assertEqual(request("نظرة، " + text), text)
        self.assertIsNone(request(text))

    @patch.dict(os.environ, NADHRA_AUDIO_FILTER="1")
    def test_filter(self):
        for hz in (30, 1000):
            audio = (
                (6000 * np.sin(2 * np.pi * hz * np.arange(16000) / 16000))
                .astype(np.int16)
                .tobytes()
            )
            clean = CleanAudio()
            out = b"".join(clean(audio[i : i + 960]) for i in range(0, len(audio), 960))
            self.assertEqual(out, CleanAudio()(audio))
            if hz == 30:
                self.assertLess(rms(out), rms(audio) * 0.2)
            else:
                self.assertGreater(rms(out), rms(audio) * 0.98)
        with patch.dict(os.environ, NADHRA_AUDIO_FILTER="0"):
            self.assertEqual(CleanAudio()(audio), audio)
