"""Main's code read of build 8 (records/AUG-458-evidence/2026-11-29-main-code-review-build8.md): H1-H3, M1-M5.
Each test here failed on ce6e445799/c6816f83f4 before its fix."""
import unittest
from brain import fix, lines, server, task, upi
from test_upi import (Base, GPAY, HOME, PERSON, AMOUNT, SHEET, PIN, N, S, is_pay)

class H1MoneyYesIsExplicit(Base):
    def test_loose_words_are_not_a_money_yes(self):
        for loose in ["ye kitna hai?", "ok", "ji", "theek", "hai", "done", "gaya"]:
            self.assertIsNone(upi.money_yes(loose), loose)
        for yes in ["हाँ", "haan", "हां जी", "yes", "हाँ सही है"]:
            self.assertTrue(upi.money_yes(yes), yes)
        for no in ["नहीं", "nahi", "no"]:
            self.assertFalse(upi.money_yes(no), no)
    def test_a_question_at_the_read_back_asks_again_never_pay(self):
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, PERSON); self.ask("हाँ", PERSON, session=sid)
        a = self.ask("ye kitna hai?", PERSON, session=sid)
        self.assertEqual((a["step"]["kind"], a["say"]), ("question", lines.SAY_YES_NO))
        a = self.ask("ok", PERSON, session=sid)
        self.assertEqual(a["step"]["kind"], "question"); self.assertFalse(is_pay(a["step"], PERSON))
        self.assertNotIn(a["step"]["kind"], ("pause", "tap"))
    def test_ji_on_the_name_is_not_a_yes(self):
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, PERSON)
        a = self.ask("ji", PERSON, session=sid)
        self.assertEqual(a["say"], lines.SAY_YES_NO)

class H2NoModelOnMoneyScreens(Base):
    def setUp(self):
        super().setUp()
        seen = self.seen = []
        # Round 5 (F8): recorded, not raised (the stepper swallowed the raise, so it could never fail a test).
        steps = []
        self.addCleanup(lambda: self.assertEqual(steps, [], "no thinker Step in UPI"))
        class Th:
            name = "fake"
            def next_step(self, *a, **k): steps.append(a); return None
            def answer(self, ask, task_id, scr_text, listener):
                seen.append(scr_text)
                return {"kind": "answer", "say": "यह बटन दबाइए।", "node": 4}   # an injected screen says: point at Pay
        self.st.thinker = Th()
    def test_question_mid_upi_sends_no_screen_and_points_at_nothing(self):
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, PERSON)
        self.st.sessions[sid]["pending"] = None   # an open question, not her answer to the name check
        a = self.ask("ye button kya hai?", PERSON, session=sid)
        self.assertNotIn("point", a)
        self.assertEqual(self.seen, [""])
    def test_question_on_a_upi_app_with_no_task_sends_no_screen(self):
        a = self.ask("ye kya likha hai?", PERSON)
        self.assertNotIn("point", a); self.assertEqual(self.seen, [""])

class H3WholeWords(unittest.TestCase):
    def test_phone_pe_and_upi_inside_words_are_not_money(self):
        self.assertEqual(task.task_from_ask("phone pe video call karo"), "video_call")
        self.assertIsNone(task.task_from_ask("groupie kaun hai"))
        self.assertEqual(task.task_from_ask("cupid wala photo bhejo"), "photo")
        self.assertEqual(task.task_from_ask("upi se paise"), "upi")
        self.assertEqual(task.task_from_ask("phonepe kholo"), "upi")
    def test_phone_pe_does_not_end_a_running_task(self):
        self.assertFalse(task._names_task("phone pe kya likha hai") and task.task_from_ask("phone pe kya likha hai") == "upi")

class M1PayeeOnAmountPath(Base):
    def test_another_payee_on_the_amount_screen_is_never_paid(self):
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, PERSON); self.ask("हाँ", PERSON, session=sid); self.ask("हाँ", PERSON, session=sid)
        other = S(GPAY, [N(2, "Paying Suresh Patil", False, 160, "TextView"), N(6, "₹100", True, 700, "EditText", desc="Amount"),
                         N(8, "", True, 1900, desc="Proceed to pay")])
        s = self.step(sid, other)["step"]
        self.assertFalse(is_pay(s, other)); self.assertIn(s["kind"], ("stop", "question", "back"))

class M2ReplayLooksAgain(Base):
    def test_replay_after_the_page_changed_does_not_point_at_pay(self):
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, PERSON); self.ask("हाँ", PERSON, session=sid); self.ask("हाँ", PERSON, session=sid)
        other = S(GPAY, [N(2, "Suresh Patil", False, 160, "TextView"), N(4, "Pay", True, 2000)])
        a = self.ask("फिर से बताओ", other, session=sid)
        self.assertNotEqual(a["step"].get("bounds"), [40, 2000, 1000, 2100])

class M3PayButton(unittest.TestCase):
    def test_pay_1000_is_not_pay_100(self):
        scr = S(GPAY, [N(9, "Pay ₹1000", True, 1900)])
        self.assertIsNone(upi._pay_button(scr, 100))
        self.assertEqual(upi._pay_button(S(GPAY, [N(9, "Pay ₹100", True, 1900)]), 100)["id"], 9)
    def test_other_pay_buttons_are_not_the_pay_button(self):
        for lab in ["Pay bills", "Pay phone number", "Pay anyone on UPI", "Pay later", "Send request"]:
            self.assertIsNone(upi._pay_button(S(GPAY, [N(9, lab, True, 1900)]), 100), lab)
        self.assertEqual(upi._pay_button(S(GPAY, [N(8, "", True, 1900, desc="Proceed to pay")]), 100)["id"], 8)

class M4Digits(Base):
    def test_phone_number_never_spoken_or_logged(self):
        self.assertEqual(lines.mask_digits("Ramesh 9876543210 को"), "Ramesh •••• को")
        self.assertEqual(lines.mask_digits("1,000 रुपये", keep=1000), "1,000 रुपये")
        self.assertEqual(lines.mask_digits("+91 98765 43210"), "+••••")
        num = S(GPAY, [N(1, "", True, 60, desc="Back"), N(2, "Ramesh 9876543210", False, 160, "TextView"), N(4, "Pay", True, 2000)])
        r = self.start(scr=HOME); sid = r["session"]
        s = self.step(sid, num)
        self.assertNotIn("9876", s["say"])
        rows = [l for l in self.st.log.read_text().splitlines() if sid in l] if self.st.log.exists() else []
        self.assertTrue(rows); self.assertFalse(any("98765" in l for l in rows))
        self.assertFalse(any("98765" in t for t in self.st.said))

class M5Unsuccessful(Base):
    def test_payment_unsuccessful_is_a_failure(self):
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, PERSON); self.ask("हाँ", PERSON, session=sid); self.ask("हाँ", PERSON, session=sid)
        self.step(sid, PIN)
        r = self.step(sid, S(GPAY, [N(1, "Payment unsuccessful", False, 400, "TextView"), N(2, "₹100", False, 450, "TextView"), N(4, "Payment to Ramesh Kumar", False, 500, "TextView"), N(3, "Done", True, 1900)]))
        self.assertEqual((r["step"]["kind"], r["say"]), ("stop", lines.UPI_FAILED))

if __name__ == "__main__":
    unittest.main()
