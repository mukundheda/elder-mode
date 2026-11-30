"""Review round 8, reviewer B: decision 116 (receipt dates fail closed) and B's test gaps.
116  On a success screen anything date-shaped that is not read as today blocks done: a month word joined to a number in
     any way, an ISO or numeric date, "ago" or "last week", "yesterday" or "कल", a masked run next to a time ("••••:45"),
     a year that is not this year. Only a date read as today (or no date-shaped token at all) lets done through.
R1-R7 receipt sub-rules each pinned (numeric date with a year, कल, every Hindi month, a date in a desc beside text, a
     History title in a desc, every payment line, a Request control named only in its desc).
R13  the "money did not go" stop is not said on a successful receipt that also says "pending".
T1   the scam check mid DigiLocker Task returns the Task's Step for this screen (decision 113(d)), never "resume".
Every money Step is pinned whole: (kind, say, done, node)."""
import unittest
from brain import lines, scam, server, upi
from test_upi import N
from test_review13_round6 import P, SUCCESS, PP_SUCCESS, out
from test_review15_round7 import Round7, LOOKING, DONE, SMS, S
from test_build10_digilocker import Base as DLBase, HOME as DL_HOME, ISSUED as DL_ISSUED

FAILED_STOP = ("stop", lines.UPI_FAILED, False, None)

def dated(line, desc=""):
    return SUCCESS(extra=[N(5, line, False, 600, "TextView", desc=desc)])

class Dates116(Round7):
    NOT_TODAY = [
        # reviewer B's probe (clean HEAD said done for each)
        "12th Oct 2026", "12-Oct-2026", "12-Oct-26", "12Oct2026", "2026-10-12", "12/10", "Last week", "2 days ago",
        "••••:45", "29 Nov 2025",
        # R1: a numeric date with its year in clear
        "12/10/26", "12/10/2026", "12.10.2026", "12-10-26",
        # R2: कल, and yesterday
        "कल, 10:45 am", "Yesterday",
        # more shapes 116 names
        "Oct 12th", "12 October", "Sun, 12 Oct", "October 12, 2026", "29 Nov 25", "29-11-2025", "2025-11-29",
        "29/11/2025", "29 Nov 2027", "29/11/25", "3 hours ago", "last month", "१२ अक्टूबर", "12 Oct 2026, 10:45 am",
        "29 Nov ••••:45 am",   # the phone's "29 Nov 2026 10:45 am" (year and hour joined, masked): a masked run by a time
        "Paid on 2025", "Nov 2025",
    ]
    TODAY = [
        "29 Nov 2026, 10:45 am", "29th Nov 2026", "29-Nov-2026", "29-Nov-26", "29Nov2026", "2026-11-29", "29/11",
        "29/11/26", "29/11/2026", "29/11/••••", "29 Nov ••••, 10:45 am", "Nov 29th, 10:45 am", "Nov 29, 2026",
        "29 नवंबर", "२९ नवंबर", "29 नवम्बर 2026", "Today, 10:45 am", "आज, 10:45 am", "10.45 am", "10:45 pm",
        "Sun, 29 Nov", "UPI ref ••••", "Total ₹100.00", "29 Nov 10:45 am", "29 Nov, 10:45 am",
    ]
    def test_not_today_blocks_done(self):
        for line in self.NOT_TODAY:
            self.assertFalse(upi.success_proof(dated(line), {"confirmed": ["Ramesh Kumar", 100]}), line)
            sid = self.to_pin()
            self.assertEqual(out(self.step(sid, dated(line))["step"]), LOOKING, line)
            self.assertIn(sid, self.st.sessions, line)
    def test_today_lets_done_through(self):
        for line in self.TODAY:
            sid = self.to_pin()
            r = self.step(sid, dated(line))
            self.assertEqual(out(r["step"]), DONE, line)
            self.assertNotIn(sid, self.st.sessions, line)
    def test_every_hindi_month_is_read(self):
        # R3: each Hindi month name is a month (only अक्टूबर was tested); the 12th of any month is not today
        # the list is written here, not read from upi.HI_MONTHS: a test that reads the code's own list cannot catch a
        # month dropped from it (round 8 mutation R3 survived that way)
        for hi in ("जनवरी", "फ़रवरी", "फरवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "सितम्बर", "अक्टूबर",
                   "अक्तूबर", "नवंबर", "नवम्बर", "दिसंबर", "दिसम्बर"):
            self.assertFalse(upi.success_proof(dated(f"12 {hi}"), {"confirmed": ["Ramesh Kumar", 100]}), hi)
            self.assertFalse(upi.success_proof(dated(f"{hi} 12"), {"confirmed": ["Ramesh Kumar", 100]}), hi)
        for hi in ("नवंबर", "नवम्बर"):
            self.assertTrue(upi.success_proof(dated(f"29 {hi}"), {"confirmed": ["Ramesh Kumar", 100]}), hi)
    def test_a_figure_is_not_a_date(self):
        # "₹10.00" is ten rupees, not the 10th of a month 0 (and "₹29.11" would be today)
        self.assertTrue(upi.success_proof(SUCCESS(amount="₹10.00"), {"confirmed": ["Ramesh Kumar", 10]}))
        self.assertTrue(upi.success_proof(SUCCESS(amount="Rs 10.00"), {"confirmed": ["Ramesh Kumar", 10]}))
    def test_the_year_follows_the_calendar(self):
        upi.this_year, old = (lambda: 2027), upi.this_year
        self.addCleanup(setattr, upi, "this_year", old)
        g = {"confirmed": ["Ramesh Kumar", 100]}
        self.assertFalse(upi.success_proof(dated("29 Nov 2026"), g))
        self.assertTrue(upi.success_proof(dated("29 Nov 2027"), g))
        self.assertTrue(upi.success_proof(dated("29/11/27"), g))
    def test_a_date_in_a_desc_beside_text_counts(self):
        # R4: the node has text; its desc carries another day
        self.assertFalse(upi.success_proof(dated("Payment details", desc="12 Oct 2026"), {"confirmed": ["Ramesh Kumar", 100]}))
        sid = self.to_pin()
        self.assertEqual(out(self.step(sid, dated("Payment details", desc="12 Oct 2026"))["step"]), LOOKING)
        sid = self.to_pin()
        self.assertEqual(out(self.step(sid, dated("Payment details", desc="29 Nov 2026"))["step"]), DONE)

