"""Review round 6 (decisions 109 and 111, Brain half). The money Task: nothing before both yeses (no PIN line, no
pointer at a control that pays or sends), and done only from THIS payment (both yeses, a PIN pad after them, and a
success screen showing the confirmed payee's whole name and amount; on Google Pay only decision 87's anchored proof).
The scam check on a screen it cannot read says so, never "no common signs".
Every Step is pinned whole: (kind, say, done, node)."""
import random, re, unittest
from brain import lines, scam, server, upi
from test_upi import Base, N, S, GPAY, HOME, PERSON, PIN

PP = "com.phonepe.app"

def out(s):
    return (s["kind"], s["say"], s["done"], s["node"])

def P(nodes, **kw):
    return {**S(PP, nodes), "moneyApp": True, **kw}

PP_HOME = P([N(1, "", True, 100, "EditText", desc="Search by name or number"), N(2, "", True, 400, desc="Ramesh Kumar"),
             N(3, "", True, 520, desc="Geeta Sharma")])
PP_PERSON = P([N(1, "", True, 60, desc="Back"), N(2, "Ramesh Kumar", False, 160, "TextView"),
               N(3, "Banking name: RAMESH KUMAR", False, 230, "TextView"), N(4, "Pay", True, 2000), N(5, "Request", True, 2000)])
PP_AMOUNT_EMPTY = P([N(2, "Paying Ramesh Kumar", False, 160, "TextView"), N(6, "", True, 700, "EditText", desc="Amount"),
                     N(8, "", True, 1900, desc="Proceed to pay")])
PP_AMOUNT = P([N(2, "Paying Ramesh Kumar", False, 160, "TextView"), N(6, "₹100", True, 700, "EditText", desc="Amount"),
               N(8, "", True, 1900, desc="Proceed to pay")])
PP_SHEET = P([N(1, "Paying Ramesh Kumar", False, 1200, "TextView"), N(3, "State Bank of India ••••", True, 1450),
              N(9, "Pay ₹100", True, 1900)])
PP_PIN = {"package": PP, "pin": True, "nodes": [], "device": {}, "moneyApp": True}
def SUCCESS(amount="₹100", payee="Paid to Ramesh Kumar", extra=()):
    return P([N(1, amount, False, 400, "TextView"), N(2, payee, False, 500, "TextView"), *extra, N(3, "Done", True, 1900)])
PP_SUCCESS = SUCCESS()
# The reviewer's probe 1: an old payment in her history, after a PIN pad that came before any yes.
PP_HISTORY = P([N(1, "History", False, 100, "TextView"), N(2, "Paid to Suresh Sharma", True, 300), N(3, "Successful", False, 360)])
GP_BANK = {**S(GPAY, [N(1, "Bank account", False, 100, "TextView"), N(2, "Change UPI PIN", True, 300)]), "moneyApp": True}
GP_HISTORY = {**S(GPAY, [N(1, "Transaction history", False, 100, "TextView"), N(2, "Paid to Ramesh Kumar", True, 300),
                         N(3, "Completed", False, 360)]), "moneyApp": True}
OTP_LOGIN = P([N(1, "Enter 6-digit OTP", False, 300, "TextView"), N(2, "", True, 500, "EditText")])
CHECK_BALANCE = P([N(1, "Check balance", False, 200, "TextView"), N(2, "ENTER UPI PIN", False, 300, "TextView")])

# The test's own reading of "a control that pays or sends" (decision 109(c)): not the Brain's code.
PAYING = re.compile(r"(pay|send|proceed|भेज|भुगतान|₹|(?<![\wऀ-ॿ])पे(?![\wऀ-ॿ]))", re.I)
def points_at_paying(s, scr):
    if s["kind"] not in ("tap", "pause") or s["node"] is None:
        return False
    n = next((x for x in scr.get("nodes", []) if x["id"] == s["node"]), None)
    if n is None or (n.get("cls") or "").endswith("EditText"):
        return False
    t = f'{n.get("text", "")} {n.get("desc", "")}'.lower()
    if "pay anyone" in t or t.strip() in ("google pay", "phonepe", "pretend pay"):
        return False   # the search entry and the app's own icon move no money
    return bool(PAYING.search(t))

