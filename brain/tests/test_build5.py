"""Build 5: gaps the test audit found. The daily cap is really charged, old Tasks are forgotten,
the voice key never leaves the Brain, and the HTTP layer survives odd bodies."""
import json, tempfile, threading, unittest, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from brain import lines, server, voice

FX = Path(__file__).parent / "fixtures"
def load(name): return json.loads((FX / f"{name}.json").read_text())
KEY = "sk-SECRET-never-leaves-123"

class Counting:
    """A thinker that always gives up, so the Fixed lesson answers; counts how often it was asked."""
    name = "fake"
    def __init__(self): self.steps, self.answers = 0, 0
    def next_step(self, *a, **k):
        self.steps += 1
        return None
    def answer(self, *a, **k):
        self.answers += 1
        return {"kind": "answer", "say": "यह एक बटन है।"}

def state(tmp, thinker=None, cap=300):
    st = server.State(thinker=thinker or Counting(), daily_cap=cap, cap_path=Path(tmp) / "cap.json")
    st.voice = voice.Voice(env={"VOICE": "elevenlabs", "ELEVENLABS_API_KEY": KEY}, cache_dir=Path(tmp) / "v",
                           fetch=lambda text, cfg: b"ID3" + text.encode(), clock=lambda: 1000.0)
    return st

def ask(st, words, scr="pixel-home", session=None):
    b = {"ask": words, "screen": load(scr), "listener": "maa"}
    if session:
        b["session"] = session
    return server.handle("POST", "/ask", b, st)

class CapIsCharged(unittest.TestCase):
    def test_every_thinker_call_is_charged_and_an_empty_cap_stops_the_thinker(self):
        th = Counting(); st = state(tempfile.mkdtemp(), th, cap=2)
        code, r = ask(st, "wifi chalu karo")
        self.assertEqual((code, th.steps, st.cap.used()), (200, 1, 1))
        server.handle("POST", "/step", {"session": r["session"], "screen": load("pixel-settings")}, st)
        self.assertEqual((th.steps, st.cap.used()), (2, 2))
        code, r2 = server.handle("POST", "/step", {"session": r["session"], "screen": load("pixel-network")}, st)
        self.assertEqual(th.steps, 2)                     # cap spent: the thinker is not called again
        self.assertEqual(st.cap.used(), 2)
        self.assertEqual(code, 200)
        self.assertEqual(r2["step"]["source"], "fixed_lesson")  # the Fixed lesson still leads her
        self.assertEqual(r2["step"]["kind"], "tap")

    def test_a_question_is_charged_too_and_an_empty_cap_gives_the_fixed_line(self):
        th = Counting(); st = state(tempfile.mkdtemp(), th, cap=1)
        self.assertEqual(ask(st, "यह Wi-Fi क्या होता है?")[1]["say"], "यह एक बटन है।")
        r = ask(st, "यह Wi-Fi क्या होता है?")[1]
        self.assertEqual(th.answers, 1)
        self.assertEqual(r["say"], lines.unknown("maa"))
        self.assertIsNone(r["session"])

class OldTasksAreForgotten(unittest.TestCase):
    def test_after_30_minutes_the_task_is_gone_and_a_new_ask_starts_fresh(self):
        st = state(tempfile.mkdtemp()); t = [1000.0]; st.clock = lambda: t[0]
        sid = ask(st, "wifi chalu karo")[1]["session"]
        t[0] += 30 * 60 - 1   # the written rule: 30 minutes, not whatever the setting says
        self.assertEqual(server.handle("POST", "/step", {"session": sid, "screen": load("pixel-home")}, st)[0], 200)
        t[0] += 30 * 60 + 1   # the Step above touched it, so count from there
        self.assertEqual(server.handle("POST", "/step", {"session": sid, "screen": load("pixel-home")}, st),
                         (404, {"error": "unknown session"}))
        r = ask(st, "awaaz kam sunai deti hai", session=sid)[1]   # not "mid-Task" any more: a new Task starts
        self.assertEqual(r["task"], "volume")
        self.assertNotEqual(r["session"], sid)
        self.assertNotEqual(r["step"]["kind"], "resume")

    def test_past_the_limit_the_least_recently_used_task_is_dropped(self):
        st = state(tempfile.mkdtemp()); t = [1000.0]; st.clock = lambda: t[0]
        old, server.MAX_SESSIONS = server.MAX_SESSIONS, 3
        try:
            ids = []
            for _ in range(4):
                t[0] += 1
                ids.append(ask(st, "wifi chalu karo")[1]["session"])
            self.assertEqual(set(st.sessions), set(ids[1:]))
        finally:
            server.MAX_SESSIONS = old

class KeyNeverLeaves(unittest.TestCase):
    def test_no_reply_body_carries_the_voice_key(self):
        st = state(tempfile.mkdtemp())
        self.assertEqual(st.voice.status()["voice"], "elevenlabs")   # the key is loaded, so a leak is possible
        bodies = [server.handle("GET", "/health", None, st)[1]]
        code, r = ask(st, "wifi chalu karo"); bodies.append(r)
        bodies.append(server.handle("POST", "/step", {"session": r["session"], "screen": load("pixel-settings")}, st)[1])
        bodies.append(ask(st, "yeh kya hai?", session=r["session"])[1])
        bodies.append(ask(st, "यह Wi-Fi क्या होता है?")[1])
        for b in bodies:
            self.assertNotIn(KEY, json.dumps(b, ensure_ascii=False))
            self.assertNotIn(KEY[3:12], json.dumps(b, ensure_ascii=False))

