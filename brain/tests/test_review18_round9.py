"""Review round 9, reviewer B Finding 1 (decision 117).
117(a) the "money did not go" stop needs a receipt for her confirmed payee and amount, as done does (the same reading as
       success_proof: one payee line, the whole name word for word, every rupee figure her amount). Another person's
       or another amount's failed receipt is not proof: the looking line, and after three looks "not seen".
117(b) a month word right beside a masked run with no day number ("Oct ••••", what the phone sends for "Oct 12 2026")
       blocks done. A day beside the month ("29 Nov ••••", "Nov 29, ••••") is still read, so today still gets through.
Every money Step is pinned whole: (kind, say, done, node)."""
import re, unittest
from brain import lines, upi
from test_upi import N
from test_review13_round6 import P, SUCCESS, out
from test_review15_round7 import Round7, LOOKING, DONE

FAILED_STOP = ("stop", lines.UPI_FAILED, False, None)
NOT_SEEN = ("stop", lines.UPI_NOT_SEEN, False, None)
HERS = {"confirmed": ["Ramesh Kumar", 100]}

# The phone masks every run of 4+ digits in a UPI app (ScreenReader.kt DIGIT_RUN, copied as reviewer B copied it).
DIGIT_RUN = re.compile(r"[0-9०-९](?:[ \-]?[0-9०-९]){3,}")
def mask(t):
    return DIGIT_RUN.sub("••••", t)

def failed(amount="₹100", payee="Payment to Ramesh Kumar", words="Payment failed", extra=()):
    nodes = [N(1, amount, False, 400, "TextView"), N(2, words, False, 450, "TextView")]
    if payee:
        nodes.append(N(3, payee, False, 500, "TextView"))
    return P(nodes + list(extra) + [N(6, "Done", True, 1900)])

class FailedNeedsHerPayment(Round7):
    def assert_not_proof(self, scr, why):
        sid = self.to_pin()
        for _ in range(upi.LOOKS):
            self.assertEqual(out(self.step(sid, scr)["step"]), LOOKING, why)
            self.assertIn(sid, self.st.sessions, why)
        self.assertEqual(out(self.step(sid, scr)["step"]), NOT_SEEN, why)
        self.assertNotIn(sid, self.st.sessions, why)

    def test_reviewer_b_old_failed_receipt_of_another_person_and_amount(self):
        # the probe: History -> an old row's detail, Suresh Sharma ₹500, as the phone sends its date
        for date in ("", mask("12-10-2026"), mask("Oct 12 2026"), mask("12 Oct 2026")):
            extra = [N(4, date, False, 600, "TextView")] if date else []
            self.assert_not_proof(failed("₹500", "Paid to Suresh Sharma", extra=extra), date or "undated")

    NOT_HERS = {
        "another person, her amount": failed(payee="Payment to Suresh Sharma"),
        "her person, another amount": failed(amount="₹500"),
        "part of her person's name": failed(payee="Payment to Ramesh"),
        "two figures, one not hers": failed(extra=[N(4, "₹500", False, 550, "TextView")]),
        "Rs figure not hers": failed(amount="Rs 500"),
        "no payee line": failed(payee=None),
        "no figure": failed(amount=""),
        "two payee lines": failed(extra=[N(4, "Payment to Ramesh Kumar", False, 550, "TextView")]),
        "a failed row in History": P([N(1, "History", False, 100, "TextView"), N(2, "₹100", False, 300, "TextView"),
                                      N(3, "Payment failed", False, 350, "TextView"), N(4, "Payment to Ramesh Kumar", False, 400, "TextView")]),
        "another day's failed receipt": failed(extra=[N(4, "12 Oct", False, 600, "TextView")]),
    }
    def test_not_her_payment_is_not_proof(self):
        for why, scr in self.NOT_HERS.items():
            self.assert_not_proof(scr, why)

    HERS_FAILED = {
        "failed, Payment to": failed(),
        "failed, Paid to": failed(payee="Paid to Ramesh Kumar"),
        "pending": failed(words="Payment pending"),
        "transaction failed, Rs": failed(amount="Rs 100", words="Transaction failed"),
        "unsuccessful, dated today as the phone sends it": failed(words="Payment unsuccessful",
                                                                  extra=[N(4, mask("29 Nov 2026, 10:45 am"), False, 600, "TextView")]),
        "payee and amount in one desc": P([N(1, "", False, 400, "TextView", desc="Payment failed\n₹100\nPayment to Ramesh Kumar"),
                                           N(6, "Done", True, 1900)]),
    }
    def test_her_payment_failed_is_said(self):
        for why, scr in self.HERS_FAILED.items():
            sid = self.to_pin()
            self.assertEqual(out(self.step(sid, scr)["step"]), FAILED_STOP, why)
            self.assertNotIn(sid, self.st.sessions, why)

    def test_a_not_hers_failed_receipt_then_hers(self):
        # a look spent on another person's failed receipt does not stop her own failed receipt being said next
        sid = self.to_pin()
        self.assertEqual(out(self.step(sid, failed("₹500", "Paid to Suresh Sharma"))["step"]), LOOKING)
        self.assertEqual(out(self.step(sid, failed())["step"]), FAILED_STOP)
        self.assertNotIn(sid, self.st.sessions)

    def test_success_still_done(self):
        sid = self.to_pin()
        self.assertEqual(out(self.step(sid, SUCCESS())["step"]), DONE)