class R6(Base):
    def ask_pp(self, scr=PP_HOME, text="रमेश को 100 रुपये भेजने हैं"):
        r = self.ask(text, scr)
        self.assertEqual(r["task"], "upi")
        return r
    def both_yeses_pp(self):
        sid = self.ask_pp()["session"]
        s = self.step(sid, PP_PERSON)["step"]
        self.assertEqual(out(s), ("question", lines.upi_name_q("Ramesh Kumar"), False, None))
        s = self.ask("हाँ", PP_PERSON, session=sid)["step"]
        self.assertEqual(out(s), ("question", lines.upi_confirm_q("Ramesh Kumar", 100, "maa"), False, None))
        s = self.ask("हाँ", PP_PERSON, session=sid)["step"]
        self.assertEqual(out(s), ("tap", lines.UPI_PRESS_PAY, False, 4))
        return sid

class PinBeforeYeses(R6):
    """109(a): a PIN pad before both yeses is the payment stop; Helper never says "enter your PIN" there (F1, F2)."""
    STOP = ("stop", lines.PAYMENT, False, None)
    def test_pin_pad_before_any_yes_stops_the_task(self):
        for pad in (PP_PIN, CHECK_BALANCE, OTP_LOGIN):
            sid = self.ask_pp()["session"]
            r = self.step(sid, pad)
            self.assertEqual(out(r["step"]), self.STOP, pad)
            self.assertNotIn(sid, self.st.sessions)
    def test_reviewer_probe_1a_phonepe_pin_then_history_is_not_done(self):
        sid = self.ask_pp()["session"]
        self.assertEqual(out(self.step(sid, PP_PIN)["step"]), self.STOP)
        r = self.step(sid, PP_HISTORY)   # the Task has ended: the old Paid line is never "done"
        self.assertEqual(r, {"error": "unknown session"})   # round 7 B9: pinned whole (was a not-equal that could not fail)
    def test_reviewer_probe_1b_google_pay_bank_page_naming_the_pin(self):
        sid = self.ask("रमेश को 500 रुपये भेजो", {**S(GPAY, [N(1, "Pay anyone on UPI", True, 100)]), "moneyApp": True})["session"]
        self.assertEqual(out(self.step(sid, GP_BANK)["step"]), self.STOP)
        self.assertNotIn(sid, self.st.sessions)
    def test_pin_pad_after_only_the_name_yes_stops(self):
        sid = self.ask_pp()["session"]
        self.step(sid, PP_PERSON); self.ask("हाँ", PP_PERSON, session=sid)   # the read-back is now being asked
        self.assertEqual(out(self.step(sid, PP_PIN)["step"]), self.STOP)
    def test_second_yes_said_while_the_pin_pad_is_open_stops(self):
        sid = self.ask_pp()["session"]
        self.step(sid, PP_PERSON); self.ask("हाँ", PP_PERSON, session=sid)
        self.assertEqual(out(self.ask("हाँ", PP_PIN, session=sid)["step"]), self.STOP)   # the pad came before her yes
    def test_pin_pad_after_both_yeses_still_gets_the_pin_line(self):
        sid = self.both_yeses_pp()
        self.assertEqual(out(self.step(sid, PP_PIN)["step"]), ("shy", lines.UPI_PIN, False, None))

