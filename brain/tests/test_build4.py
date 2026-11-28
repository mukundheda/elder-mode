"""Build 4: a question about a thing is a question, not a Task (known gap from build 3), and the voice endpoint."""
import json, tempfile, unittest
from pathlib import Path
from brain import lines, server, task, voice

FX = Path(__file__).parent / "fixtures"
def load(name): return json.loads((FX / f"{name}.json").read_text())

class Thinker:
    name = "fake"
    def __init__(self): self.asked = []
    def next_step(self, *a, **k): return None
    def answer(self, question, task_id, compact, listener="maa"):
        self.asked.append(question)
        return {"kind": "answer", "say": "Wi-Fi घर का इंटरनेट है जो बिना तार के आता है।"}

class QuestionIsNotATask(unittest.TestCase):
    QUESTIONS = ["यह Wi-Fi क्या होता है?", "yeh wifi kya hota hai", "Wi-Fi ka matlab kya hai?", "what is wifi",
                 "इंटरनेट क्या है?", "volume kya hota hai", "WhatsApp video call kya hai", "ब्राइटनेस किसे कहते हैं?"]
    TASKS = {"Wi-Fi kaise chalu karu?": "wifi", "wifi chalu karo": "wifi", "wifi nahi chal raha kya karu": "wifi",
             "इंटरनेट नहीं चल रहा है": "wifi", "kya aap wifi chalu kar sakti hain?": "wifi",
             "wifi kya hai, chalu kaise karu": "wifi", "awaaz kam sunai deti hai": "volume",
             "phone ki memory bhar gayi hai": "storage", "Rahul ko photo bhejni hai": "photo",
             "beta ko video call karna hai": "video_call", "screen ki roshni badhao": "brightness",
             "वाई-फाई चालू करना है": "wifi", "internet kyon nahi chal raha": "wifi"}

    def test_a_question_about_a_thing_names_no_task(self):
        for q in self.QUESTIONS:
            with self.subTest(q=q):
                self.assertIsNone(task.task_from_ask(q))

    def test_asks_to_do_something_still_start_their_task(self):
        for a, t in self.TASKS.items():
            with self.subTest(a=a):
                self.assertEqual(task.task_from_ask(a), t)

    def test_outside_a_task_the_question_is_answered_and_no_task_starts(self):
        th = Thinker()
        st = server.State(thinker=th, cap_path=Path(tempfile.mkdtemp()) / "cap.json")
        r = server.handle("POST", "/ask", {"ask": "यह Wi-Fi क्या होता है?", "screen": load("pixel-home"),
                                            "listener": "maa"}, st)[1]
        self.assertIsNone(r["session"])
        self.assertIsNone(r["task"])
        self.assertEqual(r["say"], "Wi-Fi घर का इंटरनेट है जो बिना तार के आता है।")
        self.assertEqual(th.asked, ["यह Wi-Fi क्या होता है?"])
        self.assertEqual(st.sessions, {})


class FakeTTS:
    """Stands in for ElevenLabs. Records every call; returns bytes or raises."""
    def __init__(self, fail=False): self.calls, self.fail = [], fail
    def __call__(self, text, cfg):
        self.calls.append(text)
        if self.fail: raise OSError("down")
        return b"ID3fake-mp3-" + text.encode()

def make_voice(tmp, tts, **env):
    e = {"VOICE": "elevenlabs", "ELEVENLABS_API_KEY": "k", "TTS_DAILY_CHARS": "1000"}
    e.update(env)
    return voice.Voice(env=e, cache_dir=Path(tmp) / "voice", fetch=tts, clock=lambda: 1000.0)

