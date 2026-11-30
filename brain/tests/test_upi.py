"""Build 8: the UPI Task, "send money to a person". Helper points, she presses; Pay is pointed at only after her two
yeses (the name the app shows, then name and amount read back); the PIN pad is never read; done only from the app's
success words after the PIN pad. The Google Pay home screen is a real dump from his Pixel (29 Nov), names replaced."""
import json, tempfile, unittest
from pathlib import Path
from brain import feedback, lines, server, task, upi

FX = Path(__file__).parent / "fixtures"
GPAY = "com.google.android.apps.nbu.paisa.user"

def N(i, text="", click=False, y=0, cls="Button", desc="", h=100):
    return {"id": i, "text": text, "desc": desc, "cls": cls, "viewId": "", "click": click, "bounds": [40, y, 1000, y + h]}
def S(pkg, nodes): return {"package": pkg, "nodes": nodes, "device": {"wifiConnected": True}}

HOME = json.loads((FX / "gpay-home.json").read_text())
LAUNCHER = S("com.google.android.apps.nexuslauncher", [N(1, "", True, 1500, desc="Google Pay"), N(2, "", True, 1300, desc="Photos")])
SEARCH = S(GPAY, [N(1, "", True, 150, "EditText", desc="Search by name or number"), N(2, "", True, 400, desc="Ramesh Kumar"),
                  N(3, "", True, 520, desc="Ramesh Verma"), N(4, "", True, 640, desc="Geeta Sharma")])
SEARCH_EMPTY = S(GPAY, [N(1, "", True, 150, "EditText", desc="Search by name or number"), N(4, "", True, 640, desc="Geeta Sharma")])
PERSON = S(GPAY, [N(1, "", True, 60, desc="Back"), N(2, "Ramesh Kumar", False, 160, "TextView"),
                  N(3, "Banking name: RAMESH KUMAR", False, 230, "TextView"), N(4, "Pay", True, 2000), N(5, "Request", True, 2000)])
AMOUNT_EMPTY = S(GPAY, [N(2, "Paying Ramesh Kumar", False, 160, "TextView"), N(6, "", True, 700, "EditText", desc="Amount"),
                        N(7, "Add note", True, 900), N(8, "", True, 1900, desc="Proceed to pay")])
def AMOUNT(v): return S(GPAY, [N(2, "Paying Ramesh Kumar", False, 160, "TextView"), N(6, f"₹{v}", True, 700, "EditText", desc="Amount"),
                               N(7, "Add note", True, 900), N(8, "", True, 1900, desc="Proceed to pay")])
# Codex round 3: the sheet shows the payee in full; with no name shown Helper never points at Pay (test_review10_codex3)
def SHEET(v): return S(GPAY, [N(1, "Paying Ramesh Kumar", False, 1200, "TextView"), N(2, "Choose account to pay with", False, 1300, "TextView"), N(3, "State Bank of India ••••", True, 1450),
                              N(9, f"Pay ₹{v}", True, 1900)])
PIN = {"package": GPAY, "pin": True, "nodes": [], "device": {}}
PIN_WORDS = S(GPAY, [N(1, "ENTER UPI PIN", False, 300, "TextView")] + [N(10 + i, str(i), True, 1200 + 10 * i) for i in range(10)])
SUCCESS = S(GPAY, [N(1, "₹100", False, 400, "TextView"), N(2, "Paid to Ramesh Kumar", False, 500, "TextView"), N(3, "Done", True, 1900)])
FAIL = S(GPAY, [N(1, "Payment failed", False, 400, "TextView"), N(2, "₹100", False, 450, "TextView"), N(4, "Payment to Ramesh Kumar", False, 500, "TextView"), N(3, "Try again", True, 1900)])   # 117(a): her payee and amount

