"""Review round 5 (30 Nov, two subagent reviewers), Brain side. Decisions 104 and 106.
F1/F2: one boundary for what the model may see. A private screen (money: payment words, a UPI app, the phone's
"moneyApp" mark; ID: DigiLocker or the phone's "idApp" mark) never reaches the model on any path, never gets a Live
Step outside its own Task, and is never saved by DUMP_DIR.
F4/F6: an amount screen is known by its shape, not by a readable amount; an amount that cannot be read, or reads
different on a bank sheet, never gets a Pay pointer; amounts match with commas."""
import json, os, tempfile, unittest
from pathlib import Path
from unittest import mock
from brain import feedback, lines, screen, server, stepper, upi

DL = "com.digilocker.android"
GPAY = "com.google.android.apps.nbu.paisa.user"
PP = "com.phonepe.app"
CHROME = "com.android.chrome"
OFF = {"wifiOn": False, "wifiConnected": False}

def N(i, text="", click=False, y=0, cls="TextView", desc=""):
    return {"id": i, "text": text, "desc": desc, "cls": cls, "viewId": "", "click": click, "bounds": [40, y, 1000, y + 100]}
def S(pkg, nodes, device=None, **kw):
    return {"package": pkg, "nodes": nodes, "device": dict(device or {"wifiConnected": True}), **kw}

DL_HOME = S(DL, [N(1, "Welcome, Sunita Devi", False, 290), N(2, "Issued Documents", True, 600, "Button"),
                 N(3, "Wi-Fi", True, 800, "Button")], OFF)
ID_MARKED = S(CHROME, [N(1, "Welcome, Sunita Devi", False, 290), N(3, "Wi-Fi", True, 800, "Button")], OFF, idApp=True)
GPAY_PERSON = S(GPAY, [N(1, "", True, 60, "ImageView", desc="Back"), N(2, "Ramesh Kumar", False, 160),
                       N(4, "Pay", True, 2000, "Button")], OFF)
MONEY_MARKED = S(CHROME, [N(2, "Ramesh Kumar", False, 160), N(4, "Pay", True, 2000, "Button"), N(3, "Wi-Fi", True, 800, "Button")],
                 OFF, moneyApp=True)
PLAIN = S("com.android.settings", [N(1, "Network & internet", True, 400, "Button"), N(3, "Wi-Fi", True, 800, "Button")], OFF)
PRIVATE = {"digilocker": DL_HOME, "idApp": ID_MARKED, "gpay": GPAY_PERSON, "moneyApp": MONEY_MARKED}

class Recorder:
    """F8: a thinker that RECORDS every call (it never raises, so nothing can swallow it). Tests assert on `calls`."""
    name = "fake"
    def __init__(self):
        self.calls = []
    def next_step(self, task_id, ask, compact, history, listener="maa"):
        self.calls.append(("next_step", compact))
        return {"kind": "tap", "node": 4 if "Pay" in compact else 3, "say": "यह बटन दबाइए।"}
    def answer(self, question, task_id, compact, listener="maa"):
        self.calls.append(("answer", compact))
        return {"kind": "answer", "say": "यह बटन है।", "node": 4}

class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.th = Recorder()
        self.st = server.State(thinker=self.th, cap_path=self.tmp / "cap.json")
        self.st.feedback = feedback.Log(self.tmp / "f.jsonl")
        self.st.log = self.tmp / "steps.jsonl"
        self._today = upi.today; upi.today = lambda: "29 nov"
        self.addCleanup(setattr, upi, "today", self._today)
    def ask(self, text, scr, session=None):
        body = {"ask": text, "screen": scr, "listener": "maa"}
        if session: body["session"] = session
        return server.handle("POST", "/ask", body, self.st)[1]
    def step(self, sid, scr):
        return server.handle("POST", "/step", {"session": sid, "screen": scr}, self.st)[1]
    def leaked(self):
        """Every model call that carried a private screen's words."""
        return [c for c in self.th.calls if any(w in c[1] for w in ("Sunita", "Ramesh", DL, GPAY))]

