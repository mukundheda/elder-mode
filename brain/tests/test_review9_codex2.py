"""Codex round 2 on the build 9 range (29 Nov). Four findings, each a break of a stated rule:
1. A yes crosses to a payee who only shares the first name (M1: the money goes only to the person she said yes to).
2. A Paid bubble with no date counted as today's proof (decision 87: "dated today").
3. The scam check spoke on a payment screen (the payment stop: nothing is said or pointed there but the stop line).
4. An unknown .site link was called "no common signs" (decision 91: an unknown link is a sign)."""
import unittest
from brain import lines, scam, upi
from test_upi import Base, GPAY, PERSON, AMOUNT, N, S, is_pay
from test_build9 import page, back, OLD
import test_build9_flows as flows

class Payee(Base):
    def to_amount(self):
        # Decision 88 (main, after round 8): once the pause Step is given, no visible amount screen gets Pay. So the yeses
        # here come before any pause: the name yes on the person page, the read-back answered on the amount screen.
        r = self.start(scr=PERSON); sid = r["session"]
        self.ask("हाँ", PERSON, session=sid)
        self.step(sid, AMOUNT(100)); self.ask("हाँ", AMOUNT(100), session=sid)
        self.assertNotIn("paused", self.st.sessions[sid]["goal"])
        return sid
    def test_full_name_on_the_amount_screen_keeps_the_yes(self):
        sid = self.to_amount()
        s = self.step(sid, AMOUNT(100))["step"]
        self.assertEqual((s["kind"], s["node"]), ("tap", 8))
    def test_only_the_first_name_on_the_amount_screen_never_points_at_pay(self):
        sid = self.to_amount()
        partial = S(GPAY, [N(2, "Paying Ramesh", False, 160, "TextView"), N(6, "₹100", True, 700, "EditText", desc="Amount"),
                           N(8, "", True, 1900, desc="Proceed to pay")])
        r = self.step(sid, partial)
        self.assertEqual((r["step"]["kind"], r["say"], r["step"]["bounds"]), ("stop", lines.UPI_PARTIAL_NAME, None))
        self.assertFalse(is_pay(r["step"], partial))
        self.assertNotIn(sid, self.st.sessions)
    def test_a_longer_name_is_another_person_too(self):
        self.assertFalse(upi._same_person("Ramesh Kumar Verma", "Ramesh Kumar"))
        self.assertFalse(upi._same_person("Ramesh", "Ramesh Kumar"))
        self.assertTrue(upi._same_person("RAMESH KUMAR", "Ramesh Kumar (RAMESH KUMAR)"))

class Dates(unittest.TestCase):
    def setUp(self):
        self._today = upi.today; upi.today = lambda: "29 nov"
        self.addCleanup(setattr, upi, "today", self._today)
    def test_an_undated_bubble_below_the_anchor_is_not_proof(self):
        before = upi.bubbles(page(OLD))
        self.assertFalse(upi.new_payment(before, page(OLD, "Payment to Ramesh\n₹100\nPaid"), 100))
        self.assertFalse(upi.new_payment([], page("Payment to Ramesh\n₹100\nPaid"), 100))
    def test_an_undated_bubble_is_not_the_stay_on_proof_either(self):
        self.assertFalse(upi._paid_bubble(page("Payment to Ramesh\n₹100\nPaid"), 100))
    def test_today_written_out_counts(self):
        for d in ("Paid • 29 Nov", "Paid • Today", "Paid • आज", "Paid • 29 Nov 2026"):
            self.assertTrue(upi.new_payment([], page(f"Payment to Ramesh\n₹100\n{d}"), 100), d)
            self.assertTrue(upi._paid_bubble(page(f"Payment to Ramesh\n₹100\n{d}"), 100), d)
    def test_another_day_never_counts(self):
        for d in ("Paid • 9 Nov", "Paid • 28 Nov", "Paid • Yesterday", "Paid • 29 Oct"):
            self.assertFalse(upi.new_payment([], page(f"Payment to Ramesh\n₹100\n{d}"), 100), d)

