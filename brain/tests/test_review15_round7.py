"""Review round 7 (decisions 113 and 114, Brain half), reviewers A and B.
113(a) done only from a receipt: no Pay, Request or Send control, one payment line, and a date (if shown) that is today;
       a person page or a History list is never done, and (the same class) never "the money did not go" either.
113(b) "Rs" and "INR" figures count on a success screen.
113(c) a PIN pad counts in the money Task only inside a UPI app (package or moneyApp mark); the Brain's PIN words are
       the shared union; a message app's words are a message (decision 111); digit keys are read as the phone reads them.
113(d) a question (and the scam check) mid money or DigiLocker Task returns the Task's Step for the screen as it is now.
114    in a message app, payment words do not stop the scam check; only a UPI app screen (moneyApp) does.
Every Step is pinned whole: (kind, say, done, node)."""
import json, random, unittest
from pathlib import Path
from brain import lines, scam, screen, server, upi
from test_upi import N, S
from test_review13_round6 import (R6, P, PP, PP_HOME, PP_PERSON, PP_AMOUNT, PP_AMOUNT_EMPTY, PP_SHEET, PP_PIN, PP_SUCCESS,
                                  PP_HISTORY, SUCCESS, CHECK_BALANCE, OTP_LOGIN, out, points_at_paying)

LISTS = json.loads((Path(__file__).parent / "fixtures/shared-lists.json").read_text())
PRETEND = json.loads((Path(server.HERE) / "static" / "pretend" / "screens.json").read_text())["screens"]
SMS = "com.google.android.apps.messaging"
WA = "com.whatsapp"
LOOKING = ("wait", lines.UPI_LOOKING, False, None)
DONE = ("done", lines.upi_done("Ramesh Kumar", 100), True, None)
STOP = ("stop", lines.PAYMENT, False, None)
SHY = ("shy", lines.UPI_PIN, False, None)

PAGE_HEAD = [N(1, "", True, 60, desc="Back"), N(2, "Ramesh Kumar", False, 160, "TextView")]
PAGE_BUTTONS = [N(4, "Pay", True, 2000), N(5, "Request", True, 2000)]

class Round7(R6):
    def to_pin(self):
        sid = self.both_yeses_pp()
        self.assertEqual(out(self.step(sid, PP_AMOUNT)["step"]), ("tap", lines.upi_pay("Proceed to pay", "maa"), False, 8))
        self.assertEqual(out(self.step(sid, PP_SHEET)["step"]), ("tap", lines.upi_pay("Pay ₹100", "maa"), False, 9))
        self.assertEqual(out(self.step(sid, PP_PIN)["step"]), SHY)
        return sid

# ------------------------------------------------------------------------------------------- 113(a) a receipt only

