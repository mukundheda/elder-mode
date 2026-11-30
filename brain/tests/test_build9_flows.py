"""Build 9 (Mukund, 29 Nov, relayed by sales main): "is this message real?" (scam check). A link is never tapped and
never circled as a button: the guide points at it while Helper speaks. (WhatsApp screen share: on hold, 29 Nov.)"""
import tempfile, unittest
from pathlib import Path
from brain import feedback, lines, scam, server, task

SMS = "com.google.android.apps.messaging"
WA = "com.whatsapp"
def N(i, text="", click=False, y=0, cls="TextView", desc=""):
    return {"id": i, "text": text, "desc": desc, "cls": cls, "viewId": "", "click": click, "bounds": [40, y, 1000, y + 100]}
def S(pkg, nodes): return {"package": pkg, "nodes": nodes, "device": {"wifiConnected": True}}

LOTTERY = S(SMS, [N(1, "VK-LOTTRY", False, 120), N(2, "Congratulations! You won Rs 25,00,000 in KBC lottery. Claim now", False, 600),
                  N(3, "bit.ly/kbc2511", True, 700, "TextView"), N(4, "Share OTP 482913 to receive the prize", False, 800)])
KYC = S(WA, [N(1, "+91 98765 43210", False, 120), N(2, "Dear customer your KYC is pending. Account will be blocked today.", False, 600),
             N(3, "http://sbi-kyc-update.co/x", True, 700)])
MOM = S(WA, [N(1, "Rahul", False, 120), N(2, "Maa, khana kha liya? Shaam ko phone karta hoon", False, 600)])

class Base(unittest.TestCase):
    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        # Round 5 (F8): recorded, not raised (_talk swallowed the raise, so it could never fail a test).
        answers = self.thinker_answers = []
        self.addCleanup(lambda: self.assertEqual(answers, [], "the scam verdict never comes from the model"))
        class Th:
            name = "fake"
            def next_step(self, *a, **k): return None
            def answer(self, *a, **k): answers.append(a); return {"kind": "answer", "say": "यह असली संदेश है।", "node": None}
        self.st = server.State(thinker=Th(), cap_path=tmp / "cap.json")
        self.st.feedback = feedback.Log(tmp / "f.jsonl")
    def ask(self, text, scr, session=None):
        body = {"ask": text, "screen": scr, "listener": "maa"}
        if session: body["session"] = session
        return server.handle("POST", "/ask", body, self.st)[1]
    def step(self, sid, scr):
        return server.handle("POST", "/step", {"session": sid, "screen": scr}, self.st)[1]

class ScamWords(unittest.TestCase):
    def test_asks(self):
        for a in ["yeh message asli hai?", "ye message sach hai kya", "kya yeh fraud hai", "यह मैसेज असली है?", "scam to nahi hai"]:
            self.assertEqual(task.task_from_ask(a), "scam", a)

class ScamCheck(Base):
    def test_lottery_with_link_and_otp_is_a_scam_and_points_at_the_link(self):
        r = self.ask("yeh message asli hai?", LOTTERY)
        self.assertIsNone(r["step"]); self.assertIsNone(r["session"])
        self.assertIn(lines.SCAM_YES, r["say"]); self.assertIn("OTP", r["say"])
        self.assertEqual(r["point"], [40, 700, 1000, 800])   # the link: the guide points, no Circle to press
        for d in ("482913", "2500000", "25,00,000"):
            self.assertNotIn(d, r["say"])
    def test_kyc_block_threat_is_a_scam(self):
        r = self.ask("ye message sach hai kya", KYC)
        self.assertIn(lines.SCAM_YES, r["say"]); self.assertIn("KYC", r["say"])
        self.assertNotIn("98765", r["say"])
    def test_family_message_is_not_called_safe_only_no_signs(self):
        r = self.ask("yeh message asli hai?", MOM)
        self.assertEqual(r["say"], lines.SCAM_NO_SIGNS); self.assertNotIn("point", r)
    def test_signals(self):
        self.assertEqual(set(scam.signals(LOTTERY)[0]), {"prize", "link", "otp"})
        self.assertEqual(set(scam.signals(KYC)[0]), {"kyc", "link", "urgent"})
        self.assertEqual(scam.signals(MOM)[0], [])
    def test_a_known_bank_link_alone_is_not_a_short_link(self):
        s = S(SMS, [N(1, "Your statement is ready at https://www.onlinesbi.sbi", False, 600)])
        self.assertEqual(scam.signals(s)[0], [])
    def test_a_bank_otp_that_says_do_not_share_is_not_a_scam(self):
        bank = S(SMS, [N(1, "AX-SBIOTP", False, 120), N(2, "•••• is your OTP for login. Do not share it with anyone. -SBI", False, 600)])
        self.assertEqual(scam.signals(bank)[0], [])
        self.assertEqual(self.ask("yeh message asli hai?", bank)["say"], lines.SCAM_NO_SIGNS)
    def test_never_speaks_or_points_on_a_payment_screen(self):
        # Codex round 2 (decision 93): this test used to assert the verdict was spoken here; only the payment stop is
        # Round 7 (decision 114): a browser page; inside an SMS app the same words get their verdict (test_review15_round7)
        pay = S("com.android.chrome", [N(2, "You won a prize! Pay ₹99 fee to claim at bit.ly/x9", False, 600), N(3, "Pay ₹99", True, 900, "Button")])
        r = self.ask("yeh message asli hai?", pay)
        self.assertEqual(r["say"], lines.PAYMENT); self.assertNotIn("point", r); self.assertNotIn(lines.SCAM_YES, r["say"])
    def test_mid_task_the_check_still_answers(self):
        r = self.ask("wifi chalu karo", S("com.android.settings", [N(1, "Network & internet", True, 400)]))
        r2 = self.ask("yeh message asli hai?", LOTTERY, session=r["session"])
        self.assertIn(lines.SCAM_YES, r2["say"])

if __name__ == "__main__":
    unittest.main()