class Pause(Base):
    def test_undated_bubble_after_the_pause_is_not_done(self):
        r = self.start(scr=page(OLD)); sid = r["session"]
        self.ask("हाँ", page(OLD), session=sid); self.ask("हाँ", page(OLD), session=sid)
        r = self.step(sid, back(page(OLD, "Payment to Ramesh\n₹100\nPaid")))
        self.assertNotEqual(r["step"]["kind"], "done")

# Round 7 (decision 114): a browser page, not an SMS app (inside a message app payment words are the message's).
PAY_SCREEN = S("com.android.chrome", [N(2, "You won a prize! Pay ₹99 fee to claim at bit.ly/x9", False, 600, "TextView"),
                           N(3, "Pay ₹99", True, 900, "Button")])

class ScamOnPayment(flows.Base):
    def test_no_verdict_and_no_point_on_a_payment_screen(self):
        r = self.ask("yeh message asli hai?", PAY_SCREEN)
        self.assertEqual(r["say"], lines.PAYMENT)
        self.assertNotIn("point", r)
        self.assertEqual((r["step"] or {}).get("kind"), "stop")
        for w in (lines.SCAM_YES, lines.SCAM_LINK, lines.SCAM_NO_SIGNS):
            self.assertNotIn(w, r["say"])
    def test_mid_task_on_a_payment_screen_the_task_stops_with_no_verdict(self):
        r = self.ask("wifi chalu karo", S("com.android.settings", [N(1, "Network & internet", True, 400)]))
        r2 = self.ask("yeh message asli hai?", PAY_SCREEN, session=r["session"])
        self.assertEqual((r2["say"], r2["step"]["kind"]), (lines.PAYMENT, "stop"))
        self.assertNotIn("point", r2)
        self.assertNotIn(r["session"], self.st.sessions)
    def test_scam_check_itself_never_speaks_a_verdict_on_a_payment_screen(self):
        self.assertEqual(scam.check(PAY_SCREEN), (lines.PAYMENT, None))
    def test_a_gpay_payment_screen_in_a_live_upi_task_gets_no_verdict(self):
        upi_pay = S(GPAY, [N(2, "Paying Ramesh Kumar", False, 160, "TextView"), N(3, "Pay ₹100", True, 1900)])
        r = self.ask("yeh message asli hai?", upi_pay)
        self.assertEqual(r["say"], lines.PAYMENT); self.assertNotIn("point", r)

class Links(unittest.TestCase):
    def one(self, t):
        return scam.signals(S(flows.SMS, [N(1, t, False, 600)]))[0]
    def test_any_domain_is_a_link(self):
        for t in ["Verify at login-check.site", "open secure-kyc.app now", "go to sbi-help.online/x", "visit bank.xn--h2brj9c",
                  "click रिफंड.भारत", "see https://abc.website", "www.kyc-update.shop"]:
            self.assertIn("link", self.one(t), t)
    def test_known_domains_and_plain_words_are_not_links(self):
        for t in ["Your statement is ready at https://www.onlinesbi.sbi", "uidai.gov.in par dekhiye", "Rs.500 credited",
                  "Bill of Rs. 1,200.50 is due", "Maa, khana kha liya? Shaam ko phone karta hoon.Theek hai"]:
            self.assertNotIn("link", self.one(t), t)
    def test_a_tappable_label_with_any_ending_is_a_link(self):
        # a linked (tappable) label is a link whatever its ending; in plain text an unlisted ending is not (decision 94)
        s = S(flows.SMS, [N(1, "claim.reward-now.zzz", True, 600)])
        self.assertIn("link", scam.signals(s)[0])
        self.assertNotIn("link", self.one("claim.reward-now.zzz"))
    def test_a_site_link_alone_gets_the_link_line_not_no_signs(self):
        say, b = scam.check(S(flows.SMS, [N(1, "Verify at login-check.site", True, 600)]))
        self.assertEqual(say, lines.SCAM_LINK); self.assertEqual(b, [40, 600, 1000, 700])

if __name__ == "__main__":
    unittest.main()