class ReceiptOnly(Round7):
    NOT_A_RECEIPT = {
        # reviewer A, F1: she backed out of the PIN pad; the person page shows an older payment
        "person page, old bubble 12 Oct": P(PAGE_HEAD + [N(6, "Paid to Ramesh Kumar", False, 900, "TextView"),
                                                       N(7, "₹100", False, 960, "TextView"), N(8, "12 Oct", False, 1000, "TextView")] + PAGE_BUTTONS),
        "person page, one-node bubble, another day": P(PAGE_HEAD + [N(6, "Paid to Ramesh Kumar\n₹100\n12 Oct", False, 900, "TextView")] + PAGE_BUTTONS),
        "person page, one-node bubble, no date": P(PAGE_HEAD + [N(6, "Paid to Ramesh Kumar ₹100", False, 900, "TextView")] + PAGE_BUTTONS),
        "person page, today's bubble": P(PAGE_HEAD + [N(6, "Paid to Ramesh Kumar\n₹100\n29 Nov", False, 900, "TextView")] + PAGE_BUTTONS),
        "history list, one old row": P([N(1, "History", False, 100, "TextView"),
                                        N(2, "Paid to Ramesh Kumar\n₹100\nSuccessful\n3 Sep", True, 300)]),
        "history list, one undated row, nothing tappable": P([N(1, "History", False, 100, "TextView"), N(2, "Paid to Ramesh Kumar", False, 300, "TextView"),
                                                              N(3, "₹100", False, 360, "TextView"), N(4, "Successful", False, 420, "TextView")]),
        "transaction history title": P([N(1, "Transaction History", False, 100, "TextView"), N(2, "Paid to Ramesh Kumar", False, 300, "TextView"),
                                        N(3, "₹100", False, 360, "TextView")]),
        "a receipt dated another day": SUCCESS(extra=[N(5, "12 Oct 2026, 10:45 am", False, 600, "TextView")]),
        "a receipt dated October 12": SUCCESS(extra=[N(5, "October 12, 10:45 am", False, 600, "TextView")]),
        "a receipt dated in numbers": SUCCESS(extra=[N(5, "12/10/••••", False, 600, "TextView")]),
        "a receipt dated yesterday": SUCCESS(extra=[N(5, "Yesterday, 10:45 am", False, 600, "TextView")]),
        "a receipt dated in Hindi, another month": SUCCESS(extra=[N(5, "12 अक्टूबर", False, 600, "TextView")]),
        "a receipt with today and another date": SUCCESS(extra=[N(5, "29 Nov", False, 600, "TextView"), N(6, "3 Sep", False, 650, "TextView")]),
        "a Send control": SUCCESS(extra=[N(5, "Send again", True, 1700)]),
        "a Request control": SUCCESS(extra=[N(5, "Request money", True, 1700)]),
        "a Pay again control": SUCCESS(extra=[N(5, "Pay again", True, 1700)]),
        "a Hindi send control": SUCCESS(extra=[N(5, "फिर से भेजें", True, 1700)]),
        "two payment lines (paid and received)": SUCCESS(extra=[N(5, "Received from Geeta Sharma", False, 700, "TextView")]),
        # reviewer B, item 1: no success word at all (the payee line alone is not success)
        "processing, no success word": P([N(1, "₹100", False, 400, "TextView"), N(2, "Payment to Ramesh Kumar", False, 500, "TextView"),
                                         N(3, "Processing", False, 600, "TextView")]),
        # 113(b), reviewer A F5: a Rs figure that disagrees
        "Rs 500 and a ₹100 offer line": P([N(1, "Rs 500", False, 400, "TextView"), N(2, "Paid to Ramesh Kumar", False, 500, "TextView"),
                                           N(9, "₹100 saved with offer", False, 600, "TextView"), N(3, "Done", True, 1900)]),
        "INR 500 beside ₹100": SUCCESS(extra=[N(5, "INR 500", False, 600, "TextView")]),
        "Rs. 1,000 beside ₹100": SUCCESS(extra=[N(5, "Debited Rs. 1,000", False, 600, "TextView")]),
        "an unreadable Rs figure": SUCCESS(amount="Rs ••••"),
        "Rs with no figure": SUCCESS(amount="Rs"),
        # reviewer B, item 5: a cashback figure in a node's desc
        "a ₹500 in a desc": SUCCESS(extra=[N(5, "Cashback", False, 600, "TextView", desc="₹500 cashback won")]),
    }
    def test_not_a_receipt_is_never_done(self):
        for why, scr in self.NOT_A_RECEIPT.items():
            sid = self.to_pin()
            self.assertEqual(out(self.step(sid, scr)["step"]), LOOKING, why)
            self.assertIn(sid, self.st.sessions, why)
    def test_reviewer_probes_after_three_looks_say_not_seen(self):
        for why in ("person page, old bubble 12 Oct", "history list, one old row"):
            sid = self.to_pin()
            for _ in range(upi.LOOKS):
                self.assertEqual(out(self.step(sid, self.NOT_A_RECEIPT[why])["step"]), LOOKING, why)
            self.assertEqual(out(self.step(sid, self.NOT_A_RECEIPT[why])["step"]), ("stop", lines.UPI_NOT_SEEN, False, None), why)
            self.assertNotIn(sid, self.st.sessions)
    RECEIPTS = {
        "Pretend Pay's success": PP_SUCCESS,
        "dated today": SUCCESS(extra=[N(5, "29 Nov 2026, 10:45 am", False, 600, "TextView")]),
        "dated Today": SUCCESS(extra=[N(5, "Today, 10:45 am", False, 600, "TextView")]),
        "dated today in numbers": SUCCESS(extra=[N(5, "29/11/••••", False, 600, "TextView")]),
        "dated Nov 29": SUCCESS(extra=[N(5, "Nov 29, 10:45 am", False, 600, "TextView")]),
        "a share receipt button": SUCCESS(extra=[N(5, "Share receipt", True, 1700)]),
        "Rs 100": SUCCESS(amount="Rs 100"),
        "₹100 and INR 100": SUCCESS(extra=[N(5, "INR 100", False, 600, "TextView")]),
        "a word holding rs is not a figure": SUCCESS(extra=[N(5, "Thanks for paying, see others", False, 600, "TextView")]),
        "text and desc repeat the payee": P([N(1, "₹100", False, 400, "TextView"),
                                             N(2, "Paid to Ramesh Kumar", False, 500, "TextView", desc="Paid to Ramesh Kumar"), N(3, "Done", True, 1900)]),
    }
    def test_receipts_still_reach_done(self):
        for why, scr in self.RECEIPTS.items():
            sid = self.to_pin()
            r = self.step(sid, scr)
            self.assertEqual(out(r["step"]), DONE, why)
            self.assertIn("feedback", r, why)
            self.assertNotIn(sid, self.st.sessions, why)
    def test_the_pretend_phone_success_screen_is_a_receipt(self):
        scr = json.loads(json.dumps(PRETEND["pp-success"]).replace("{AMT}", "100"))
        texts = [n["text"] for n in scr["nodes"]]
        self.assertEqual(texts, ["₹100", "Paid to Ramesh Kumar", "Done"])
        self.assertTrue(upi.success_proof(scr, {"confirmed": ["Ramesh Kumar", 100]}))
    def test_failed_words_are_believed_only_on_a_receipt(self):
        # The same class: an older failed or pending row on a person page or in History is not THIS payment.
        old = {
            "person page, old failed bubble": P(PAGE_HEAD + [N(6, "Payment to Ramesh Kumar\n₹100\nFailed • 12 Oct", False, 900, "TextView")] + PAGE_BUTTONS),
            "history, old pending row": P([N(1, "History", False, 100, "TextView"), N(2, "Paid to Ramesh Kumar\n₹100\nPending\n3 Sep", True, 300)]),
        }
        for why, scr in old.items():
            sid = self.to_pin()
            self.assertEqual(out(self.step(sid, scr)["step"]), LOOKING, why)
        honest = {
            "failed": P([N(1, "Payment failed", False, 400, "TextView"), N(2, "₹100", False, 450, "TextView"), N(4, "Payment to Ramesh Kumar", False, 500, "TextView"), N(3, "Try again", True, 1900)]),   # 117(a)
            "pending": P([N(1, "₹100", False, 400, "TextView"), N(2, "Payment pending", False, 500, "TextView"), N(4, "Payment to Ramesh Kumar", False, 550, "TextView"), N(3, "Done", True, 1900)]),
        }
        for why, scr in honest.items():
            sid = self.to_pin()
            self.assertEqual(out(self.step(sid, scr)["step"]), ("stop", lines.UPI_FAILED, False, None), why)