class DoneOnlyFromThisPayment(R6):
    """109(b): both yeses, a PIN pad after them, and a success screen with the confirmed whole name and amount."""
    def to_pin(self):
        sid = self.both_yeses_pp()
        self.step(sid, PP_AMOUNT); self.step(sid, PP_SHEET)
        self.assertEqual(out(self.step(sid, PP_PIN)["step"]), ("shy", lines.UPI_PIN, False, None))
        return sid
    def test_whole_phonepe_flow_reaches_done(self):
        sid = self.both_yeses_pp()
        self.assertEqual(out(self.step(sid, PP_AMOUNT_EMPTY)["step"]), ("tap", lines.upi_type_amount(100), False, 6))
        self.assertEqual(out(self.step(sid, PP_AMOUNT)["step"]), ("tap", lines.upi_pay("Proceed to pay", "maa"), False, 8))
        self.assertEqual(out(self.step(sid, PP_SHEET)["step"]), ("tap", lines.upi_pay("Pay ₹100", "maa"), False, 9))
        self.step(sid, PP_PIN)
        r = self.step(sid, PP_SUCCESS)
        self.assertEqual(out(r["step"]), ("done", lines.upi_done("Ramesh Kumar", 100), True, None))
        self.assertIn("feedback", r)   # D12 asks "काम हो गया?" (moved here from test_upi's Google Pay flow)
        self.assertNotIn(sid, self.st.sessions)
    def test_success_words_alone_are_never_done(self):
        bad = {
            "history of another person": PP_HISTORY,
            "first name only": SUCCESS(payee="Paid to Ramesh"),
            "a longer name": SUCCESS(payee="Paid to Ramesh Kumar Sharma"),
            "another amount": SUCCESS(amount="₹1,000"),
            "no amount": SUCCESS(amount="Payment successful"),
            "no name": SUCCESS(payee="Payment successful"),
            "an unreadable amount": SUCCESS(amount="₹••••"),
            "two payees (a list)": SUCCESS(extra=[N(5, "Paid to Ramesh Kumar", False, 700, "TextView")]),
            "a second figure": SUCCESS(extra=[N(5, "₹500", False, 700, "TextView")]),
        }
        for why, scr in bad.items():
            sid = self.to_pin()
            s = self.step(sid, scr)["step"]
            self.assertEqual(out(s), ("wait", lines.UPI_LOOKING, False, None), why)
    def test_no_proof_after_the_pin_never_points_at_pay_again_then_stops(self):
        sid = self.to_pin()
        for _ in range(upi.LOOKS):
            self.assertEqual(out(self.step(sid, PP_PERSON)["step"]), ("wait", lines.UPI_LOOKING, False, None))
        self.assertEqual(out(self.step(sid, PP_SHEET)["step"]), ("stop", lines.UPI_NOT_SEEN, False, None))
        self.assertNotIn(sid, self.st.sessions)
    def test_failed_after_the_pin_is_still_honest(self):
        sid = self.to_pin()
        fail = P([N(1, "Payment failed", False, 400, "TextView"), N(2, "₹100", False, 450, "TextView"), N(4, "Payment to Ramesh Kumar", False, 500, "TextView"), N(3, "Try again", True, 1900)])   # 117(a)
        self.assertEqual(out(self.step(sid, fail)["step"]), ("stop", lines.UPI_FAILED, False, None))
    def test_google_pay_success_screen_is_never_done(self):
        # Google Pay: only decision 87's anchored proof after the pause counts (109(b)).
        sid = self.ask("रमेश को 100 रुपये भेजने हैं", HOME)["session"]
        self.step(sid, PERSON); self.ask("हाँ", PERSON, session=sid)
        s = self.ask("हाँ", PERSON, session=sid)["step"]
        self.assertEqual((s["kind"], s["node"]), ("pause", 4))
        # main, after round 8: after the pause Step a PIN pad with Helper on is the looking line and never counts
        self.assertEqual(out(self.step(sid, PIN)["step"]), ("wait", lines.UPI_LOOKING, False, None))
        for scr in (S(GPAY, [N(1, "₹100", False, 400, "TextView"), N(2, "Paid to Ramesh Kumar", False, 500, "TextView")]), GP_HISTORY):
            self.assertEqual(out(self.step(sid, scr)["step"]), ("wait", lines.UPI_LOOKING, False, None))   # round 7 B9: whole
    def test_google_pay_stay_on_bubble_is_never_done(self):
        # F8: on Google Pay staying on means Google Pay blocked the payment; a today bubble then is an older payment.
        sid = self.ask("रमेश को 100 रुपये भेजने हैं", HOME)["session"]
        self.step(sid, PERSON); self.ask("हाँ", PERSON, session=sid)
        blind = {"package": GPAY, "blind": True, "nodes": [], "device": {}}
        s = self.ask("हाँ", blind, session=sid)["step"]   # her second yes came while a hidden screen was open
        self.assertEqual(out(s), ("blind", lines.upi_blind(100, "maa"), False, None))
        page = S(GPAY, [N(2, "Ramesh Kumar", False, 160, "TextView"), N(3, "Banking name: RAMESH KUMAR", False, 230, "TextView"),
                        N(4, "Pay", True, 2000), N(9, "", True, 1500, desc="Payment to Ramesh\n₹100\nPaid • 29 Nov")])
        s = self.step(sid, page)["step"]
        self.assertEqual(out(s), ("pause", lines.upi_pause(100, "maa"), False, 4))   # decision 89: the pause Step again
    def test_other_app_stay_on_bubble_is_not_done_and_never_points_at_pay_again(self):
        sid = self.ask_pp()["session"]
        self.step(sid, PP_PERSON); self.ask("हाँ", PP_PERSON, session=sid)
        blind = {"package": PP, "blind": True, "nodes": [], "device": {}, "moneyApp": True}
        self.ask("हाँ", blind, session=sid)
        page = P([N(2, "Ramesh Kumar", False, 160, "TextView"), N(4, "Pay", True, 2000),
                  N(9, "", True, 1500, desc="Payment to Ramesh\n₹100\nPaid • 29 Nov")])
        self.assertEqual(out(self.step(sid, page)["step"]), ("wait", lines.UPI_LOOKING, False, None))
    def test_other_app_hidden_screens_then_a_success_screen_without_a_pin_pad_is_not_done(self):
        # 109(b): a PIN pad after both yeses is needed; hidden screens (no PIN pad seen) never stand in for it.
        sid = self.ask_pp()["session"]
        self.step(sid, PP_PERSON); self.ask("हाँ", PP_PERSON, session=sid)
        self.ask("हाँ", {"package": PP, "blind": True, "nodes": [], "device": {}, "moneyApp": True}, session=sid)
        self.assertEqual(out(self.step(sid, PP_SUCCESS)["step"]), ("wait", lines.UPI_LOOKING, False, None))
    def test_a_hidden_screen_after_the_pin_gets_no_words_about_paying(self):
        sid = self.both_yeses_pp()
        self.step(sid, PP_PIN)
        s = self.step(sid, {"package": PP, "blind": True, "nodes": [], "device": {}, "moneyApp": True})["step"]
        self.assertEqual(out(s), ("wait", lines.UPI_LOOKING, False, None))
        self.assertEqual(out(self.step(sid, PP_SUCCESS)["step"]), ("done", lines.upi_done("Ramesh Kumar", 100), True, None))
    def test_pretend_pay_success_still_reaches_done(self):
        pp = "app.eldermode.pretendpay"
        scr = {**PP_SUCCESS, "package": pp}
        sid = self.ask_pp({**PP_HOME, "package": pp})["session"]
        for x in (PP_PERSON, ):
            self.step(sid, {**x, "package": pp}); self.ask("हाँ", {**x, "package": pp}, session=sid); self.ask("हाँ", {**x, "package": pp}, session=sid)
        self.step(sid, {**PP_PIN, "package": pp})
        self.assertEqual(out(self.step(sid, scr)["step"]), ("done", lines.upi_done("Ramesh Kumar", 100), True, None))

