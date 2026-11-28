"""D3 (honest line), D4 (talk at any point) and D5 (check the result, short fix list). Mukund, 28 Nov."""
import copy, json, tempfile, unittest
from pathlib import Path
from brain import server, lines

FX = Path(__file__).parent / "fixtures"
def load(name): return json.loads((FX / f"{name}.json").read_text())

def with_device(name, **dev):
    s = copy.deepcopy(load(name)); s["device"].update(dev); return s

ON_LIST = "pixel-internet-on"             # Wi-Fi switch on, network list, not connected
CONNECTED = "pixel-internet-connected"    # Sharma Home connected
OFF = "pixel-internet-off"                # Wi-Fi switch off

class Thinker:
    """Stands in for Claude. Step replies and answers are fixed; records what it was asked."""
    name = "fake"
    def __init__(self, step=None, answer=None):
        self.step, self.ans, self.asked = step, answer, []
    def next_step(self, task_id, ask, compact, history, listener="maa"):
        return self.step
    def answer(self, question, task_id, compact, listener="maa"):
        self.asked.append(question)
        if isinstance(self.ans, Exception): raise self.ans
        return self.ans

class Base(unittest.TestCase):
    def setUp(self):
        self.t = 1000.0
        self.th = Thinker()
        self.st = server.State(thinker=self.th, cap_path=Path(tempfile.mkdtemp()) / "cap.json")
        self.st.clock = lambda: self.t
    def ask(self, text, scr, session=None, listener="maa"):
        body = {"ask": text, "screen": scr, "listener": listener}
        if session: body["session"] = session
        return server.handle("POST", "/ask", body, self.st)[1]
    def step(self, session, scr):
        return server.handle("POST", "/step", {"session": session, "screen": scr}, self.st)[1]
    def start_wifi(self):
        r = self.ask("wifi chalu karo", load(ON_LIST)); self.assertTrue(r["session"]); return r["session"]

class Talk(Base):
    """D4: a question mid-Task gets a short plain answer, then the Task carries on where it was."""
    def test_question_mid_task_answers_then_resumes_same_session(self):
        s = self.start_wifi()
        self.th.ans = {"kind": "answer", "say": "Wi-Fi घर का इंटरनेट है जो बिना तार के आता है।"}
        r = self.ask("yeh wifi kya hota hai?", load(ON_LIST), session=s)
        self.assertEqual(r["session"], s)
        self.assertEqual(r["step"]["kind"], "resume")
        self.assertTrue(r["say"].startswith("Wi-Fi घर का इंटरनेट है"))
        self.assertTrue(r["say"].endswith(lines.CARRY_ON))
        self.assertEqual(self.th.asked, ["yeh wifi kya hota hai?"])
        self.assertIn(s, self.st.sessions)  # the Task is still alive
    def test_answer_is_cut_to_two_sentences(self):
        s = self.start_wifi()
        self.th.ans = {"kind": "answer", "say": "एक। दो। तीन। चार।"}
        r = self.ask("matlab?", load(ON_LIST), session=s)
        self.assertEqual(r["say"], "एक। दो। " + lines.CARRY_ON)
    def test_thinker_failure_mid_task_still_resumes_honestly(self):
        s = self.start_wifi()
        self.th.ans = RuntimeError("claude down")
        r = self.ask("yeh kya hai", load(ON_LIST), session=s)
        self.assertEqual(r["step"]["kind"], "resume")
        self.assertEqual(r["say"], lines.NO_ANSWER + " " + lines.CARRY_ON)
    def test_ask_naming_the_same_task_mid_task_is_still_a_question(self):
        """"yeh wifi kya hota hai" names the Task too; mid-Task every Ask is a question about it."""
        s = self.start_wifi()
        self.th.ans = {"kind": "answer", "say": "हम वही कर रहे हैं।"}
        r = self.ask("wifi chalu karna hai", load(ON_LIST), session=s)
        self.assertEqual(r["step"]["kind"], "resume"); self.assertEqual(self.th.asked, ["wifi chalu karna hai"])
        self.assertEqual(r["session"], s)
    def test_question_outside_a_task_is_answered_without_a_session(self):
        self.th.ans = {"kind": "answer", "say": "यह बैटरी का निशान है।"}
        r = self.ask("yeh upar kya hai", load("pixel-home"))
        self.assertIsNone(r["session"]); self.assertIsNone(r["step"])
        self.assertEqual(r["say"], "यह बैटरी का निशान है।")
    def test_cannot_gets_the_honest_line_never_the_thinkers_promise(self):
        """D3: the line is ours, not the thinker's, so it can never offer something we do not build."""
        self.th.ans = {"kind": "cannot", "say": "मैं आपके बेटे को फ़ोन लगा देती हूँ!"}
        r = self.ask("mera bill bhar do", load("pixel-home"))
        self.assertEqual(r["say"], lines.CANNOT)
        self.assertNotIn("बेटे", r["say"])
    def test_no_thinker_outside_a_task_keeps_the_gentle_unknown_line(self):
        self.th.ans = None
        r = self.ask("kuch bhi", load("pixel-home"), listener="papa")
        self.assertEqual(r["say"], lines.unknown("papa"))
    def test_lesson_thinker_has_no_answer_method_and_still_works(self):
        from brain import thinkers
        self.st.thinker = thinkers.LessonOnly()
        s = self.ask("wifi", load(ON_LIST))["session"]
        r = self.ask("yeh kya hai", load(ON_LIST), session=s)
        self.assertEqual(r["say"], lines.NO_ANSWER + " " + lines.CARRY_ON)
    def test_unknown_or_finished_session_is_a_fresh_ask(self):
        r = self.ask("wifi", load(ON_LIST), session="gone")
        self.assertEqual(r["task"], "wifi"); self.assertNotEqual(r["session"], "gone")

