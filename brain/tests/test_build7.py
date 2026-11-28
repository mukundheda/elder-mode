"""Build 7 (28 Nov), Mukund's answers D3b, D12 and D13 level 1.
D3b: when the Helper cannot help, the phone offers WhatsApp with her screenshot and "मुझे यहाँ मदद चाहिए"; she taps send
herself; never on a payment screen; the can't-do question is logged (text only, only with her consent)."""
import copy, json, tempfile, unittest
from pathlib import Path
from brain import feedback, lines, server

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
    def ask(self, text, scr="pixel-home", consent=None, session=None):
        body = {"ask": text, "screen": load(scr) if isinstance(scr, str) else scr, "listener": "maa"}
        if consent is not None: body["consent"] = consent
        if session: body["session"] = session
        return server.handle("POST", "/ask", body, self.st)[1]
    def rows(self):
        p = self.tmp / "feedback.jsonl"
        return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []

class CannotShare(Base):
    def test_cannot_offers_the_whatsapp_share(self):
        self.th.ans = {"kind": "cannot"}
        r = self.ask("mera bijli ka bill dikhao")
        self.assertEqual(r["say"], lines.CANNOT)
        self.assertIs(r["share"], True)
    def test_a_plain_answer_or_unknown_offers_nothing(self):
        self.th.ans = {"kind": "answer", "say": "यह बैटरी का निशान है।"}
        self.assertNotIn("share", self.ask("yeh kya hai"))
        self.th.ans = None
        self.assertNotIn("share", self.ask("kuch bhi"))
    def test_never_on_a_payment_screen(self):
        self.th.ans = {"kind": "cannot"}
        r = self.ask("paise kaise bheju", "phonepe-pay", consent=True)
        self.assertEqual(r["say"], lines.PAYMENT)
        self.assertNotIn("share", r)
        self.assertEqual(self.rows(), [])   # nothing from a payment screen is logged either
    def test_a_task_that_gives_up_offers_the_share(self):
        scr = copy.deepcopy(load("pixel-internet-on"))
        r = self.ask("wifi chalu karo", scr)
        sess = self.st.sessions[r["session"]]
        sess["fix"], sess["fix_at"] = ["end"], 0
        con = copy.deepcopy(load("pixel-internet-connected")); con["device"]["internet"] = False
        sess["connected_since"] = 0
        r = server.handle("POST", "/step", {"session": r["session"], "screen": con}, self.st)[1]
        self.assertEqual((r["step"]["kind"], r["say"]), ("stop", lines.FIX_GAVE_UP))
        self.assertIs(r["share"], True)
    def test_a_payment_stop_never_offers_the_share(self):
        r = self.ask("wifi chalu karo", "pixel-internet-on")
        r = server.handle("POST", "/step", {"session": r["session"], "screen": load("phonepe-pay")}, self.st)[1]
        self.assertEqual(r["say"], lines.PAYMENT); self.assertNotIn("share", r)
    def test_mid_task_cannot_carries_on_without_the_share(self):
        """Mid-Task the Task carries on (D4), so the share would pull her away from it."""
        s = self.ask("wifi chalu karo", "pixel-internet-on")["session"]
        self.th.ans = {"kind": "cannot"}
        r = self.ask("bill bharna hai", "pixel-internet-on", session=s)
        self.assertEqual(r["step"]["kind"], "resume"); self.assertNotIn("share", r)

class CannotLog(Base):
    def test_cannot_is_logged_as_text_with_consent(self):
        self.th.ans = {"kind": "cannot"}
        self.ask("mera bijli ka bill dikhao", consent=True)
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual({k: rows[0][k] for k in ("kind", "ask", "app")},
                         {"kind": "cantdo", "ask": "mera bijli ka bill dikhao", "app": load("pixel-home")["package"]})
        self.assertEqual(set(rows[0]), {"t", "kind", "ask", "app"})   # text only: no screen, no nodes, no device
    def test_no_consent_no_log(self):
        self.th.ans = {"kind": "cannot"}
        self.ask("mera bill dikhao", consent=False)
        self.ask("mera bill dikhao")   # an old phone that never asked her: no log
        self.assertEqual(self.rows(), [])
    def test_numbers_and_emails_are_taken_out(self):
        self.th.ans = {"kind": "cannot"}
        self.ask("9876543210 pe paise bhejo aur ram@gmail.com pe mail karo, otp 4521", consent=True)
        a = self.rows()[0]["ask"]
        for bad in ("9876543210", "ram@gmail.com", "4521"):
            self.assertNotIn(bad, a)
        self.assertIn("paise bhejo", a)
    def test_consent_must_be_true_not_truthy(self):
        self.th.ans = {"kind": "cannot"}
        self.ask("bill dikhao", consent="no")
        self.assertEqual(self.rows(), [])