# ----------------------------------------------------------------------------- 113(c) the Task's own PIN pad only

class OwnPinPadOnly(Round7):
    def test_another_apps_pin_pad_after_both_yeses_is_the_payment_stop(self):
        for pkg in ("com.example.bank", "com.android.systemui", WA, SMS):
            sid = self.both_yeses_pp()
            self.assertEqual(out(self.step(sid, {"package": pkg, "pin": True, "nodes": [], "device": {}})["step"]), STOP, pkg)
            self.assertNotIn(sid, self.st.sessions, pkg)
            # reviewer A, P1: the success screen after it is no longer reachable (the Task has ended)
            self.assertEqual(self.step(sid, PP_SUCCESS), {"error": "unknown session"})
    def test_another_apps_pin_words_after_both_yeses_are_the_payment_stop(self):
        sid = self.both_yeses_pp()
        self.assertEqual(out(self.step(sid, S("com.example.bank", [N(1, "Enter MPIN", False, 300, "TextView")]))["step"]), STOP)
    def test_a_pin_pad_inside_a_upi_app_still_counts(self):
        cases = {"PhonePe's pad": PP_PIN,
                 "another package, a UPI app in a window (moneyApp)": {"package": "com.example.bank", "pin": True, "nodes": [], "device": {}, "moneyApp": True},
                 "PhonePe, MPIN words": P([N(1, "Enter MPIN", False, 300, "TextView")])}
        for why, pad in cases.items():
            sid = self.both_yeses_pp()
            self.assertEqual(out(self.step(sid, pad)["step"]), SHY, why)
            self.assertEqual(self.st.sessions[sid]["goal"]["pin_for"], ["Ramesh Kumar", 100], why)
            self.assertEqual(out(self.step(sid, PP_SUCCESS)["step"]), DONE, why)
    def test_the_pretend_pin_pad_counts_after_both_yeses(self):
        pp = "app.eldermode.pretendpay"
        sid = self.ask_pp({**PRETEND["pp-home"]})["session"]
        person = {**PP_PERSON, "package": pp}
        self.step(sid, person); self.ask("हाँ", person, session=sid); self.ask("हाँ", person, session=sid)
        self.assertEqual(out(self.step(sid, PRETEND["pp-pin"])["step"]), SHY)
    def test_her_second_yes_on_the_pretend_pin_pad_is_the_payment_stop(self):
        # reviewer B, item 3: Pretend Pay's PIN pad has words and keys and no "pin" flag
        pp = "app.eldermode.pretendpay"
        sid = self.ask_pp({**PRETEND["pp-home"]})["session"]
        person = {**PP_PERSON, "package": pp}
        self.step(sid, person); self.ask("हाँ", person, session=sid)
        self.assertFalse(PRETEND["pp-pin"].get("pin"))
        self.assertEqual(out(self.ask("हाँ", PRETEND["pp-pin"], session=sid)["step"]), STOP)
        self.assertNotIn(sid, self.st.sessions)
    def test_every_shared_pin_word_before_both_yeses_is_the_payment_stop(self):
        # reviewer B, item 6: "Enter MPIN", "Set PIN", ... on PhonePe gave "wait"
        for w in LISTS["pin_marks"]:
            scr = P([N(1, w.upper() if w.isascii() else w, False, 300, "TextView"), N(2, "", True, 500, "EditText")])
            self.assertTrue(upi.is_pin(scr), w)
            sid = self.ask_pp()["session"]
            self.assertEqual(out(self.step(sid, scr)["step"]), STOP, w)
    def test_pin_words_in_a_desc_count(self):
        self.assertTrue(upi.is_pin(P([N(1, "", False, 300, "TextView", desc="Enter MPIN")])))
        self.assertTrue(upi.is_pin(P([N(1, "PhonePe", False, 300, "TextView", desc="Enter MPIN")])))   # text AND desc, as the phone
    def test_in_a_message_app_pin_words_are_a_message(self):
        msg = "Dear customer reply with your MPIN to keep your account active"
        for scr in (S(SMS, [N(1, msg)]), {**S("com.android.chrome", [N(1, msg)]), "msgApp": True}, S(WA, [N(1, "Enter UPI PIN")])):
            self.assertFalse(upi.is_pin(scr), scr["package"])
        keys = [N(10 + i, str(i), True, 1200 + 10 * i) for i in range(10)]
        self.assertTrue(upi.is_pin(S(WA, [N(1, "Enter UPI PIN")] + keys)))   # WhatsApp payments: its keys still count
    def test_digit_keys_are_read_as_the_phone_reads_them(self):
        # reviewer B, item 8: tappable keys only, any script's digits (Kotlin's isDigit), as ScreenReader.pinPad
        self.assertTrue(upi.is_pin(P([N(10 + i, d, True, 1200 + 10 * i) for i, d in enumerate("०१२३४५६७८९")])))
        self.assertTrue(upi.is_pin(P([N(10 + i, str(i), True, 1200 + 10 * i) for i in range(1, 10)])))
        self.assertFalse(upi.is_pin(P([N(10 + i, str(i), False, 1200 + 10 * i, "TextView") for i in range(10)])))   # a calendar
        self.assertFalse(upi.is_pin(P([N(10 + i, str(i), True, 1200 + 10 * i) for i in range(1, 9)])))

