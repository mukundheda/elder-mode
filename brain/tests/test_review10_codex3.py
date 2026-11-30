"""Codex round 3 (29-30 Nov): two breaks of decision 93.
1. The scam check gave a verdict on a Google Pay person page that shows only "Pay": the Brain's payment test read text
   only, while the phone treats every screen of a UPI app as a payment screen. One shared test now: screen.is_money.
2. A bank sheet with no payee shown still got a Pay pointer: the whole payee must be SHOWN and match before any Pay."""
import unittest
from brain import lines, scam, screen, upi
from test_upi import Base, GPAY, PERSON, AMOUNT, N, S, SHEET, is_pay
import test_build9_flows as flows

LINK_PAGE = S(GPAY, [N(2, "Ramesh Kumar", False, 160, "TextView"), N(3, "Claim cashback at login-check.site", False, 900, "TextView"),
                     N(4, "Pay", True, 2000)])

class OneMoneyTest(unittest.TestCase):
    def test_every_upi_app_screen_is_money_even_with_no_payment_words(self):
        self.assertFalse(screen.is_payment(LINK_PAGE))   # the text-only test, unchanged
        self.assertTrue(screen.is_money(LINK_PAGE))
        self.assertTrue(screen.is_money(dict(LINK_PAGE, package="app.eldermode.pretendpay")))
        self.assertFalse(screen.is_money(S(flows.SMS, [N(1, "Claim at login-check.site", False, 600)])))
    def test_brain_and_upi_name_the_same_apps(self):
        self.assertEqual(screen.UPI_PACKAGES, set(upi.APPS))
    def test_scam_check_is_silent_on_any_upi_app_screen(self):
        self.assertEqual(scam.check(LINK_PAGE), (lines.PAYMENT, None))

class ScamOnUpiPage(flows.Base):
    def test_no_verdict_on_a_gpay_person_page_with_only_pay(self):
        r = self.ask("yeh message asli hai?", LINK_PAGE)
        self.assertEqual((r["say"], (r["step"] or {}).get("kind")), (lines.PAYMENT, "stop")); self.assertNotIn("point", r)
    def test_mid_upi_task_on_the_person_page_the_task_stops_with_no_verdict(self):
        r = self.ask("रमेश को 100 रुपये भेजने हैं", PERSON); sid = r["session"]
        r2 = self.ask("yeh message asli hai?", LINK_PAGE, session=sid)
        self.assertEqual((r2["say"], r2["step"]["kind"]), (lines.PAYMENT, "stop")); self.assertNotIn("point", r2)
        self.assertNotIn(sid, self.st.sessions)

NO_PAYEE_SHEET = S(GPAY, [n for n in SHEET(100)["nodes"] if n["id"] != 1])   # the bank and "Pay ₹100": no name anywhere

class PayeeShown(Base):
    def to_amount(self):
        # Decision 88 (main, after round 8): once the pause Step is given, no visible sheet gets Pay. So the yeses here
        # come before any pause: the name yes on the person page, the read-back answered on the amount screen.
        r = self.start(scr=PERSON); sid = r["session"]
        self.ask("हाँ", PERSON, session=sid)
        self.step(sid, AMOUNT(100)); self.ask("हाँ", AMOUNT(100), session=sid)
        self.assertNotIn("paused", self.st.sessions[sid]["goal"])
        return sid
    def test_a_sheet_with_no_payee_is_never_pointed_at(self):
        sid = self.to_amount()
        r = self.step(sid, NO_PAYEE_SHEET)
        self.assertEqual((r["step"]["kind"], r["say"], r["step"]["bounds"]), ("stop", lines.UPI_PARTIAL_NAME, None))
        self.assertFalse(is_pay(r["step"], NO_PAYEE_SHEET))
    def test_a_sheet_with_the_full_payee_is_pointed_at(self):
        sid = self.to_amount()
        sheet = SHEET(100)
        s = self.step(sid, sheet)["step"]
        self.assertEqual((s["kind"], s["node"]), ("tap", 9))
    def test_an_amount_screen_with_no_payee_never_points_at_proceed(self):
        sid = self.to_amount()
        bare = S(GPAY, [N(6, "₹100", True, 700, "EditText", desc="Amount"), N(8, "", True, 1900, desc="Proceed to pay")])
        r = self.step(sid, bare)
        self.assertEqual((r["step"]["kind"], r["say"]), ("stop", lines.UPI_PARTIAL_NAME))

if __name__ == "__main__":
    unittest.main()

class PretendPayWalk(Base):
    """Codex round 3 changed the Pretend Pay sheet: it shows the payee, so the practice walk still reaches done."""
    def test_follow_the_circle_and_say_haan_to_done(self):
        import json
        from pathlib import Path
        from brain import server
        d = json.loads((Path(server.HERE) / "static" / "pretend" / "screens.json").read_text().replace("{AMT}", "100"))
        cur = "pixel-home"; r = self.ask("रमेश को 100 रुपये भेजने हैं", d["screens"][cur]); sid = r["session"]; s = r["step"]
        path = [cur]
        for _ in range(20):
            if s["done"] or s["kind"] == "stop":
                break
            if s["kind"] == "question":
                s = self.ask("हाँ", d["screens"][cur], session=sid)["step"]; continue
            cur = d["next"][cur][next(iter(d["next"][cur]))] if s["kind"] == "shy" else d["next"][cur][str(s["node"])]
            path.append(cur); s = self.step(sid, d["screens"][cur])["step"]
        self.assertEqual(path, ["pixel-home", "pp-home", "pp-person", "pp-amount", "pp-amount-typed", "pp-sheet", "pp-pin", "pp-success"])
        self.assertTrue(s["done"])