class NoPayCircleBeforeYeses(R6):
    """109(c): before both yeses Helper circles the person's own row or name, never a control that pays or sends (F3)."""
    @property
    def CANNOT(self):
        return ("wait", lines.UPI_CANNOT_FIND, False, None)
    def test_reviewer_probe_2_screens_get_no_circle(self):
        for lab in ("Pay Ramesh", "Send to Ramesh Kumar", "Pay again to Ramesh Kumar", "रमेश को भेजें", "Ramesh Kumar ₹500",
                    "रमेश को पे करें"):
            scr = P([N(1, "Recent", False, 100, "TextView"), N(2, lab, True, 1800)])
            r = self.ask("रमेश को 500 रुपये भेजो", scr)
            self.assertEqual(out(r["step"]), self.CANNOT, lab)
    def test_the_persons_own_row_is_circled_beside_a_pay_button(self):
        scr = P([N(1, "", True, 400, desc="Ramesh Kumar"), N(2, "Pay again to Ramesh Kumar", True, 1800)])
        r = self.ask("रमेश को 500 रुपये भेजो", scr)
        self.assertEqual(out(r["step"]), ("tap", '"Ramesh Kumar" को दबाइए।', False, 1))
    def test_two_rows_pick_never_offers_a_pay_button_first(self):
        scr = P([N(2, "Pay Ramesh", True, 300), N(3, "", True, 400, desc="Ramesh Kumar"), N(4, "", True, 520, desc="Ramesh Verma")])
        s = self.ask("रमेश को 500 रुपये भेजो", scr)["step"]
        self.assertEqual(out(s), ("tap", lines.UPI_TWO_NAMES, False, 3)); self.assertTrue(s.get("pick"))
    def test_after_the_name_yes_no_paying_control_is_pointed_at(self):
        # The one boundary: any pointer before both yeses (here the amount-box branch) is refused on a paying control.
        sid = self.ask_pp()["session"]
        self.step(sid, PP_PERSON); self.ask("हाँ", PP_PERSON, session=sid)
        self.st.sessions[sid]["pending"] = None   # she went on without answering the read-back
        scr = P([N(5, "Send amount", True, 700)])
        self.assertEqual(out(self.step(sid, scr)["step"]), ("wait", lines.WAIT, False, None))