# --------------------------------------------------------------------------------- 109(c) pay labels (reviewer B 7)

class PayLabels(R6):
    def test_hindi_and_proceed_rows_are_never_circled_before_both_yeses(self):
        for lab in ("रमेश को भुगतान करें", "Proceed to Ramesh Kumar"):
            scr = P([N(1, "Recent", False, 100, "TextView"), N(2, lab, True, 1800)])
            self.assertEqual(out(self.ask("रमेश को 500 रुपये भेजो", scr)["step"]), ("wait", lines.UPI_CANNOT_FIND, False, None), lab)

# ------------------------------------------------------------------- 113(d) a question gets the Step for this screen

class Answerer:
    name = "fake"
    def __init__(self, say="यह बटन पैसे भेजता है।"):
        self.say, self.calls = say, []
    def next_step(self, *a, **k):
        self.calls.append(("next_step", a)); return None
    def answer(self, question, task_id, compact, listener="maa"):
        self.calls.append(("answer", compact)); return {"kind": "answer", "say": self.say, "node": 9}

class QuestionsGetAFreshStep(Round7):
    def test_a_question_after_the_screen_changed_gets_the_step_for_this_screen(self):
        sid = self.both_yeses_pp()   # the last Step circled Pay on the person page (node 4)
        a = Answerer(); self.st.thinker = a
        r = self.ask("यह क्या है?", PP_SHEET, session=sid)
        want = ("tap", lines.upi_pay("Pay ₹100", "maa"), False, 9)
        self.assertEqual(out(r["step"]), want)
        self.assertEqual((r["session"], r["task"], r["say"]), (sid, "upi", f'{a.say} {want[1]}'))
        self.assertNotIn("point", r)
        self.assertEqual(a.calls, [("answer", "")])   # asked blind (decision 97/104)
        self.assertIn(sid, self.st.sessions)
    def test_no_answer_still_gets_the_step(self):
        sid = self.both_yeses_pp()
        r = self.ask("यह क्या है?", S("com.android.settings", [N(1, "Settings", False, 100, "TextView")]), session=sid)
        want = ("home", lines.GO_HOME, False, None)
        self.assertEqual(out(r["step"]), want)
        self.assertEqual(r["say"], f"{lines.NO_ANSWER} {lines.GO_HOME}")
    def test_a_question_on_the_same_screen_gets_the_same_step(self):
        sid = self.both_yeses_pp()
        r = self.ask("Pay kahan hai?", PP_PERSON, session=sid)
        self.assertEqual(out(r["step"]), ("tap", lines.UPI_PRESS_PAY, False, 4))
        self.assertEqual(r["say"], f"{lines.NO_ANSWER} {lines.UPI_PRESS_PAY}")
    def test_a_question_that_ends_the_task_ends_it(self):
        sid = self.to_pin()
        r = self.ask("पैसे गए?", PP_SUCCESS, session=sid)
        self.assertEqual(out(r["step"]), DONE)
        self.assertEqual(r["say"], f"{lines.NO_ANSWER} {DONE[1]}")
        self.assertIn("feedback", r)
        self.assertNotIn(sid, self.st.sessions)
    def test_the_scam_check_mid_money_task_gets_the_step_for_this_screen_too(self):
        sid = self.both_yeses_pp()
        msg = S(SMS, [N(1, "Bank Alerts"), N(2, "You won a lottery! Claim at win-prize.site today")])
        r = self.ask("यह मैसेज असली है?", msg, session=sid)
        verdict = f'{lines.SCAM_YES} {lines.SCAM_WHY["prize"]} {lines.SCAM_WHY["link"]} {lines.SCAM_WHY["urgent"]} {lines.SCAM_DO}'
        self.assertEqual(out(r["step"]), ("home", lines.GO_HOME, False, None))
        self.assertEqual(r["say"], f"{verdict} {lines.GO_HOME}")
        self.assertEqual(r["point"], [40, 0, 1000, 100])   # the message holding the link (N's y defaults to 0)
    # Outside those Tasks a question still resumes: test_build8.Questions (kept as is).