class Words(unittest.TestCase):
    def test_upi_asks(self):
        for a in ["रमेश को 100 रुपये भेजने हैं", "paise bhejne hain", "Ramesh ko sau rupaye bhejo", "google pay kaise karte hain",
                  "phonepe se paise bhejna hai"]:
            self.assertEqual(task.task_from_ask(a), "upi", a)
        self.assertEqual(task.task_from_ask("Rahul ko photo bhejni hai"), "photo")
    def test_amounts(self):
        cases = {"रमेश को 100 रुपये भेजने हैं": 100, "Ramesh ko sau rupaye": 100, "दो सौ रुपये": 200, "पाँच सौ": 500,
                 "१०० रुपये": 100, "1,000 bhejo": 1000, "ek rupaya": 1, "paise bhejne hain": None, "do hazaar": 2000}
        for a, v in cases.items():
            self.assertEqual(upi.amount(a), v, a)
    def test_names_match_across_scripts(self):
        self.assertTrue(upi.name_matches("रमेश", "Ramesh Kumar"))
        self.assertTrue(upi.name_matches("Ramesh", "RAMESH KUMAR"))
        self.assertTrue(upi.name_matches("गीता", "Geeta Sharma"))
        self.assertFalse(upi.name_matches("रमेश", "Suresh Patil"))
        self.assertFalse(upi.name_matches("रमेश", "Mohan Lal"))
        self.assertEqual(upi.latin("रमेश"), "ramesh")
        self.assertEqual(upi.first_name("रमेश जी"), "रमेश")

class Base(unittest.TestCase):
    def setUp(self):
        self._today = upi.today; upi.today = lambda: "29 nov"
        self.addCleanup(setattr, upi, "today", self._today)
        # Round 8 (decision 116): a receipt's year is compared with this year; the tests' calendar is fixed at 2026.
        if hasattr(upi, "this_year"):
            self._year = upi.this_year; upi.this_year = lambda: 2026
            self.addCleanup(setattr, upi, "this_year", self._year)
        self.tmp = Path(tempfile.mkdtemp())
        # Round 5 (F8): the thinker RECORDS its Step calls; a raise here was swallowed by the stepper and could never fail.
        steps = self.thinker_steps = []
        class Th:
            name = "fake"
            def next_step(self, *a, **k): steps.append(a); return None
            def answer(self, *a, **k): return None
        self.st = server.State(thinker=Th(), cap_path=self.tmp / "cap.json")
        self.st.feedback = feedback.Log(self.tmp / "f.jsonl")
        self.addCleanup(lambda: self.assertEqual(steps, [], "the UPI Task never asks the thinker for a Step"))
    def ask(self, text, scr, session=None, listener="maa"):
        body = {"ask": text, "screen": scr, "listener": listener}
        if session: body["session"] = session
        return server.handle("POST", "/ask", body, self.st)[1]
    def step(self, sid, scr):
        return server.handle("POST", "/step", {"session": sid, "screen": scr}, self.st)[1]
    def start(self, text="रमेश को 100 रुपये भेजने हैं", scr=LAUNCHER):
        r = self.ask(text, scr)
        self.assertEqual(r["task"], "upi")
        return r

def is_pay(step, scr):
    """Does this Step point at a button that moves money on?"""
    if step.get("kind") != "tap":
        return False
    n = next((x for x in scr["nodes"] if x["id"] == step["node"]), None)
    t = ((n or {}).get("text", "") + " " + (n or {}).get("desc", "")).lower()
    return n is not None and ("pay" in t and "pay anyone" not in t or "proceed" in t)

