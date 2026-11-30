"""Build 12 (overnight, 30 Nov): the Pretend phone gets "Pretend Messages", so a judge can try the scam check (flow 2)
without a phone, the way Pretend Pay and Pretend Locker carry flows 1 and 3. Two sample messages, made up: one with the
signs of a scam, one ordinary. No real bank, company or person is named."""
import json, re, tempfile, unittest
from pathlib import Path
from brain import feedback, lines, screen, server

D = json.loads((Path(server.HERE) / "static" / "pretend" / "screens.json").read_text())
SCR = D["screens"]

class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        # Round 5 (F8): recorded, not raised (the stepper and _talk swallowed a raise, so it could never fail a test).
        calls = self.thinker_calls = []
        self.addCleanup(lambda: self.assertEqual(calls, [], "the scam check never asks the thinker"))
        class Th:
            name = "fake"
            def next_step(self, *a, **k): calls.append(("next_step", a)); return None
            def answer(self, *a, **k): calls.append(("answer", a)); return {"kind": "answer", "say": "यह असली है।", "node": None}
        self.st = server.State(thinker=Th(), cap_path=self.tmp / "cap.json")
        self.st.feedback = feedback.Log(self.tmp / "f.jsonl")
        self.st.log = self.tmp / "steps.jsonl"
    def ask(self, text, scr):
        return server.handle("POST", "/ask", {"ask": text, "screen": scr, "listener": "maa"}, self.st)[1]

class PretendMessages(Base):
    def test_home_opens_pretend_messages_and_its_two_messages(self):
        home = {n["text"]: n["id"] for n in SCR["pixel-home"]["nodes"]}
        self.assertIn("Pretend Messages", home)
        first = D["next"]["pixel-home"][str(home["Pretend Messages"])]
        self.assertEqual(first, "pm-list")
        rows = [n for n in SCR["pm-list"]["nodes"] if n["click"]]
        opened = {D["next"]["pm-list"][str(n["id"])] for n in rows if str(n["id"]) in D["next"]["pm-list"]}
        self.assertEqual(opened, {"pm-scam", "pm-safe"})
        for k in ["pm-list", "pm-scam", "pm-safe"]:
            self.assertEqual(SCR[k]["package"], "app.eldermode.pretendmessages", k)

    def test_the_scam_sample_gets_the_scam_verdict_with_its_reasons_and_a_point(self):
        r = self.ask("यह मैसेज असली है?", SCR["pm-scam"])
        self.assertEqual((r["task"], r["step"], r["session"]), ("scam", None, None))
        self.assertTrue(r["say"].startswith(lines.SCAM_YES), r["say"])
        for k in ["kyc", "link", "urgent"]:
            self.assertIn(lines.SCAM_WHY[k], r["say"], k)
        self.assertTrue(r.get("point"), r)   # the guide points at the link

    def test_the_ordinary_sample_gets_no_common_signs_never_this_is_real(self):
        r = self.ask("यह मैसेज असली है?", SCR["pm-safe"])
        self.assertEqual((r["task"], r["step"], r["say"]), ("scam", None, lines.SCAM_NO_SIGNS))

    def test_the_samples_name_no_real_bank_or_company_and_hold_no_number(self):
        text = " ".join(n["text"] + " " + n["desc"] for k in ["pm-list", "pm-scam", "pm-safe"] for n in SCR[k]["nodes"]).lower()
        for real in ["sbi", "hdfc", "icici", "axis", "kotak", "paytm", "phonepe", "google", "amazon", "airtel", "jio", "uidai"]:
            self.assertNotIn(real, text)
        self.assertNotRegex(text, r"\d{4}")
        self.assertFalse(screen.is_money(SCR["pm-scam"]))

    def test_the_page_offers_the_scam_ask_as_a_chip(self):
        html = (Path(server.HERE) / "static" / "pretend.html").read_text()
        self.assertRegex(html, r'<span class="chip">यह मैसेज असली है\?</span>')

if __name__ == "__main__":
    unittest.main()