from test_build10_digilocker import Base as DLBase, HOME as DL_HOME, ISSUED as DL_ISSUED, HOME_SCREEN as DL_LAUNCHER

class DigiLockerQuestions(DLBase):
    def test_a_question_mid_digilocker_task_gets_the_step_for_this_screen(self):
        r = self.ask("mujhe aadhaar card download karna hai", DL_HOME)
        self.assertEqual(r["task"], "digilocker"); sid = r["session"]
        self.assertEqual((r["step"]["kind"], r["step"]["node"]), ("tap", 2))   # Issued Documents
        q = self.ask("यह क्या है?", DL_ISSUED, session=sid)   # she moved on to the Issued list
        self.assertEqual((q["step"]["kind"], q["step"]["say"], q["step"]["done"], q["step"]["node"]), ("tap", lines.DL_AADHAAR, False, 2))
        self.assertEqual(q["say"], f"यह आपका आधार है। {lines.DL_AADHAAR}")
        self.assertEqual(self.Th.seen, "")   # asked blind
        self.assertNotIn("point", q)

# --------------------------------------------------------------------------------- 114 the scam check in a message app

def verdict(*kinds):
    why = " ".join(lines.SCAM_WHY[k] for k in ["prize", "kyc", "threat", "otp", "link", "urgent"] if k in kinds)
    return f"{lines.SCAM_YES} {why} {lines.SCAM_DO}"