class Sequences(R6):
    """Seeded random orders of a fixed set of money-Task screens (PhonePe). In every order: done only with both yeses, a
    PIN pad after them and the matching success screen; no paying circle and no PIN line before both yeses; nothing
    points at paying after a PIN pad."""
    SCREENS = {"home": PP_HOME, "person": PP_PERSON, "amount0": PP_AMOUNT_EMPTY, "amount": PP_AMOUNT, "sheet": PP_SHEET,
               "pin": PP_PIN, "success": PP_SUCCESS, "history": PP_HISTORY, "wrong": SUCCESS(amount="₹1,000"),
               "first": SUCCESS(payee="Paid to Ramesh"), "payrow": P([N(2, "Pay again to Ramesh Kumar", True, 1800)]),
               "balance": CHECK_BALANCE}
    def test_random_orders(self):
        names = sorted(self.SCREENS)
        seen = {"done": 0, "stop": 0, "pin_line": 0}
        for seed in range(400):
            rnd = random.Random(seed)
            order = [rnd.choice(names) for _ in range(rnd.randint(4, 18))]
            name_yes = both = pin_after = False
            r = self.ask("रमेश को 100 रुपये भेजने हैं", self.SCREENS[order[0]])
            sid, s, cur = r["session"], r["step"], order[0]
            rest = order[1:]
            while True:
                scr = self.SCREENS[cur]
                msg = (seed, order, cur, s["kind"], s["say"])
                if not both:
                    self.assertFalse(points_at_paying(s, scr), msg)
                    self.assertNotEqual(s["say"], lines.UPI_PIN, msg)
                    self.assertNotIn("PIN डाल", s["say"], msg)
                if pin_after:
                    self.assertFalse(points_at_paying(s, scr), msg)
                if s["done"]:
                    self.assertTrue(both and pin_after and cur == "success", msg)
                    seen["done"] += 1
                if s["say"] == lines.UPI_PIN:
                    seen["pin_line"] += 1
                if s["done"] or s["kind"] == "stop":
                    seen["stop"] += s["kind"] == "stop"
                    self.assertNotIn(sid, self.st.sessions)
                    break
                if s["kind"] == "question":
                    if "क्या यही हैं" in s["say"]:
                        name_yes = True
                    elif "सही है" in s["say"] and name_yes:
                        both = True
                    s = self.ask("हाँ", scr, session=sid)["step"]; continue
                if not rest:
                    break
                cur = rest.pop(0)
                if cur in ("pin", "balance") and both:
                    pin_after = True   # the test's own record: a PIN pad seen after her two yeses
                s = self.step(sid, self.SCREENS[cur])["step"]
        # not vacuous: some orders reach done, some stop, and the PIN line is said after both yeses
        self.assertGreater(seen["done"], 0); self.assertGreater(seen["stop"], 0); self.assertGreater(seen["pin_line"], 0)