class ReceiptGaps(Round7):
    G = {"confirmed": ["Ramesh Kumar", 100]}
    def test_a_history_title_in_a_desc(self):
        # R5
        for text, title in (("", "History"), ("", "Transaction history"), ("", "Passbook"), ("", "इतिहास"),
                            ("Receipt", "Transaction history"), ("Back", "History")):
            scr = SUCCESS(extra=[N(5, text, False, 50, "TextView", desc=title)])
            self.assertFalse(upi.success_proof(scr, self.G), title)
            sid = self.to_pin()
            self.assertEqual(out(self.step(sid, scr)["step"]), LOOKING, title)
    def test_every_second_payment_line(self):
        # R6: any line naming a payment to or from someone makes two payment lines
        for line in ("Paid by Geeta Sharma", "Payment from Geeta Sharma", "Request from Geeta Sharma",
                     "Request to Geeta Sharma", "Requested from Geeta Sharma", "Requested to Geeta Sharma",
                     "Received from Geeta Sharma", "Sent to Geeta Sharma", "Payment to Geeta Sharma"):
            scr = SUCCESS(extra=[N(5, line, False, 700, "TextView")])
            self.assertFalse(upi.success_proof(scr, self.G), line)
            sid = self.to_pin()
            self.assertEqual(out(self.step(sid, scr)["step"]), LOOKING, line)
    def test_a_request_control_named_only_in_its_desc(self):
        # R7
        for desc in ("Request", "Request money"):
            scr = SUCCESS(extra=[N(5, "", True, 1700, "Button", desc=desc)])
            self.assertFalse(upi.success_proof(scr, self.G), desc)
            sid = self.to_pin()
            self.assertEqual(out(self.step(sid, scr)["step"]), LOOKING, desc)
    def test_a_successful_receipt_that_also_says_pending_is_done(self):
        # R13: success words beside "pending" or "failed" are not "the money did not go"
        for extra in ("Cashback pending", "Reward pending", "Offer failed to apply"):
            scr = SUCCESS(extra=[N(4, "Payment successful", False, 300, "TextView"), N(5, extra, False, 700, "TextView")])
            sid = self.to_pin()
            self.assertEqual(out(self.step(sid, scr)["step"]), DONE, extra)
    def test_a_failed_receipt_still_says_the_money_did_not_go(self):
        # the other side of R13, pinned whole
        for words in ("Payment failed", "Payment pending", "Transaction failed"):
            scr = P([N(1, "₹100", False, 400, "TextView"), N(2, words, False, 500, "TextView"), N(4, "Payment to Ramesh Kumar", False, 550, "TextView"), N(3, "Done", True, 1900)])   # 117(a)
            sid = self.to_pin()
            self.assertEqual(out(self.step(sid, scr)["step"]), FAILED_STOP, words)
            self.assertNotIn(sid, self.st.sessions, words)