class Flow(Base):
    def test_whole_flow_points_at_pay_only_after_both_yeses(self):
        r = self.start()
        sid = r["session"]
        self.assertEqual(r["step"]["kind"], "tap"); self.assertEqual(r["step"]["node"], 1)   # the Google Pay icon
        self.assertIn("Google Pay", r["step"]["say"])
        s = self.step(sid, HOME)["step"]
        self.assertEqual(s["node"], 24)   # Ramesh Kumar, straight from the people on the home screen
        s = self.step(sid, PERSON)["step"]
        self.assertEqual(s["kind"], "question"); self.assertIn("Ramesh Kumar", s["say"])
        self.assertFalse(is_pay(s, PERSON))
        a = self.ask("हाँ", PERSON, session=sid)
        # the read-back of name and amount, still on the person's page (Google Pay hides the amount screen)
        self.assertEqual(a["step"]["kind"], "question"); self.assertIn("100 रुपये", a["say"]); self.assertIn("Ramesh Kumar", a["say"])
        self.assertFalse(is_pay(a["step"], PERSON))
        a = self.ask("haan", PERSON, session=sid)
        # build 9: Google Pay blocks payments while Helper is on, so Helper points at Pay and asks to be paused first
        self.assertEqual((a["step"]["kind"], a["step"]["node"]), ("pause", 4))
        self.assertIn("दोनों आवाज़ के button", a["say"]); self.assertIn("100 लिखिए", a["say"])
        # Main, after round 8 (replaces this test's old "tap 6", "tap 8", "tap 9" and the PIN line): after the pause Step
        # Google Pay's visible amount box, amount screen, sheet and PIN pad get only the looking line, on /step too.
        # The pre-pause flow to Pay: test_review9_codex2.Payee; to the PIN line: NeverPay.walk_to_amount_before_pause.
        s = self.step(sid, AMOUNT_EMPTY)["step"]
        self.assertEqual((s["kind"], s["node"], s["say"]), ("wait", None, lines.UPI_LOOKING))
        s = self.step(sid, AMOUNT(100))["step"]
        self.assertEqual((s["kind"], s["node"], s["say"]), ("wait", None, lines.UPI_LOOKING))
        s = self.step(sid, SHEET(100))["step"]
        self.assertEqual((s["kind"], s["node"], s["say"]), ("wait", None, lines.UPI_LOOKING))
        s = self.step(sid, PIN)["step"]
        self.assertEqual((s["kind"], s["say"], s["bounds"]), ("wait", lines.UPI_LOOKING, None))
        self.assertNotIn("pin_for", self.st.sessions[sid]["goal"])
        r = self.step(sid, SUCCESS)
        # Round 6, decision 109(b) replaces "done" here: on Google Pay only decision 87's anchored proof after the pause
        # counts, never its success screen. The same flow reaching done on another app: test_review13_round6.
        self.assertEqual((r["step"]["kind"], r["say"], r["step"]["done"]), ("wait", lines.UPI_LOOKING, False))
        self.assertIn(sid, self.st.sessions)

    def test_app_not_on_the_home_screen_opens_all_apps(self):
        r = self.start(scr=S("com.google.android.apps.nexuslauncher", [N(1, "", True, 1300, desc="Photos")]))
        self.assertEqual((r["step"]["kind"], r["step"]["say"]), ("scroll", lines.UPI_ALL_APPS))
        r = self.start(scr=S("com.android.settings", [N(1, "Wi-Fi", True, 300)]))
        self.assertEqual(r["step"]["kind"], "home")

    def test_no_name_asks_who_then_how_much(self):
        r = self.start("paise bhejne hain", HOME)
        self.assertEqual((r["step"]["kind"], r["step"]["say"]), ("question", lines.UPI_WHO_Q))
        r = self.ask("रमेश", HOME, session=r["session"])
        self.assertEqual(r["step"]["say"], lines.UPI_AMOUNT_Q)
        r = self.ask("सौ रुपये", HOME, session=r["session"])
        self.assertEqual((r["step"]["kind"], r["step"]["node"]), ("tap", 24))

    def test_search_when_the_person_is_not_on_screen(self):
        r = self.start("गीता को 50 रुपये भेजने हैं", HOME)
        self.assertEqual(r["step"]["node"], 25)   # Geeta Sharma is among the people on the home screen
        r2 = self.start("मोहन जी को 50 रुपये भेजने हैं", HOME)
        self.assertEqual(r2["step"]["node"], 26)
        r3 = self.start("सुनील को 50 रुपये भेजने हैं", HOME)
        self.assertEqual(r3["step"]["node"], 9)   # not there: "Pay anyone on UPI..." search
        s = self.step(r3["session"], SEARCH_EMPTY)["step"]
        self.assertEqual(s["node"], 1); self.assertIn("sunil", s["say"])   # type the name in English letters

    def test_a_different_bank_name_is_read_out_too(self):
        r = self.start(scr=HOME)
        p = json.loads(json.dumps(PERSON)); p["nodes"][2]["text"] = "Banking name: RAMESH K SINGH"
        s = self.step(r["session"], p)["step"]
        self.assertIn("RAMESH K SINGH", s["say"])

    def test_two_people_with_her_name_is_her_choice(self):
        r = self.start("रमेश को 100 रुपये भेजने हैं", HOME)
        s = self.step(r["session"], SEARCH)["step"]
        self.assertEqual(s["say"], lines.UPI_TWO_NAMES); self.assertTrue(s.get("pick"))