class HttpLayer(unittest.TestCase):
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

    def post(self, path, raw):
        req = urllib.request.Request(self.base + path, data=raw, headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, r.headers.get("content-type"), r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("content-type"), e.read()

    def test_speak_over_http_voices_a_known_line_and_refuses_the_rest(self):
        self.st.remember("नमस्ते")
        code, ctype, body = self.post("/speak", json.dumps({"text": "नमस्ते"}).encode())
        self.assertEqual((code, ctype), (200, "audio/mpeg"))
        self.assertEqual(body, b"ID3" + "नमस्ते".encode())
        self.assertEqual(self.post("/speak", b'{"text": "unknown words"}'), (204, "audio/mpeg", b""))

    def test_odd_bodies_get_a_plain_refusal_never_a_dropped_connection(self):
        for raw in (b'{"text": 5}', b'{"text": ["a"]}', b'[1, 2]', b'"just a string"', b'null'):
            with self.subTest(raw=raw):
                self.assertIn(self.post("/speak", raw)[0], (204, 400))
        self.assertEqual(self.post("/speak", b'{"text": 5}')[0], 204)
        self.assertEqual(self.post("/speak", b"{not json")[0], 400)
        self.assertEqual(self.post("/step", b'"just a string"')[0], 400)
        self.assertEqual(self.post("/ask", b"[1, 2]")[0], 400)

    def test_a_body_past_the_limit_is_refused_unread(self):
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=5)
        c.putrequest("POST", "/ask"); c.putheader("content-length", str(server.MAX_BODY + 1)); c.endheaders()
        self.assertEqual(c.getresponse().status, 413)
        c.close()

    def test_health_over_http_has_no_key(self):
        with urllib.request.urlopen(self.base + "/health", timeout=5) as r:
            raw = r.read().decode()
        self.assertEqual(json.loads(raw)["voice"], "elevenlabs")
        self.assertNotIn(KEY, raw)

class WhatIsHasMoreForms(unittest.TestCase):
    """Fidelity review: feminine/plural forms, habitual verbs and 'I do not understand' were read as Tasks."""
    QUESTIONS = ["memory kya hoti hai", "स्टोरेज क्या होती है", "wifi kya karta hai", "WhatsApp video call kya hote hain",
                 "mujhe samajh nahi aata wifi kya hota hai", "पता नहीं इंटरनेट क्या होता है", "wifi online kya hota hai",
                 "volume kya karta hai", "वाई-फाई क्या करता है?"]
    TASKS = {"wifi kya hai, chalu kaise karu": "wifi", "wifi on karo": "wifi", "wifi off kar do": "wifi",
             "internet nahi chal raha, kya karu": "wifi", "wifi kya hai? jod do": "wifi", "wifi kya hai karo on": "wifi",
             "memory kya hoti hai, khali karni hai": "storage", "awaaz kya hoti hai, badhao": "volume",
             "wifi kya hai karna hai chalu": "wifi", "इंटरनेट क्या है, चालू करो": "wifi"}

    def test_questions_name_no_task(self):
        from brain import task
        for q in self.QUESTIONS:
            with self.subTest(q=q):
                self.assertIsNone(task.task_from_ask(q))

    def test_asks_to_do_still_start_their_task(self):
        from brain import task
        for a, t in self.TASKS.items():
            with self.subTest(a=a):
                self.assertEqual(task.task_from_ask(a), t)

class VoiceCapUnderLoad(unittest.TestCase):
    def test_two_new_lines_at_once_cannot_both_pass_the_cap_and_a_failed_call_still_counts(self):
        tmp, gate, calls = tempfile.mkdtemp(), threading.Event(), []
        def slow(text, cfg):
            calls.append(text); gate.wait(5)
            raise OSError("timed out")
        v = voice.Voice(env={"VOICE": "elevenlabs", "ELEVENLABS_API_KEY": "k", "TTS_DAILY_CHARS": "10"},
                        cache_dir=Path(tmp) / "v", fetch=slow, clock=lambda: 1000.0)
        out = []
        ts = [threading.Thread(target=lambda w=w: out.append(v.speak(w))) for w in ("नमस्ते", "गोला")]   # 6 + 4 chars
        ts.append(threading.Thread(target=lambda: out.append(v.speak("बटन दबा"))))                        # 7: over the cap
        for t in ts: t.start()
        import time; time.sleep(0.3); gate.set()
        for t in ts: t.join(5)
        self.assertEqual(out, [None, None, None])
        self.assertEqual(sorted(calls), sorted(["नमस्ते", "गोला"]))
        self.assertEqual(v.used_today(), 10)   # both failed calls still counted

class LanUrl(unittest.TestCase):
    def test_public_url_wins_and_a_loopback_guess_is_never_offered(self):
        import os, socket
        from unittest import mock
        with mock.patch.dict(os.environ, {"PUBLIC_URL": "http://192.168.1.7:8787/"}):
            self.assertEqual(server.lan_url(), "http://192.168.1.7:8787")
        class Sock:
            def __init__(self, *a): pass
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def connect(self, a): pass
            def getsockname(self): return (self.ip, 0)
        env = {k: v for k, v in os.environ.items() if k not in ("PUBLIC_URL", "PORT")}
        with mock.patch.dict(os.environ, env, clear=True):
            for ip, want in (("127.0.0.1", None), ("192.168.1.7", "http://192.168.1.7:8787")):
                S = type("S", (Sock,), {"ip": ip})
                with mock.patch.object(socket, "socket", S):
                    self.assertEqual(server.lan_url(), want)

if __name__ == "__main__":
    unittest.main()