class ScamInMessageApps(R6):
    CASES = {
        "You won Rs 25000 cashback! Enter your UPI PIN at upi-reward.site to receive it today": verdict("prize", "link", "urgent"),
        "Your payment of Rs 4999 has failed. Click kyc-help.site to get refund today": verdict("kyc", "link", "urgent"),
        "आपका भुगतान रुका है, अभी kyc-help.site पर जाएँ": verdict("kyc", "link"),
        # payment words, no sign the rules know: "no common signs", not the payment stop (the rules' own cost)
        "Dear customer share your card number and CVV to stop your account being blocked": lines.SCAM_NO_SIGNS,
    }
    def test_reviewer_a_f3_messages_get_a_verdict(self):
        for msg, want in self.CASES.items():
            for scr in ({**S(SMS, [N(1, "Bank Alerts"), N(2, msg)]), "msgApp": True, "smsApp": True},
                        S(SMS, [N(1, "Bank Alerts"), N(2, msg)]), S(WA, [N(1, "Bank Alerts"), N(2, msg)]),
                        {**S("com.android.chrome", [N(1, "Search"), N(2, msg)]), "msgApp": True}):
                self.assertTrue(screen.is_payment(scr), msg)
                r = self.ask("यह मैसेज असली है?", scr)
                self.assertEqual((r["task"], r["step"], r["session"], r["say"]), ("scam", None, None, want), (msg, scr["package"]))
                self.assertEqual(scam.check(scr)[0], want)
    def test_the_named_cost_a_whatsapp_pay_request_gets_a_verdict_not_the_stop(self):
        # Decision 114's cost, pinned: inside WhatsApp a "Pay ₹99" request is a message, unless the phone marks moneyApp
        scr = S(WA, [N(2, "You won a prize! Pay ₹99 fee to claim at bit.ly/x9", False, 600, "TextView"), N(3, "Pay ₹99", True, 900)])
        r = self.ask("यह मैसेज असली है?", scr)
        self.assertEqual((r["task"], r["step"], r["say"], r["point"]), ("scam", None, verdict("prize", "link"), [40, 600, 1000, 700]))
        self.assertEqual(self.ask("यह मैसेज असली है?", {**scr, "moneyApp": True})["say"], lines.PAYMENT)
    def test_a_upi_app_beside_the_message_app_still_stops(self):
        msg = "Your payment of Rs 4999 has failed. Click kyc-help.site to get refund today"
        scr = {**S(SMS, [N(2, msg)]), "msgApp": True, "moneyApp": True}
        self.assertEqual(self.ask("यह मैसेज असली है?", scr)["say"], lines.PAYMENT)
        self.assertEqual(scam.check(scr), (lines.PAYMENT, None))
    def test_payment_words_outside_a_message_app_still_stop(self):
        scr = S("com.android.chrome", [N(1, "Enter your UPI PIN"), N(2, "win-prize.site today")])
        self.assertEqual(self.ask("यह मैसेज असली है?", scr)["say"], lines.PAYMENT)
        self.assertEqual(scam.check(scr), (lines.PAYMENT, None))
    def test_the_message_app_list_is_the_shared_list(self):
        self.assertEqual(set(screen.MESSAGE_APPS), set(LISTS["message_apps"]))
    def test_the_model_still_never_sees_a_message_with_payment_words(self):
        from brain import private
        self.assertTrue(private.is_money(S(SMS, [N(1, "Enter your UPI PIN")])))