class NeverPay(Base):
    def walk_to_amount(self):
        r = self.start(scr=HOME)
        sid = r["session"]
        self.step(sid, PERSON); self.ask("हाँ", PERSON, session=sid); self.ask("हाँ", PERSON, session=sid)
        return sid
    def walk_to_amount_before_pause(self):
        """Both yeses with no pause Step given: the name yes on the person page, the read-back answered on the amount
        screen. Main, after round 8: once the pause Step is given, Google Pay's visible amount box and PIN pad get only
        the looking line, so the tests of those screens' own rules walk this way."""
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, PERSON); self.ask("हाँ", PERSON, session=sid)
        self.step(sid, AMOUNT(100)); self.ask("हाँ", AMOUNT(100), session=sid)
        self.assertNotIn("paused", self.st.sessions[sid]["goal"])
        return sid
    def walk_to_readback(self):
        """Name said yes; the read-back of name and amount is being asked on the person's page."""
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, PERSON); a = self.ask("हाँ", PERSON, session=sid)
        self.assertEqual(a["step"]["kind"], "question")
        return sid
    def test_no_on_the_name_goes_back_never_pay(self):
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, PERSON)
        a = self.ask("नहीं", PERSON, session=sid)
        self.assertEqual((a["step"]["kind"], a["step"]["say"]), ("back", lines.UPI_NOT_THEM))
    def test_no_on_the_read_back_stops(self):
        sid = self.walk_to_readback()
        a = self.ask("nahi", PERSON, session=sid)
        self.assertEqual((a["step"]["kind"], a["say"]), ("stop", lines.UPI_STOPPED))
        self.assertNotIn(sid, self.st.sessions)
    def test_wrong_amount_on_screen_is_never_paid(self):
        sid = self.walk_to_amount_before_pause()
        s = self.step(sid, AMOUNT(1000))["step"]
        self.assertEqual((s["kind"], s["node"]), ("tap", 6)); self.assertIn("1000", s["say"])
        self.assertFalse(is_pay(s, AMOUNT(1000)))
    def test_amount_changed_after_yes_asks_again(self):
        sid = self.walk_to_amount()
        self.step(sid, AMOUNT(100)); self.ask("haan", AMOUNT(100), session=sid)
        s = self.step(sid, SHEET(1000))["step"]   # the sheet now says ₹1000
        self.assertFalse(is_pay(s, SHEET(1000)))
    def test_no_read_back_no_pay_even_on_the_sheet(self):
        sid = self.walk_to_readback()
        self.st.sessions[sid]["pending"] = None   # she never answered; another way onto the sheet
        s = self.step(sid, SHEET(100))["step"]
        self.assertEqual(s["kind"], "question")
        self.assertFalse(is_pay(s, SHEET(100)))
    def test_unclear_answer_asks_again_and_never_pays(self):
        sid = self.walk_to_readback()
        a = self.ask("पता नहीं", PERSON, session=sid)
        self.assertEqual(a["step"]["say"], lines.SAY_YES_NO)
        self.assertFalse(is_pay(a["step"], PERSON))
    def test_another_person_page_cancels_the_name_yes(self):
        sid = self.walk_to_amount()
        other = S(GPAY, [N(2, "Ramesh Verma", False, 160, "TextView"), N(4, "Pay", True, 2000)])
        s = self.step(sid, other)["step"]
        self.assertEqual(s["kind"], "question"); self.assertIn("Ramesh Verma", s["say"])
    def test_pin_pad_words_also_count_as_pin(self):
        sid = self.walk_to_amount_before_pause()
        s = self.step(sid, PIN_WORDS)["step"]
        self.assertEqual((s["kind"], s["bounds"]), ("shy", None))
    def test_hidden_google_pay_screens_get_words_not_circles(self):
        sid = self.walk_to_amount()
        blind = {"package": GPAY, "blind": True, "nodes": [], "device": {}, "resumed": True}
        s = self.step(sid, blind)["step"]
        # after the pause step and Helper switched on again: whatever this hidden screen is, Helper sends her to the person's page to look
        self.assertEqual((s["kind"], s["bounds"]), ("wait", None))
        self.assertIn("नहीं देख सकती", s["say"]); self.assertIn("Ramesh Kumar के पेज", s["say"])
        back = S(GPAY, [N(2, "Ramesh Kumar", False, 160, "TextView"), N(4, "Pay", True, 2000),
                        N(9, "", True, 1500, desc="Payment to Ramesh\n₹100\nPaid • 29 Nov")])
        r = self.step(sid, back)
        self.assertEqual(r["step"]["kind"], "done"); self.assertIn("100 रुपये चले गए", r["say"])
    def test_hidden_screen_before_the_read_back_says_so_and_points_at_nothing(self):
        r = self.start(scr=HOME)
        s = self.step(r["session"], {"package": GPAY, "blind": True, "nodes": [], "device": {}})["step"]
        self.assertEqual((s["kind"], s["say"], s["bounds"]), ("wait", lines.UPI_BLIND_EARLY, None))
    def test_an_old_paid_bubble_is_not_done(self):
        sid = self.walk_to_amount()   # no hidden screen seen yet
        old = S(GPAY, [N(2, "Ramesh Kumar", False, 160, "TextView"), N(4, "Pay", True, 2000),
                       N(9, "", True, 1500, desc="Payment to Ramesh\n₹100\nPaid • 9 Nov")])
        self.assertNotEqual(self.step(sid, old)["step"]["kind"], "done")
    def test_a_bare_number_pad_counts_as_pin(self):
        sid = self.walk_to_amount_before_pause()
        pad = S(GPAY, [N(10 + i, str(i), True, 1200 + 10 * i) for i in range(10)])   # no words, only the digits
        s = self.step(sid, pad)["step"]
        self.assertEqual((s["kind"], s["bounds"]), ("shy", None))
    def test_success_words_before_the_pin_are_not_done(self):
        r = self.start(scr=HOME)
        s = self.step(r["session"], SUCCESS)["step"]   # an old "Paid to" receipt she opened
        self.assertNotEqual(s["kind"], "done")
    def test_failed_after_pin_is_honest(self):
        sid = self.walk_to_amount()
        self.step(sid, PIN)
        r = self.step(sid, FAIL)
        self.assertEqual((r["step"]["kind"], r["say"]), ("stop", lines.UPI_FAILED))
    def test_other_tasks_still_stop_on_a_payment_screen(self):
        r = self.ask("wifi chalu karo", SHEET(100))
        self.assertEqual(r["say"], lines.PAYMENT)
    def test_upi_task_in_a_bank_app_still_stops(self):
        bank = S("com.snapwork.hdfc", [N(1, "Pay ₹100", True, 1900), N(2, "Enter UPI PIN", False, 300)])
        r = self.ask("रमेश को 100 रुपये भेजने हैं", bank)
        self.assertEqual(r["say"], lines.PAYMENT)
    def test_papa_form(self):
        r = self.ask("रमेश को 100 रुपये भेजने हैं", HOME, listener="papa"); sid = r["session"]
        self.step(sid, PERSON); self.ask("हाँ", PERSON, session=sid, listener="papa")
        s = self.step(sid, AMOUNT(100))["step"]
        self.assertIn("भेज रहे हैं", s["say"])

if __name__ == "__main__":
    unittest.main()