class Guard(Base):
    """Codex round 1: every /ask branch must stop on a payment screen, before any thinker call or resume."""
    def test_question_mid_task_on_a_payment_screen_stops_and_never_resumes(self):
        s = self.start_wifi()
        self.th.ans = {"kind": "answer", "say": "यह पैसे भेजने का पेज है।"}
        r = self.ask("yeh kya hai", load("phonepe-pay"), session=s)
        self.assertEqual((r["step"]["kind"], r["say"]), ("stop", lines.PAYMENT))
        self.assertEqual(self.th.asked, []); self.assertNotIn(s, self.st.sessions)
    def test_question_outside_a_task_on_a_payment_screen_gets_the_payment_line(self):
        self.th.ans = {"kind": "answer", "say": "UPI PIN डालिए।"}
        r = self.ask("ab kya karu", load("phonepe-pay"))
        self.assertEqual(r["say"], lines.PAYMENT); self.assertEqual(self.th.asked, [])
    def test_answer_to_a_question_on_a_payment_screen_stops(self):
        s, _ = Check.no_internet_until_fix(self)
        sess = self.st.sessions[s]; sess["fix"] = ["router", "router_wait", "end"]; sess["fix_at"] = 0
        self.step(s, with_device(CONNECTED, internet=False))
        r = self.ask("haan", load("phonepe-pay"), session=s)
        self.assertEqual((r["step"]["kind"], r["say"]), ("stop", lines.PAYMENT))

class ThinkerWords(Base):
    """Codex round 2: the thinker's words are spoken to her, so a promise to act or call is never passed on."""
    def test_answer_promising_to_call_or_act_is_replaced(self):
        s = self.start_wifi()
        for bad in ["मैं आपके बेटे को फ़ोन लगा देती हूँ।", "मैं Wi-Fi चालू कर देती हूँ।", "I will call your son."]:
            self.th.ans = {"kind": "answer", "say": bad}
            r = self.ask("kya karu", load(ON_LIST), session=s)
            self.assertEqual(r["say"], lines.NO_ANSWER + " " + lines.CARRY_ON, bad)
    def test_step_line_promising_to_act_or_too_long_uses_the_plain_line(self):
        for bad in ["मैं इसे दबा देती हूँ।", "मैं Wi-Fi चालू कर दूँगी।", "दबाइए " * 30]:
            self.th.step = {"kind": "tap", "node": 4, "say": bad}
            r = self.ask("wifi", load(ON_LIST))
            self.assertEqual(r["step"]["say"], lines.TAP_CIRCLE, bad)
    def test_a_plain_step_line_is_kept(self):
        self.th.step = {"kind": "tap", "node": 4, "say": "\"Sharma Home\" नाम पर दबाइए।"}
        self.assertEqual(self.ask("wifi", load(ON_LIST))["step"]["say"], "\"Sharma Home\" नाम पर दबाइए।")

