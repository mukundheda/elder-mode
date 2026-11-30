"""BRAIN_KEY (his ask, 30 Nov): an optional sign-in so a family's Brain can be reached from the internet.
Unset: the Brain stays open, so `docker compose up` works with no keys (hackathon rule).
Set: asking, steps, voice and her yes/no answers need the X-Brain-Key header. Pages, health and the
family share (it has its own per-phone key) stay as they were."""
import json, os, tempfile, threading, unittest, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
from unittest import mock
from brain import server
from test_build5 import state

KEY = "test-brain-key-123"
GATED = ("/ask", "/step", "/speak", "/feedback")

class KeyCheck(unittest.TestCase):
    def test_no_key_set_lets_everything_in(self):
        self.assertTrue(server.brain_key_ok({}, env={}))
        self.assertTrue(server.brain_key_ok({"X-Brain-Key": "anything"}, env={"BRAIN_KEY": ""}))
    def test_key_set_needs_the_exact_key(self):
        env = {"BRAIN_KEY": KEY}
        self.assertTrue(server.brain_key_ok({"X-Brain-Key": KEY}, env=env))
        for h in ({}, {"X-Brain-Key": ""}, {"X-Brain-Key": KEY + "x"}, {"X-Brain-Key": KEY[:-1]}, {"X-Brain-Key": KEY.upper()}):
            with self.subTest(h=h):
                self.assertFalse(server.brain_key_ok(h, env=env))

class OverHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.st = state(tempfile.mkdtemp())
        H = type("H", (server.Handler,), {"st": cls.st})
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()

    def call(self, path, body=None, key=None):
        h = {"content-type": "application/json"}
        if key is not None:
            h["X-Brain-Key"] = key
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    def test_with_a_key_set_the_gated_paths_refuse_a_missing_or_wrong_key(self):
        with mock.patch.dict(os.environ, {"BRAIN_KEY": KEY}):
            for p in GATED:
                with self.subTest(p=p):
                    self.assertEqual(self.call(p, {"ask": "wifi"}), 401)
                    self.assertEqual(self.call(p, {"ask": "wifi"}, key="wrong"), 401)

    def test_with_a_key_set_the_right_key_gets_through(self):
        with mock.patch.dict(os.environ, {"BRAIN_KEY": KEY}):
            self.assertEqual(self.call("/ask", {"ask": "Wi-Fi kaise chalu karu?", "screen": {}}, key=KEY), 200)
            self.assertNotEqual(self.call("/speak", {"text": "x"}, key=KEY), 401)

    def test_with_a_key_set_pages_and_health_stay_open(self):
        with mock.patch.dict(os.environ, {"BRAIN_KEY": KEY}):
            for p in ("/health", "/", "/pretend"):
                with self.subTest(p=p):
                    self.assertEqual(self.call(p), 200)

    def test_with_a_key_set_the_app_download_is_off(self):
        # Codex round 1 (HIGH): a keyed app must never be served by the Brain it unlocks; families get it privately.
        apk = os.path.join(tempfile.mkdtemp(), "app.apk"); open(apk, "wb").write(b"PK")
        with mock.patch.dict(os.environ, {"BRAIN_KEY": "", "APK_PATH": apk}):
            self.assertEqual(self.call("/app.apk"), 200)   # open Brain: the QR install still works
        with mock.patch.dict(os.environ, {"BRAIN_KEY": KEY, "APK_PATH": apk}):
            self.assertEqual(self.call("/app.apk"), 404)

    def test_without_a_key_set_nothing_changes(self):
        with mock.patch.dict(os.environ, {"BRAIN_KEY": ""}):
            self.assertEqual(self.call("/ask", {"ask": "Wi-Fi kaise chalu karu?", "screen": {}}), 200)

if __name__ == "__main__":
    unittest.main()