class F1StepPathNeverReachesTheModel(Base):
    def test_wifi_task_on_digilocker_home(self):
        r = self.ask("wifi chalu karo", DL_HOME)
        self.assertEqual(r["task"], "wifi")
        self.assertEqual(self.th.calls, [])
        self.assertNotEqual(r["step"]["source"], "live")
        self.assertEqual((r["step"]["kind"], r["step"]["say"]), ("home", lines.ID_HOME))   # decision 108(b)
    def test_wifi_task_on_an_idapp_marked_screen_gets_the_id_line_never_the_lesson(self):
        # Was "...gets_the_fixed_lesson_only" (decision 104); decision 108(b) replaced the Fixed lesson with one line.
        r = self.ask("wifi chalu karo", ID_MARKED)
        self.assertEqual(self.th.calls, [])
        self.assertEqual((r["step"]["kind"], r["step"]["say"], r["step"]["source"]), ("home", lines.ID_HOME, "guard"))
    def test_wifi_task_on_a_google_pay_person_page_is_the_payment_stop(self):
        r = self.ask("wifi chalu karo", GPAY_PERSON)
        self.assertEqual(self.th.calls, [])
        self.assertEqual((r["step"]["kind"], r["step"]["say"]), ("stop", lines.PAYMENT))
        self.assertNotEqual(r["step"].get("node"), 4)
    def test_wifi_task_on_a_moneyapp_marked_screen_is_the_payment_stop(self):
        r = self.ask("wifi chalu karo", MONEY_MARKED)
        self.assertEqual(self.th.calls, [])
        self.assertEqual((r["step"]["kind"], r["step"]["say"]), ("stop", lines.PAYMENT))
    def test_step_after_a_plain_start_onto_each_private_screen(self):
        for k, scr in PRIVATE.items():
            r = self.ask("wifi chalu karo", PLAIN)
            n = len(self.th.calls)
            s = self.step(r["session"], scr)["step"]
            self.assertEqual(self.th.calls[n:], [], k)
            self.assertNotEqual(s["source"], "live", k)
    def test_fix_answer_path_on_digilocker(self):
        r = self.ask("wifi chalu karo", PLAIN); sid = r["session"]
        sess = self.st.sessions[sid]
        sess["pending"], sess["pending_say"], sess["unclear"] = "password", lines.FIX_PASSWORD_Q, 0
        sess["fix"], sess["fix_at"] = ["wifi_off", "wifi_on", "router", "router_wait", "end"], 0
        self.ask("haan", DL_HOME, session=sid)
        self.assertEqual(self.leaked(), [])
    def test_fix_wifi_list_path_on_digilocker(self):
        conn = dict(DL_HOME, device={"wifiOn": True, "wifiConnected": True, "internet": False})
        r = self.ask("wifi chalu karo", dict(PLAIN, device=conn["device"])); sid = r["session"]
        self.st.sessions[sid]["connected_since"] = -1000   # past the grace: the fix list runs ("wifi_off" is a Live Step)
        self.step(sid, conn)
        self.assertEqual(self.leaked(), [])
    def test_a_question_pending_on_a_money_screen_is_still_the_payment_stop(self):
        # Mutation F1-d survived without this: a Task waiting on her answer never reaches the stepper's own stop.
        for k in ("gpay", "moneyApp"):
            r = self.ask("wifi chalu karo", PLAIN); sid = r["session"]
            sess = self.st.sessions[sid]
            sess["pending"], sess["pending_say"], sess["unclear"] = "router", lines.FIX_ROUTER, 0
            s = self.step(sid, PRIVATE[k])["step"]
            self.assertEqual((s["kind"], s["say"]), ("stop", lines.PAYMENT), k)
            r = self.ask("photo bhejni hai", PLAIN); sid = r["session"]   # waiting for a name
            s = self.step(sid, PRIVATE[k])["step"]
            self.assertEqual((s["kind"], s["say"]), ("stop", lines.PAYMENT), k)
        self.assertEqual(self.leaked(), [])
    def test_who_answer_path_on_digilocker(self):
        # Decision 108(b) (round 5b): started on DigiLocker, the Task is sent Home before the name is asked.
        r = self.ask("photo bhejni hai", DL_HOME); sid = r["session"]
        self.assertEqual((r["step"]["kind"], r["step"]["say"]), ("home", lines.ID_HOME))
        r = self.ask("Rahul", DL_HOME, session=sid)
        self.assertEqual((r["step"]["kind"], r["step"]["say"]), ("home", lines.ID_HOME))
        self.assertEqual(self.leaked(), [])
        r = self.step(sid, PLAIN)   # Home again: now the name is asked
        self.assertEqual((r["step"]["kind"], r["step"]["say"]), ("question", lines.WHO_Q))