class Sessions(Base):
    """Codex round 1: abandoned sessions expire and the count is bounded."""
    def test_abandoned_session_expires(self):
        s = self.start_wifi()
        self.t += server.SESSION_TTL + 1
        self.start_wifi()  # any request sweeps
        self.assertNotIn(s, self.st.sessions)
        self.assertEqual(server.handle("POST", "/step", {"session": s, "screen": load(ON_LIST)}, self.st)[0], 404)
    def test_active_session_does_not_expire(self):
        s = self.start_wifi()
        for _ in range(5):
            self.t += server.SESSION_TTL / 2; self.step(s, load(ON_LIST))
        self.assertIn(s, self.st.sessions)
    def test_session_count_is_bounded_oldest_dropped(self):
        first = self.start_wifi()
        for _ in range(server.MAX_SESSIONS + 5):
            self.t += 0.01; self.start_wifi()
        self.assertLessEqual(len(self.st.sessions), server.MAX_SESSIONS)
        self.assertNotIn(first, self.st.sessions)

class Check(Base):
    """D5: done means connected AND internet working, read from the phone."""
    def test_connected_with_internet_is_done(self):
        s = self.start_wifi()
        r = self.step(s, with_device(CONNECTED, internet=True))
        self.assertTrue(r["step"]["done"]); self.assertEqual(r["say"], lines.wifi_done("maa"))
    def test_connected_without_internet_waits_quietly_inside_the_grace(self):
        s = self.start_wifi()
        r = self.step(s, with_device(CONNECTED, internet=False))
        self.assertEqual(r["step"]["kind"], "wait"); self.assertFalse(r["step"]["done"])
        self.assertEqual(r["say"], lines.CHECKING_INTERNET)
        self.t += 5
        r = self.step(s, with_device(CONNECTED, internet=True))
        self.assertTrue(r["step"]["done"])
    def test_old_app_without_internet_field_counts_connected_as_done(self):
        s = self.start_wifi()
        self.assertTrue(self.step(s, load(CONNECTED))["step"]["done"])

    def no_internet_until_fix(self, airplane=False):
        s = self.start_wifi()
        self.step(s, with_device(CONNECTED, internet=False, airplane=airplane))
        self.t += 13
        return s, self.step(s, with_device(CONNECTED, internet=False, airplane=airplane))

    def test_fix_list_in_order_wifi_off_on_then_router_then_honest_end(self):
        s, r = self.no_internet_until_fix()
        # 1. Wi-Fi off: the Circle goes on the switch that is on
        self.assertEqual((r["step"]["kind"], r["step"]["node"]), ("tap", 3))
        self.assertTrue(r["say"].startswith(lines.FIX_WIFI_OFF_ON))
        # she turns it off: 2. on again (the Wi-Fi Task's own Steps)
        r = self.step(s, with_device(OFF, wifiOn=False, wifiConnected=False, internet=False))
        self.assertEqual((r["step"]["kind"], r["step"]["node"]), ("tap", 3))
        r = self.step(s, with_device(ON_LIST, internet=False))
        self.assertEqual(r["step"]["node"], 4)
        # reconnects, still no internet after the grace: 3. router, as a question
        self.step(s, with_device(CONNECTED, internet=False)); self.t += 13
        r = self.step(s, with_device(CONNECTED, internet=False))
        self.assertEqual(r["step"]["kind"], "question"); self.assertEqual(r["say"], lines.FIX_ROUTER)
        # she says it is done; the Helper waits for the router, then gives the honest end
        r = self.ask("ho gaya", with_device(CONNECTED, internet=False), session=s)
        self.assertEqual(r["step"]["kind"], "wait")
        self.t += 91
        r = self.step(s, with_device(CONNECTED, internet=False))
        self.assertEqual(r["step"]["kind"], "stop"); self.assertEqual(r["say"], lines.FIX_GAVE_UP)
        self.assertNotIn(s, self.st.sessions)

    def test_router_restart_that_works_ends_done(self):
        s, _ = self.no_internet_until_fix()
        sess = self.st.sessions[s]; sess["fix"] = ["router", "router_wait", "end"]; sess["fix_at"] = 0; sess.pop("pending", None)
        r = self.step(s, with_device(CONNECTED, internet=False))
        self.assertEqual(r["step"]["kind"], "question")
        self.ask("haan", with_device(CONNECTED, internet=False), session=s)
        self.t += 40
        r = self.step(s, with_device(CONNECTED, internet=True))
        self.assertTrue(r["step"]["done"])

    def test_unclear_answer_repeats_the_question_once_in_plain_words(self):
        s, _ = self.no_internet_until_fix()
        sess = self.st.sessions[s]; sess["fix"] = ["router", "router_wait", "end"]; sess["fix_at"] = 0
        self.step(s, with_device(CONNECTED, internet=False))
        r = self.ask("pata nahi kya", with_device(CONNECTED, internet=False), session=s)
        self.assertEqual(r["step"]["kind"], "question"); self.assertEqual(r["say"], lines.SAY_YES_NO)
        self.assertEqual(self.th.asked, [])  # an answer to the Helper's question never goes to the thinker

    def test_airplane_mode_comes_first_when_it_is_on(self):
        s, r = self.no_internet_until_fix(airplane=True)
        self.assertTrue(r["say"].startswith(lines.FIX_AIRPLANE))
        self.assertEqual(self.st.sessions[s]["fix"][0], "airplane")

    def test_fix_that_brings_internet_back_ends_done_at_any_point(self):
        s, _ = self.no_internet_until_fix()
        r = self.step(s, with_device(CONNECTED, internet=True))
        self.assertTrue(r["step"]["done"])

    def test_wrong_password_asks_one_question_then_goes_back_to_the_network(self):
        s = self.start_wifi()
        scr = with_device(ON_LIST, internet=False)
        scr["nodes"].append({"id": 99, "text": "Incorrect password", "cls": "TextView", "click": False, "bounds": [0, 900, 500, 950]})
        r = self.step(s, scr)
        self.assertEqual(r["step"]["kind"], "question"); self.assertEqual(r["say"], lines.FIX_PASSWORD_Q)
        r = self.ask("nahi", scr, session=s)
        self.assertTrue(r["say"].startswith(lines.FIX_PASSWORD_WHERE))
        self.assertEqual(r["step"]["kind"], "tap")  # back to the Wi-Fi Task's own Circle
        # the error text stays until she tries again, so seeing it again at once is not a second failure
        self.assertEqual(self.step(s, scr)["step"]["kind"], "tap")
        # she opens the password box (error gone), types, and it fails again: the honest end, not an endless loop
        self.step(s, with_device(ON_LIST, internet=False))
        r = self.step(s, scr)
        self.assertEqual(r["step"]["kind"], "stop"); self.assertEqual(r["say"], lines.PASSWORD_GAVE_UP)

    def test_two_unclear_router_answers_mean_not_yet_never_done(self):
        s, _ = self.no_internet_until_fix()
        sess = self.st.sessions[s]; sess["fix"] = ["router", "router_wait", "end"]; sess["fix_at"] = 0
        self.step(s, with_device(CONNECTED, internet=False))
        self.ask("pata nahi", with_device(CONNECTED, internet=False), session=s)
        r = self.ask("pata nahi", with_device(CONNECTED, internet=False), session=s)
        self.assertEqual((r["step"]["kind"], r["say"]), ("question", lines.FIX_ROUTER_LATER))
        self.assertIsNone(sess.get("router_at")); self.assertEqual(sess["fix"][sess["fix_at"]], "router")
        self.assertEqual(sess["pending"], "router")

    def test_a_screen_change_while_the_question_waits_keeps_the_question(self):
        s, _ = self.no_internet_until_fix()
        sess = self.st.sessions[s]; sess["fix"] = ["router", "router_wait", "end"]; sess["fix_at"] = 0
        self.step(s, with_device(CONNECTED, internet=False))
        self.t += 30  # she is at the router; the phone keeps sending screens
        r = self.step(s, with_device(OFF, wifiOn=False, wifiConnected=False, internet=False))
        self.assertEqual((r["step"]["kind"], r["say"]), ("question", lines.FIX_ROUTER))
        self.assertFalse(r["step"]["listen"])  # she answers when she is back, by pressing the Help button

    def test_password_question_stays_up_until_she_answers(self):
        s = self.start_wifi()
        scr = with_device(ON_LIST, internet=False)
        scr["nodes"].append({"id": 99, "text": "Check password and try again", "cls": "TextView", "click": False, "bounds": [0, 900, 500, 950]})
        self.step(s, scr)
        r = self.step(s, with_device(ON_LIST, internet=False))
        self.assertEqual((r["step"]["kind"], r["say"], r["step"]["listen"]), ("question", lines.FIX_PASSWORD_Q, True))

    def test_thinker_saying_wifi_is_off_while_it_is_on_is_not_trusted(self):
        s, _ = self.no_internet_until_fix()
        self.th.step = {"kind": "done", "node": None, "say": "हो गया"}
        r = self.step(s, with_device(CONNECTED, internet=False))
        self.assertEqual((r["step"]["kind"], r["step"]["node"]), ("tap", 3))

    def test_payment_guard_still_wins_during_a_fix(self):
        s, _ = self.no_internet_until_fix()
        r = self.step(s, load("phonepe-pay"))
        self.assertEqual((r["step"]["kind"], r["say"]), ("stop", lines.PAYMENT))

if __name__ == "__main__": unittest.main()