def dated(line):
    return SUCCESS(extra=[N(5, line, False, 600, "TextView")])

class MonthBesideMask117b(Round7):
    # as the phone sends them: a month word, then the masked day-and-year with no day number left to read
    BLOCK = ["Oct ••••", "Nov ••••", "October ••••", "Oct-••••", "Oct ••••, 10:45 am", "Paid on Nov •••• at 10:45 am",
             "नवंबर ••••", "Sept ••••", "Dec. ••••"]
    SENT_FROM = ["Oct 12 2026", "Nov 28 2026", "Nov 29 2026", "Oct 12 2026, 10:45 am"]
    TODAY = ["29 Nov ••••", "29 Nov ••••, 10:45 am", "Nov 29, ••••", "29th Nov ••••", "29-Nov-••••", "29Nov••••",
             "29 नवम्बर ••••", "UPI ref ••••"]
    NOT_A_MONTH = ["Janta Bank ••••", "Mark ••••", "Mayur ••••", "Decent ••••", "Account ••••", "Octopus ••••"]

    def test_the_phone_masks_these_to_a_month_beside_a_mask(self):
        self.assertEqual([mask(x) for x in self.SENT_FROM], ["Oct ••••", "Nov ••••", "Nov ••••", "Oct ••••, 10:45 am"])

    def test_a_month_beside_a_mask_blocks_done(self):
        for line in self.BLOCK + [mask(x) for x in self.SENT_FROM]:
            self.assertFalse(upi.only_today(line), line)
            self.assertFalse(upi.success_proof(dated(line), HERS), line)
            sid = self.to_pin()
            self.assertEqual(out(self.step(sid, dated(line))["step"]), LOOKING, line)
            self.assertIn(sid, self.st.sessions, line)

    def test_a_day_beside_the_month_still_reads_today(self):
        for line in self.TODAY:
            self.assertTrue(upi.only_today(line), line)
            sid = self.to_pin()
            r = self.step(sid, dated(line))
            self.assertEqual(out(r["step"]), DONE, line)
            self.assertNotIn(sid, self.st.sessions, line)

    def test_a_word_that_only_starts_like_a_month_is_not_a_month(self):
        for line in self.NOT_A_MONTH:
            self.assertTrue(upi.only_today(line), line)
            self.assertTrue(upi.success_proof(dated(line), HERS), line)

if __name__ == "__main__":
    unittest.main()
