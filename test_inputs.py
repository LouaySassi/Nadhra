import unittest
from unittest.mock import patch
from inputs import match
from head import Hold
from cloud import fennec

class Tests(unittest.TestCase):
    def test_hold(self):
        h = Hold()
        self.assertEqual([h.update(t,j,True,(10,20)) for t,j in
                          [(0,0),(50,.6),(500,.6),(610,.6),(1300,.6)]],
                         [False,False,False,True,False])

    def test_move(self):
        h = Hold()
        h.update(0,0,True,(10,20))
        h.update(30,.6,True,(10,20))
        self.assertFalse(h.update(650,.6,True,(100,20)))

    @patch("cloud.requests.post")
    def test_cloud(self, post):
        post.return_value.json.return_value = {"text":"إهبط."}
        self.assertEqual(match(fennec(bytes(16000),"dummy")), "down")
        self.assertEqual(post.call_args.kwargs["files"]["file"][1][:4],b"RIFF")
        self.assertIsNone(match("لا توقف"))