class ScamMidDigiLocker(DLBase):
    def test_the_scam_check_mid_digilocker_task_gets_the_step_for_this_screen(self):
        # T1: decision 113(d) for the scam check: never "resume" the old Step
        r = self.ask("mujhe aadhaar card download karna hai", DL_HOME)
        self.assertEqual(r["task"], "digilocker"); sid = r["session"]
        q = self.ask("यह मैसेज असली है?", DL_ISSUED, session=sid)   # she moved on to the Issued list and asks
        verdict, point = scam.check(DL_ISSUED)
        q = dict(q); q.pop("seconds")
        self.assertEqual(q, {"session": sid, "task": "digilocker", "say": f"{verdict} {lines.DL_AADHAAR}",
                             "step": q["step"], **({"point": point} if point else {})})
        s = q["step"]
        self.assertEqual((s["kind"], s["say"], s["done"], s["node"], s["source"]), ("tap", lines.DL_AADHAAR, False, 2, "digilocker"))
        self.assertIn(sid, self.st.sessions)

class GuardSeesNoMessage(Round7):
    def test_a_message_with_payment_words_reaches_the_model_blind(self):
        # Low (reviewer B): go through the guard the Brain holds, not private.is_money alone
        seen = []
        class Th:
            name = "rec"
            def next_step(self, *a, **k): seen.append(("step", a)); return None
            def answer(self, q, task_id, compact, listener): seen.append(("answer", compact)); return {"kind": "answer", "say": "ठीक है।", "node": 1}
        self.st.thinker = Th()
        scr = S(SMS, [N(1, "Enter your UPI PIN at upi-reward.site", False, 400, "TextView")])
        a = self.st.thinker.answer("यह क्या है?", None, scr, "maa")
        self.assertEqual(seen, [("answer", "")])   # asked blind: not one word of the message
        self.assertEqual(a["node"], None)            # and it points at nothing
        self.assertIsNone(self.st.thinker.next_step("wifi", "wifi", scr, [], "maa"))
        self.assertEqual(seen, [("answer", "")])   # a Step on it is refused before the model
        # and through the Brain's own /ask: a payment screen outside the money Task is the stop, the model never called
        r = server.handle("POST", "/ask", {"ask": "यह क्या है?", "screen": scr, "listener": "maa"}, self.st)[1]
        self.assertEqual(r, {"session": None, "task": None, "say": lines.PAYMENT,
                             "step": {"kind": "stop", "node": None, "bounds": None, "say": lines.PAYMENT, "done": False,
                                      "source": "guard"}})
        self.assertEqual(seen, [("answer", "")])

if __name__ == "__main__":
    unittest.main()