class AnswerPrompt(unittest.TestCase):
    def test_a_clear_request_outside_the_tasks_is_cannot_not_unclear(self):
        """Seen on the emulator: Haiku called "train ka ticket book karna hai" unclear on the home screen, so no share."""
        from brain import thinkers
        p = thinkers.build_answer_prompt("train ka ticket", None, "app: launcher")
        self.assertIn("whatever is on\nthe screen", p)
        self.assertIn('"unclear" ONLY when the words themselves make no sense', p)

class ShareLines(unittest.TestCase):
    def test_the_offer_is_a_phone_line_the_brain_voices_and_makes_no_promise(self):
        self.assertIn(lines.SHARE_OFFER, lines.APP_LINES)
        self.assertTrue(lines.safe(lines.SHARE_OFFER))
        self.assertEqual(lines.SHARE_TEXT, "मुझे यहाँ मदद चाहिए")

# ---------------------------------------------------------------- D12
def finish_wifi(t, consent=True):
    """A Wi-Fi Task that ends done: the phone then asks "काम हो गया?"."""
    r = t.ask("wifi chalu karo", "pixel-internet-on", consent=consent)
    s = r["session"]
    d = server.handle("POST", "/step", {"session": s, "screen": load("pixel-internet-connected")}, t.st)[1]
    return s, d

class DoneQuestion(Base):
    def fb(self, session, answer, consent=True):
        return server.handle("POST", "/feedback", {"session": session, "answer": answer, "consent": consent}, self.st)
    def test_a_done_task_asks_kaam_ho_gaya(self):
        s, d = finish_wifi(self)
        self.assertEqual(d["step"]["kind"], "done")
        self.assertEqual(d["feedback"], {"session": s, "say": lines.DONE_Q})
    def test_haan_is_thanked_and_not_logged(self):
        s, _ = finish_wifi(self)
        code, r = self.fb(s, "haan")
        self.assertEqual((code, r["say"]), (200, lines.DONE_YES))
        self.assertEqual(self.rows(), [])
    def test_nahi_is_logged_as_text_with_where_it_stopped(self):
        s, _ = finish_wifi(self)
        code, r = self.fb(s, "nahi hua")
        self.assertEqual(r["say"], lines.done_no(True))
        self.assertIs(r["share"], True)   # D3b: it did not help, so WhatsApp is offered too
        rows = self.rows()
        self.assertEqual([(x["kind"], x["task"], x["ask"]) for x in rows], [("nahi", "wifi", "wifi chalu karo")])
        self.assertEqual(rows[0]["app"], "com.android.settings")
    def test_nahi_without_consent_is_not_logged_and_says_so_honestly(self):
        s, _ = finish_wifi(self, consent=False)
        r = self.fb(s, "nahi", consent=False)[1]
        self.assertEqual(r["say"], lines.done_no(False)); self.assertEqual(self.rows(), [])
    def test_consent_is_the_one_given_at_the_start_of_the_task(self):
        """She said no at setup: a /feedback that claims consent cannot log the Task."""
        s, _ = finish_wifi(self, consent=False)
        self.fb(s, "nahi", consent=True)
        self.assertEqual(self.rows(), [])
    def test_unclear_answer_is_asked_once_more_then_dropped(self):
        s, _ = finish_wifi(self)
        r = self.fb(s, "pata nahi")[1]
        self.assertEqual((r["say"], r.get("listen")), (lines.SAY_YES_NO, True))
        r = self.fb(s, "hmm")[1]
        self.assertEqual(r["say"], lines.DONE_YES_NO_GAVE_UP); self.assertNotIn("listen", r)
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.fb(s, "nahi")[0], 404)   # asked and closed: one answer per Task
    def test_one_answer_per_task(self):
        s, _ = finish_wifi(self)
        self.fb(s, "nahi"); self.assertEqual(self.fb(s, "nahi")[0], 404)
        self.assertEqual(len(self.rows()), 1)
    def test_unknown_or_old_session_is_404(self):
        self.assertEqual(self.fb("nope", "nahi")[0], 404)
        s, _ = finish_wifi(self)
        self.t += server.FEEDBACK_TTL + 1
        self.assertEqual(self.fb(s, "nahi")[0], 404)
    def test_a_name_she_said_is_never_logged(self):
        self.th.step = None
        r = self.ask("rahul ko video call karo", "pixel-home", consent=True)
        sess = self.st.sessions[r["session"]]
        server._ended(self.st, sess)   # as if the call screen showed
        self.fb(r["session"], "nahi")
        self.assertEqual(self.rows()[0]["ask"], "<name> ko video call karo")