class F1TheBoundaryItself(Base):
    """The guard sits where every thinker call passes, not in a caller."""
    def test_state_thinker_refuses_every_private_screen(self):
        for k, scr in PRIVATE.items():
            self.assertIsNone(self.st.thinker.next_step("wifi", "", scr, [], "maa"), k)
        self.assertEqual(self.th.calls, [])
        self.assertIsNotNone(self.st.thinker.next_step("wifi", "", PLAIN, [], "maa"))
        self.assertEqual(len(self.th.calls), 1)
        self.assertIn("Network & internet", self.th.calls[0][1])
    def test_answers_on_a_private_screen_are_blind_and_point_at_nothing(self):
        for k, scr in PRIVATE.items():
            a = self.st.thinker.answer("ye kya hai?", None, scr, "maa")
            self.assertIsNone(a.get("node"), k)
        self.assertEqual([c[1] for c in self.th.calls], [""] * len(PRIVATE))
    def test_a_thinker_set_later_is_guarded_too(self):
        th2 = Recorder(); self.st.thinker = th2
        self.assertIsNone(self.st.thinker.next_step("wifi", "", DL_HOME, [], "maa"))
        self.assertEqual(th2.calls, [])
    def test_no_other_call_reaches_the_model(self):
        class Odd(Recorder):
            def raw(self, compact): self.calls.append(("raw", compact))
        self.st.thinker = Odd()
        with self.assertRaises(AttributeError):
            self.st.thinker.raw(screen.compact(DL_HOME))
    def test_stepper_guards_a_raw_thinker(self):
        th = Recorder()
        for k, scr in PRIVATE.items():
            stepper.next_step("wifi", "", scr, [], th)
        self.assertEqual(th.calls, [])
    def test_the_stepper_itself_stops_on_every_money_screen(self):
        # Mutation F1-f survived without this: the stepper's own payment stop read words only.
        for k in ("gpay", "moneyApp"):
            s = stepper.next_step("wifi", "", PRIVATE[k], [], Recorder())
            self.assertEqual((s["kind"], s["say"], s["source"]), ("stop", lines.PAYMENT, "guard"), k)

class F2TalkAndDump(Base):
    def test_question_on_an_idapp_marked_chrome_screen_is_blind(self):
        a = self.ask("ye kya likha hai?", ID_MARKED)
        self.assertEqual([c[1] for c in self.th.calls], [""])
        self.assertNotIn("point", a)
    def test_question_on_a_moneyapp_marked_screen_is_blind(self):
        a = self.ask("ye kya likha hai?", MONEY_MARKED)
        self.assertEqual([c[1] for c in self.th.calls], [""])
        self.assertNotIn("point", a)
    def test_is_money_reads_the_phone_mark(self):
        self.assertTrue(screen.is_money(MONEY_MARKED))
        self.assertFalse(screen.is_money(dict(MONEY_MARKED, moneyApp=False, nodes=[N(3, "Wi-Fi", True, 800)])))
    def test_scam_check_on_a_moneyapp_screen_is_the_payment_stop(self):
        r = self.ask("यह मैसेज असली है?", dict(MONEY_MARKED, nodes=[N(2, "Your KYC is pending, account blocked today", False, 600)]))
        self.assertEqual(r["say"], lines.PAYMENT)
    def test_dump_dir_never_saves_a_private_screen(self):
        d = self.tmp / "dumps"
        with mock.patch.dict(os.environ, {"DUMP_DIR": str(d)}):
            for k, scr in PRIVATE.items():
                r = self.ask("wifi chalu karo", PLAIN)
                before = set(d.glob("*.json")) if d.exists() else set()
                self.step(r["session"], scr)
                after = set(d.glob("*.json")) if d.exists() else set()
                self.assertEqual(after - before, set(), k)
            r = self.ask("wifi chalu karo", PLAIN)   # control: a plain screen is kept
            before = set(d.glob("*.json"))
            self.step(r["session"], PLAIN)
            self.assertEqual(len(set(d.glob("*.json")) - before), 1)