class Speak(unittest.TestCase):
    def setUp(self): self.tmp = tempfile.mkdtemp()

    def test_speaks_a_line_and_caches_it_so_the_second_time_costs_nothing(self):
        tts = FakeTTS(); v = make_voice(self.tmp, tts)
        a, b = v.speak("गोले वाले बटन को दबाइए।"), v.speak("गोले वाले बटन को दबाइए।")
        self.assertEqual(a, b)
        self.assertTrue(a.startswith(b"ID3"))
        self.assertEqual(tts.calls, ["गोले वाले बटन को दबाइए।"])
        self.assertEqual(v.used_today(), len("गोले वाले बटन को दबाइए।"))

    def test_phone_voice_setting_never_calls_elevenlabs(self):
        tts = FakeTTS(); v = make_voice(self.tmp, tts, VOICE="phone")
        self.assertIsNone(v.speak("नमस्ते"))
        self.assertEqual(tts.calls, [])
        self.assertEqual(v.status()["voice"], "phone")

    def test_no_key_means_phone_voice(self):
        tts = FakeTTS(); v = make_voice(self.tmp, tts, ELEVENLABS_API_KEY="", ELEVENLABS_KEY_FILE="/nonexistent")
        self.assertIsNone(v.speak("नमस्ते"))
        self.assertEqual(tts.calls, [])
        self.assertEqual(v.status()["voice"], "phone")

    def test_key_can_come_from_a_file(self):
        f = Path(self.tmp) / "key"; f.write_text("filekey\n")
        v = make_voice(self.tmp, FakeTTS(), ELEVENLABS_API_KEY="", ELEVENLABS_KEY_FILE=str(f))
        self.assertEqual(v.cfg["key"], "filekey")
        self.assertEqual(v.status()["voice"], "elevenlabs")

    def test_failure_returns_none_so_the_phone_speaks_instead(self):
        v = make_voice(self.tmp, FakeTTS(fail=True))
        self.assertIsNone(v.speak("नमस्ते"))

    def test_daily_character_cap_falls_back_to_the_phone_voice(self):
        tts = FakeTTS(); v = make_voice(self.tmp, tts, TTS_DAILY_CHARS="10")
        self.assertIsNotNone(v.speak("नमस्ते"))           # 6 characters
        self.assertIsNone(v.speak("गोले वाले बटन"))       # would pass 10
        self.assertIsNotNone(v.speak("नमस्ते"))           # cached: free, still served
        self.assertEqual(len(tts.calls), 1)

    def test_empty_or_too_long_text_is_refused(self):
        tts = FakeTTS(); v = make_voice(self.tmp, tts)
        self.assertIsNone(v.speak(""))
        self.assertIsNone(v.speak("क" * 401))
        self.assertEqual(tts.calls, [])

    def test_http_speak_returns_audio_or_204_for_the_phone_voice(self):
        st = server.State(thinker=Thinker(), cap_path=Path(self.tmp) / "cap.json")
        st.voice = make_voice(self.tmp, FakeTTS())
        st.remember("नमस्ते")
        code, body, ctype = server.speak(st, {"text": "नमस्ते"})
        self.assertEqual((code, ctype), (200, "audio/mpeg"))
        self.assertTrue(body.startswith(b"ID3"))
        st.voice = make_voice(self.tmp, FakeTTS(), VOICE="phone")
        code, body, ctype = server.speak(st, {"text": "नमस्ते"})
        self.assertEqual(code, 204)

    def test_only_lines_the_brain_said_are_voiced(self):
        st = server.State(thinker=Thinker(), cap_path=Path(self.tmp) / "cap.json")
        tts = FakeTTS(); st.voice = make_voice(self.tmp, tts)
        self.assertEqual(server.speak(st, {"text": "any text at all"})[0], 204)
        self.assertEqual(server.speak(st, {"text": lines.FILLER})[0], 200)       # the phone's own filler line
        r = server.handle("POST", "/ask", {"ask": "wifi chalu karo", "screen": load("pixel-home"), "listener": "maa"}, st)[1]
        self.assertEqual(server.speak(st, {"text": r["say"]})[0], 200)            # a line the Brain just returned
        self.assertEqual(tts.calls, [lines.FILLER, r["say"]])

    def test_a_failed_call_rests_the_voice_for_a_minute(self):
        tts = FakeTTS(fail=True); v = make_voice(self.tmp, tts)
        self.assertIsNone(v.speak("एक")); self.assertIsNone(v.speak("दो"))
        self.assertEqual(tts.calls, ["एक"])

    def test_health_names_the_voice(self):
        st = server.State(thinker=Thinker(), cap_path=Path(self.tmp) / "cap.json")
        st.voice = make_voice(self.tmp, FakeTTS())
        h = server.handle("GET", "/health", None, st)[1]
        self.assertEqual(h["voice"], "elevenlabs")

if __name__ == "__main__":
    unittest.main()
