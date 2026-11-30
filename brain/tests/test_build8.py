"""Build 8 (29 Nov): a Task she can leave ("रहने दो", or a new Ask for another Task), "फिर से बताओ" replays the last
Step, and "यह क्या है?" anywhere is answered from the screen with the guide flying to the thing it names."""
import json, tempfile, unittest
from pathlib import Path
from brain import feedback, lines, server, task

FX = Path(__file__).parent / "fixtures"
def load(name): return json.loads((FX / f"{name}.json").read_text())

class Thinker:
    name = "fake"
    def __init__(self, ans=None, step=None): self.ans, self.step, self.asked = ans, step, []
    def next_step(self, *a, **k): return self.step
    def answer(self, question, *a, **k):
        self.asked.append(question); return self.ans

class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.th = Thinker()
        self.st = server.State(thinker=self.th, cap_path=self.tmp / "cap.json")
        self.st.feedback = feedback.Log(self.tmp / "feedback.jsonl")
        self.t = 1000.0; self.st.clock = lambda: self.t
    def ask(self, text, scr="pixel-settings", session=None):
        body = {"ask": text, "screen": load(scr) if isinstance(scr, str) else scr, "listener": "maa"}
        if session: body["session"] = session
        return server.handle("POST", "/ask", body, self.st)[1]
    def start(self, text="wifi chalu karo", scr="pixel-settings"):
        r = self.ask(text, scr)
        self.assertIsNotNone(r["session"]); self.assertEqual(r["step"]["kind"], "tap")
        return r

class Words(unittest.TestCase):
    def test_abandon_words(self):
        for a in ["rehne do", "रहने दो", "छोड़ो", "chhodo isko", "बस करो", "nahi karna", "cancel", "बंद करो"]:
            self.assertTrue(task.is_abandon(a), a)
        for a in ["wifi band karo", "आवाज़ बंद करो", "wifi chalu karo", "रमेश को 100 रुपये भेजने हैं", "yeh kya hai"]:
            self.assertFalse(task.is_abandon(a), a)
    def test_replay_words(self):
        for a in ["phir se batao", "फिर से बताओ", "dobara bolo", "दोबारा", "samajh nahi aaya", "समझ नहीं आया", "ek baar aur"]:
            self.assertTrue(task.is_replay(a), a)
        for a in ["phir se wifi chalu karo", "yeh kya hai", "rehne do"]:
            self.assertFalse(task.is_replay(a), a)

class Abandon(Base):
    def test_rehne_do_ends_the_task(self):
        r = self.start()
        out = self.ask("रहने दो", session=r["session"])
        self.assertEqual(out["say"], lines.ABANDON)
        self.assertEqual(out["step"]["kind"], "stop")
        self.assertIsNone(out["session"])
        self.assertNotIn(r["session"], self.st.sessions)
        self.assertEqual(self.th.asked, [])   # no thinker call, no "question" answer
    def test_rehne_do_with_no_task_is_a_plain_ok(self):
        out = self.ask("rehne do")
        self.assertEqual((out["say"], out["step"], out["session"]), (lines.ABANDON, None, None))
    def test_a_new_ask_for_another_task_ends_the_old_one_and_starts_it(self):
        r = self.start()
        out = self.ask("awaaz badhao", session=r["session"])
        self.assertEqual(out["task"], "volume")
        self.assertNotEqual(out["session"], r["session"])
        self.assertNotIn(r["session"], self.st.sessions)
        self.assertTrue(out["say"].startswith(lines.START["volume"]))
    def test_the_same_task_named_again_is_still_a_question(self):
        self.th.ans = {"kind": "answer", "say": "Wi-Fi से इंटरनेट चलता है।"}
        r = self.start()
        out = self.ask("wifi kaise chalu karu", session=r["session"])
        self.assertEqual(out["session"], r["session"])
        self.assertEqual(out["step"]["kind"], "resume")
    def test_a_what_is_question_naming_another_task_stays_a_question(self):
        self.th.ans = {"kind": "answer", "say": "यह आवाज़ का बटन है।"}
        r = self.start()
        out = self.ask("awaaz kya hoti hai", session=r["session"])
        self.assertEqual((out["session"], out["step"]["kind"]), (r["session"], "resume"))

class Replay(Base):
    def test_phir_se_repeats_the_last_step_exactly(self):
        r = self.start()
        out = self.ask("फिर से बताओ", session=r["session"])
        self.assertEqual(out["session"], r["session"])
        self.assertEqual(out["step"]["kind"], "replay")
        self.assertEqual(out["step"]["bounds"], r["step"]["bounds"])
        self.assertEqual(out["step"]["say"], r["step"]["say"])
        self.assertEqual(out["say"], r["step"]["say"])
        self.assertEqual(self.th.asked, [])
    def test_phir_se_with_no_task_tells_the_phone_to_repeat_its_own_last_line(self):
        out = self.ask("phir se batao")
        self.assertIs(out.get("replay"), True)
        self.assertIsNone(out["session"]); self.assertIsNone(out["step"])
    def test_phir_se_on_a_payment_screen_still_stops(self):
        r = self.start()
        out = self.ask("phir se batao", "phonepe-pay", session=r["session"])
        self.assertEqual(out["say"], lines.PAYMENT)

class PointWhileAnswering(Base):
    def test_answer_naming_a_tappable_node_returns_its_bounds(self):
        scr = load("pixel-settings")
        n = next(x for x in scr["nodes"] if x.get("click") and x.get("text"))
        self.th.ans = {"kind": "answer", "say": "यह सेटिंग का हिस्सा है।", "node": n["id"]}
        out = self.ask("yeh kya hai", scr)
        self.assertEqual(out["say"], "यह सेटिंग का हिस्सा है।")
        self.assertEqual(out["point"], n["bounds"])
    def test_a_made_up_node_points_at_nothing(self):
        self.th.ans = {"kind": "answer", "say": "यह सेटिंग है।", "node": 99999}
        out = self.ask("yeh kya hai")
        self.assertNotIn("point", out)
    def test_mid_task_answer_points_then_resumes(self):
        r = self.start()
        scr = load("pixel-settings")
        n = next(x for x in scr["nodes"] if x.get("click") and x.get("text"))
        self.th.ans = {"kind": "answer", "say": "यह एक बटन है।", "node": n["id"]}
        out = self.ask("yeh kya hai", scr, session=r["session"])
        self.assertEqual(out["step"]["kind"], "resume")
        self.assertEqual(out["point"], n["bounds"])

if __name__ == "__main__":
    unittest.main()