def is_pay(step, scr):
    if step.get("kind") not in ("tap", "pause"):
        return False
    n = next((x for x in scr["nodes"] if x["id"] == step.get("node")), None)
    t = screen.norm((n or {}).get("text") or (n or {}).get("desc") or "")
    return n is not None and (t.startswith("pay") or t.startswith("proceed") or t.startswith("send"))

PP_PERSON = S(PP, [N(1, "", True, 60, "ImageView", desc="Back"), N(2, "Ramesh Kumar", False, 160), N(4, "Pay", True, 2000, "Button")])
def PP_AMOUNT(box, cls="EditText", head="Ramesh Kumar", desc=""):
    return S(PP, [N(2, head, False, 160), N(6, box, True, 700, cls, desc=desc), N(4, "Pay", True, 2000, "Button")])
def PP_SHEET(fig):
    return S(PP, [N(1, "Paying Ramesh Kumar", False, 1200), N(3, "State Bank of India ••••", True, 1450, "Button"),
                  N(9, f"Pay {fig}", True, 1900, "Button")])

class F4AmountScreenByShape(Base):
    def confirmed(self, ask="ramesh ko 500 rupaye bhejo"):
        r = self.ask(ask, PP_PERSON); sid = r["session"]
        self.assertEqual(r["task"], "upi"); self.assertEqual(r["step"]["kind"], "question")
        a = self.ask("haan", PP_PERSON, session=sid); self.assertEqual(a["step"]["kind"], "question")
        a = self.ask("haan", PP_PERSON, session=sid)
        self.assertTrue(is_pay(a["step"], PP_PERSON))   # both yeses: Pay on the person's page
        return sid
    def test_masked_amount_box_is_a_stop_never_pay(self):
        sid = self.confirmed()
        scr = PP_AMOUNT("₹••••")
        s = self.step(sid, scr)["step"]
        self.assertEqual((s["kind"], s["say"]), ("stop", lines.UPI_AMOUNT_UNCHECKED))
        self.assertFalse(is_pay(s, scr))
    def test_every_unreadable_amount_is_a_stop(self):
        # A box (EditText) is an amount box by its shape; a TextView counts when it is a ₹ field (a bare "1 000" TextView
        # is not known as an amount: the cost is in the round 5 report).
        cases = [(b, c) for b in ["Rs 500", "₹500.50", "1 000", "₹1 000", "₹ ••••", "500.50", "5,00"] for c in ("EditText",)]
        cases += [(b, "TextView") for b in ["Rs 500", "₹500.50", "₹1 000", "₹ ••••", "₹5,00"]]
        for box, cls in cases:
            if True:
                sid = self.confirmed()
                scr = PP_AMOUNT(box, cls)
                s = self.step(sid, scr)["step"]
                self.assertEqual((s["kind"], s["say"]), ("stop", lines.UPI_AMOUNT_UNCHECKED), (box, cls))
    def test_sheet_with_a_masked_or_unreadable_amount_is_a_stop(self):
        for fig in ["₹••••", "₹500.50", "₹ 1 000", "Rs 500"]:
            sid = self.confirmed()
            scr = PP_SHEET(fig)
            s = self.step(sid, scr)["step"]
            self.assertEqual((s["kind"], s["say"]), ("stop", lines.UPI_AMOUNT_UNCHECKED), fig)
    def test_sheet_with_a_different_amount_is_a_stop(self):
        sid = self.confirmed()
        s = self.step(sid, PP_SHEET("₹5,000"))["step"]
        self.assertEqual((s["kind"], s["say"]), ("stop", lines.UPI_AMOUNT_UNCHECKED))
    def test_sheet_with_one_rupee_and_more_digits_after_a_space_is_not_one_rupee(self):
        sid = self.confirmed("ramesh ko 1 rupaye bhejo")
        scr = PP_SHEET("₹1 000")
        s = self.step(sid, scr)["step"]
        self.assertFalse(is_pay(s, scr))
    def test_empty_amount_box_points_at_the_box_never_pay(self):
        sid = self.confirmed()
        for scr in [PP_AMOUNT("", desc="Amount"), PP_AMOUNT("", desc="₹"), PP_AMOUNT("₹0", desc="Amount"), PP_AMOUNT("Enter amount")]:
            s = self.step(sid, scr)["step"]
            self.assertFalse(is_pay(s, scr), scr["nodes"])
            self.assertEqual((s["kind"], s["node"]), ("tap", 6), scr["nodes"])
    def test_a_person_page_with_an_empty_message_box_is_still_the_person_page(self):
        sid = self.confirmed()   # its last Step was Pay on the plain person page; a message box does not change that
        scr = S(PP, PP_PERSON["nodes"] + [N(7, "", True, 1800, "EditText", desc="Message")])
        s = self.step(sid, scr)["step"]
        self.assertTrue(is_pay(s, scr))
    def test_readable_amount_still_reaches_pay(self):
        sid = self.confirmed()
        for scr in [PP_AMOUNT("₹500", head="Paying Ramesh Kumar"), PP_SHEET("₹500")]:
            s = self.step(sid, scr)["step"]
            if s["kind"] == "question":
                s = self.ask("haan", scr, session=sid)["step"]
            self.assertTrue(is_pay(s, scr), scr["nodes"])
    def test_thousand_with_a_comma_reaches_pay(self):
        sid = self.confirmed("ramesh ko 1,000 rupaye bhejo")
        scr = PP_SHEET("₹1,000")
        s = self.step(sid, scr)["step"]
        if s["kind"] == "question":
            s = self.ask("haan", scr, session=sid)["step"]
        self.assertTrue(is_pay(s, scr))