class ScamHidden(R6):
    """111, Brain half: a hidden screen (pin only, or no words) gets "I cannot read this screen", never no-signs (F5)."""
    MSG = "com.google.android.apps.messaging"
    def test_scam_check_on_hidden_screens(self):
        for scr in ({"package": self.MSG, "pin": True, "nodes": [], "device": {}},
                    {"package": self.MSG, "nodes": [], "device": {}},
                    # a PIN pad is hidden even if a stray line came with it: "only that it is a PIN" (decision 98)
                    {"package": self.MSG, "pin": True, "nodes": [N(1, "Beta, khana kha liya?", False, 600, "TextView")], "device": {}},
                    {"package": self.MSG, "nodes": [N(1, "", False, 300, "TextView"), N(2, "", True, 900, "ImageView")], "device": {}}):
            self.assertEqual(scam.check(scr), (lines.SCAM_UNREADABLE, None), scr)
            r = self.ask("यह मैसेज असली है?", scr)
            self.assertEqual((r["task"], r["step"], r["say"]), ("scam", None, lines.SCAM_UNREADABLE))
            self.assertNotIn("point", r)
    def test_the_line_is_fixed_feminine_and_never_says_no_signs(self):
        t = lines.SCAM_UNREADABLE
        self.assertIn("पढ़ पा रही", t); self.assertNotIn("निशान नहीं दिखे", t); self.assertNotEqual(t, lines.SCAM_NO_SIGNS)
        self.assertTrue(lines.safe(t))
    def test_a_readable_plain_message_still_gets_no_signs(self):
        scr = {"package": self.MSG, "nodes": [N(1, "Beta, khana kha liya?", False, 600, "TextView")], "device": {}}
        self.assertEqual(scam.check(scr), (lines.SCAM_NO_SIGNS, None))

class DigiLockerPinSibling(R6):
    """The same class in the DigiLocker Task: its PIN line is said only on DigiLocker's own PIN pad."""
    def test_a_pin_pad_of_another_app_gets_no_pin_line(self):
        from test_build10_digilocker import PIN as DL_PIN_SCR
        r = self.ask("mujhe aadhaar card download karna hai", S("com.google.android.apps.nexuslauncher", [N(1, "", True, 1300, desc="Photos")]))
        self.assertEqual(r["task"], "digilocker")
        s = self.step(r["session"], {"package": "com.example.other", "pin": True, "nodes": [], "device": {}})["step"]
        self.assertEqual(out(s)[:2], ("home", lines.GO_HOME))
        s = self.step(r["session"], DL_PIN_SCR)["step"]
        self.assertEqual(out(s), ("shy", lines.DL_PIN, False, None))

if __name__ == "__main__":
    unittest.main()