class ScamHiddenMarks(R6):
    """Reviewer B, item 4: the "doc", "truncated" and "blind" marks each make the screen unreadable."""
    def test_each_mark(self):
        line = N(1, "You won a lottery! claim at win-prize.site today", False, 600, "TextView")
        for k, v in (("blind", True), ("truncated", True), ("doc", "other"), ("doc", "aadhaar")):
            scr = {"package": WA, k: v, "nodes": [line], "device": {}}
            self.assertEqual(scam.check(scr), (lines.SCAM_UNREADABLE, None), k)
        cut = {"package": WA, "truncated": True, "device": {},
               "nodes": [N(i, f"Beta, khana kha liya? {i}", False, 100 + i, "TextView") for i in range(1, 30)]}
        self.assertEqual(scam.check(cut), (lines.SCAM_UNREADABLE, None))
        doc = PRETEND["pl-doc"]
        self.assertEqual(self.ask("यह मैसेज असली है?", doc)["say"], lines.SCAM_UNREADABLE)

# ------------------------------------------------------------------------- reviewer B, item 10: the sequence test

class Round7Sequences(R6):
    """Seeded random orders over round 6's screens plus round 7's: a hidden screen, another app's PIN pad, a Hindi pay
    control, a proceed control, a processing screen, a figure in a desc, an old bubble on the person page, an old row
    in History, a Rs figure; and her yes is sometimes said on a different screen from the one it was asked on."""
    SCREENS = {"home": PP_HOME, "person": PP_PERSON, "amount0": PP_AMOUNT_EMPTY, "amount": PP_AMOUNT, "sheet": PP_SHEET,
               "pin": PP_PIN, "success": PP_SUCCESS, "history": PP_HISTORY, "wrong": SUCCESS(amount="₹1,000"),
               "first": SUCCESS(payee="Paid to Ramesh"), "payrow": P([N(2, "Pay again to Ramesh Kumar", True, 1800)]),
               "balance": CHECK_BALANCE,
               "blind": {"package": PP, "blind": True, "nodes": [], "device": {}, "moneyApp": True},
               "otherpin": {"package": "com.example.bank", "pin": True, "nodes": [], "device": {}},
               "hindipay": P([N(2, "रमेश को भुगतान करें", True, 1800)]),
               "proceed": P([N(2, "Proceed to Ramesh Kumar", True, 1800)]),
               "processing": ReceiptOnly.NOT_A_RECEIPT["processing, no success word"],
               "descfig": ReceiptOnly.NOT_A_RECEIPT["a ₹500 in a desc"],
               "oldbubble": ReceiptOnly.NOT_A_RECEIPT["person page, old bubble 12 Oct"],
               "oldrow": ReceiptOnly.NOT_A_RECEIPT["history list, one old row"],
               "rs500": ReceiptOnly.NOT_A_RECEIPT["Rs 500 and a ₹100 offer line"]}
    UPI_PADS = {"pin", "balance"}   # the test's own record: PIN pads of a UPI app
    PADS = UPI_PADS | {"otherpin"}
    # Round 8 reviewer B (M2): a control naming paying that only the one pointer check (109(c)) refuses: after the name
    # yes, before the read-back yes, "Send amount" is the amount-box branch's pick.
    SCREENS = {**SCREENS, "sendamount": P([N(5, "Send amount", True, 700)])}
    SEEDS = 1500
    def order(self, rnd, names):
        """Half the seeds: any screens in any order. The other half: the real path (home, person, amount, sheet, a pad
        or a hidden screen, success) with a few random edits, so the late steps (a hidden screen instead of the PIN pad,
        then success) come often enough to be checked (reviewer B: done without a PIN pad was first caught at seed 1490)."""
        if rnd.random() < 0.5:
            return [rnd.choice(names) for _ in range(rnd.randint(4, 20))]
        o = ["home", "person", "amount", "sheet", rnd.choice(["pin", "blind", "blind", "balance", "otherpin"]), "success"]
        for _ in range(rnd.randint(0, 4)):
            op, i = rnd.random(), rnd.randrange(len(o))
            if op < 0.5:
                o.insert(i, rnd.choice(names))
            elif op < 0.75 and len(o) > 2:
                del o[i]
            elif i + 1 < len(o):
                o[i], o[i + 1] = o[i + 1], o[i]
        return o
    def test_random_orders(self):
        names = sorted(self.SCREENS)
        seen = {"done": 0, "stop": 0, "pin_line": 0, "moved_yes": 0, "yes_on_upi_pad": 0, "skipped": 0,
                "blind_then_success": 0, "may_have_paid_checked": 0}
        for seed in range(self.SEEDS):
            rnd = random.Random(seed)
            order = self.order(rnd, names)
            name_yes = both = pin_after = blind_after = False
            r = self.ask("रमेश को 100 रुपये भेजने हैं", self.SCREENS[order[0]])
            sid, s, cur = r["session"], r["step"], order[0]
            rest = order[1:]
            yes_on = None   # the screen her last yes was said on, when it was said on a PIN pad
            while True:
                scr = self.SCREENS[cur]
                msg = (seed, order, cur, s["kind"], s["say"])
                if yes_on is not None:
                    # Round 8 B (M1), decision 109 as built (e): a yes said while a PIN pad is open is the payment stop,
                    # whichever yes it is and whoever's pad it is; it never counts as the PIN pad after both yeses.
                    self.assertEqual(out(s), STOP, msg)
                if not both:
                    self.assertFalse(points_at_paying(s, scr), msg)
                    self.assertNotIn("PIN डाल", s["say"], msg)
                if pin_after or blind_after:
                    # she may have paid (a PIN pad after both yeses, or a hidden screen after them): nothing points at
                    # paying again, and no Step tells her how to pay (the hidden screen's "blind" words, the pause)
                    self.assertFalse(points_at_paying(s, scr), msg)
                    self.assertNotIn(s["kind"], ("blind", "pause"), msg)
                    seen["may_have_paid_checked"] += 1
                if s["say"] == lines.UPI_PIN:
                    self.assertIn(cur, self.UPI_PADS, msg)   # the PIN line only on a UPI app's pad (113(c))
                    seen["pin_line"] += 1
                if s["done"]:
                    self.assertEqual(out(s), DONE, msg)
                    self.assertTrue(both and pin_after and cur == "success", msg)
                    seen["done"] += 1
                if cur == "success" and blind_after and not pin_after:
                    seen["blind_then_success"] += 1
                if cur == "blind" and both:
                    blind_after = True   # the code's "blind_seen": after this Step she may have paid
                if s["done"] or s["kind"] == "stop":
                    seen["stop"] += s["kind"] == "stop"
                    self.assertNotIn(sid, self.st.sessions)
                    break
                if s["kind"] == "question":
                    if rest and rnd.random() < 0.15:   # she does not answer; the next screen comes
                        seen["skipped"] += 1
                        cur = rest.pop(0)
                        if cur in self.UPI_PADS and both:
                            pin_after = True
                        s = self.step(sid, self.SCREENS[cur])["step"]; continue
                    if "क्या यही हैं" in s["say"]:
                        name_yes = True
                    elif "सही है" in s["say"] and name_yes:
                        both = True
                    if rest and rnd.random() < 0.3:   # her yes comes while another screen is open
                        cur = rest.pop(0); seen["moved_yes"] += 1
                    if cur in self.PADS:
                        yes_on = cur; seen["yes_on_upi_pad"] += cur in self.UPI_PADS
                    s = self.ask("हाँ", self.SCREENS[cur], session=sid)["step"]; continue
                if not rest:
                    break
                cur = rest.pop(0)
                if cur in self.UPI_PADS and both:
                    pin_after = True
                s = self.step(sid, self.SCREENS[cur])["step"]
        for k, v in seen.items():
            self.assertGreater(v, 0, k)


if __name__ == "__main__":
    unittest.main()