class F6AmountsWithCommas(unittest.TestCase):
    def setUp(self):
        self._today = upi.today; upi.today = lambda: "29 nov"
        self.addCleanup(setattr, upi, "today", self._today)
    def test_this_payment_with_western_and_indian_commas(self):
        self.assertTrue(upi._is_this_payment("payment to ramesh kumar ₹1,000 paid • 29 nov", 1000))
        self.assertTrue(upi._is_this_payment("payment to ramesh kumar ₹1,00,000 paid • 29 nov", 100000))
        self.assertTrue(upi._is_this_payment("payment to ramesh kumar ₹10,000 paid • 29 nov", 10000))
        self.assertFalse(upi._is_this_payment("payment to ramesh kumar ₹1,000 paid • 29 nov", 100))
        self.assertFalse(upi._is_this_payment("payment to ramesh kumar ₹10,000 paid • 29 nov", 1000))
        self.assertFalse(upi._is_this_payment("payment to ramesh kumar ₹100.50 paid • 29 nov", 100))
        self.assertTrue(upi._is_this_payment("payment to ramesh kumar ₹100 paid • 29 nov", 100))
    def test_paid_bubble_and_new_payment_with_a_comma(self):
        page = S(GPAY, [N(1, "Payment to Ramesh Kumar ₹500 Paid • 28 Nov", False, 400),
                        N(2, "Payment to Ramesh Kumar ₹1,000 Paid • 29 Nov", False, 600)])
        self.assertTrue(upi._paid_bubble(page, 1000))
        before = ["payment to ramesh kumar ₹500 paid • 28 nov"]
        self.assertTrue(upi.new_payment(before, page, 1000))
    def test_pay_button_and_screen_amount_with_commas(self):
        sheet = PP_SHEET("₹1,000")
        self.assertEqual(upi._pay_button(sheet, 1000)["id"], 9)
        self.assertEqual(upi.screen_amount(sheet), 1000)
        self.assertEqual(upi.screen_amount(PP_SHEET("₹1,00,000")), 100000)
        self.assertIsNone(upi.screen_amount(PP_SHEET("₹500.50")))
        self.assertIsNone(upi.screen_amount(PP_SHEET("₹5,00")))   # not a comma grouping either way: unreadable
        self.assertIsNone(upi._pay_button(PP_SHEET("₹500.50"), 500))
        self.assertIsNone(upi._pay_button(PP_SHEET("₹••••"), 500))

if __name__ == "__main__":
    unittest.main()