class FailedLog(Base):
    def test_a_task_that_gives_up_is_logged_without_asking(self):
        r = self.ask("wifi chalu karo", "pixel-internet-on", consent=True)
        sess = self.st.sessions[r["session"]]
        sess["fix"], sess["fix_at"], sess["connected_since"] = ["end"], 0, 0
        con = copy.deepcopy(load("pixel-internet-connected")); con["device"]["internet"] = False
        d = server.handle("POST", "/step", {"session": r["session"], "screen": con}, self.st)[1]
        self.assertNotIn("feedback", d)
        rows = self.rows()
        self.assertEqual([(x["kind"], x["task"], x["where"]) for x in rows], [("failed", "wifi", lines.FIX_GAVE_UP)])
    def test_payment_stop_is_never_logged(self):
        r = self.ask("wifi chalu karo", "pixel-internet-on", consent=True)
        server.handle("POST", "/step", {"session": r["session"], "screen": load("phonepe-pay")}, self.st)
        self.assertEqual(self.rows(), [])
    def test_no_consent_no_failed_log(self):
        r = self.ask("wifi chalu karo", "pixel-internet-on", consent=False)
        sess = self.st.sessions[r["session"]]
        sess["fix"], sess["fix_at"], sess["connected_since"] = ["end"], 0, 0
        con = copy.deepcopy(load("pixel-internet-connected")); con["device"]["internet"] = False
        server.handle("POST", "/step", {"session": r["session"], "screen": con}, self.st)
        self.assertEqual(self.rows(), [])

class Ranking(Base):
    def test_cantdo_asks_are_ranked_most_asked_first(self):
        self.th.ans = {"kind": "cannot"}
        for a in ["Bill kaise bharu?", "bill kaise bharu", "  BILL kaise bharu ", "youtube kholo", "youtube kholo", "train ticket"]:
            self.ask(a, consent=True)
        s, _ = finish_wifi(self); server.handle("POST", "/feedback", {"session": s, "answer": "nahi", "consent": True}, self.st)
        code, r = server.handle("GET", "/feedback.json", None, self.st)
        self.assertEqual(code, 200)
        self.assertEqual([(x["ask"], x["count"]) for x in r["cantdo"]], [("bill kaise bharu", 3), ("youtube kholo", 2), ("train ticket", 1)])
        self.assertEqual(r["nahi"], [{"task": "wifi", "count": 1}])
        self.assertEqual(r["failed"], [])
    def test_empty_log_is_an_empty_ranking(self):
        self.assertEqual(server.handle("GET", "/feedback.json", None, self.st)[1], {"cantdo": [], "nahi": [], "failed": []})
    def test_page_is_kept_to_this_computer_unless_a_key_is_set(self):
        self.assertFalse(server.may_see_feedback("192.168.1.9", "", {}))
        self.assertTrue(server.may_see_feedback("127.0.0.1", "", {}))
        self.assertFalse(server.may_see_feedback("127.0.0.1", "", {"FEEDBACK_KEY": "k1"}))
        self.assertTrue(server.may_see_feedback("192.168.1.9", "key=k1", {"FEEDBACK_KEY": "k1"}))
        self.assertFalse(server.may_see_feedback("192.168.1.9", "key=k2", {"FEEDBACK_KEY": "k1"}))
        # review round 1: a proxy on this computer connects from 127.0.0.1; a forwarded request is not this computer
        self.assertFalse(server.may_see_feedback("127.0.0.1", "", {}, {"X-Forwarded-For": "100.64.0.9"}))
        self.assertTrue(server.may_see_feedback("127.0.0.1", "key=k1", {"FEEDBACK_KEY": "k1"}, {"Via": "1.1 proxy"}))

class DoneLines(unittest.TestCase):
    def test_lines_make_no_promise_and_are_short(self):
        for l in (lines.DONE_Q, lines.DONE_YES, lines.done_no(True), lines.done_no(False), lines.DONE_YES_NO_GAVE_UP):
            self.assertTrue(lines.safe(l), l)
        self.assertIn(lines.DONE_Q, lines.APP_LINES)

if __name__ == "__main__":
    unittest.main()
