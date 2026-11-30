"""Review round 6, reviewer B's Brain test gaps (decision 112(c)). Each test here kills a mutation that survived the
whole suite in round 6 (B1, B5, B7, B8, B11, the scam point; S2 lives in fixtures/speech-redact-cases.json).
Every Step is pinned whole: (kind, say, done, node)."""
import json, os, tempfile, unittest
from pathlib import Path
from unittest import mock
from brain import feedback, lines, secret, server
from test_review13_round6 import R6, P, PP, out
from test_upi import N, S

LAUNCHER = "com.google.android.apps.nexuslauncher"
SMS = "com.google.android.apps.messaging"
OFF = {"wifiOn": False, "wifiConnected": False}   # so a Wi-Fi Task (the controls) does not end done on its first look
HOME_SCREEN = {**S(LAUNCHER, [N(1, "", True, 1500, desc="DigiLocker"), N(2, "", True, 1300, desc="Google Pay"),
                              N(3, "", True, 1100, desc="Photos")]), "device": OFF}
# An ordinary screen: not money, not ID. Only the Task makes a question here blind.
SMS_SCREEN = {**S(SMS, [N(2, "Sunita", False, 140, "TextView"), N(4, "कल शाम मंदिर चलेंगे?", True, 600, "TextView")]), "device": OFF}
STOP_UNCHECKED = ("stop", lines.UPI_AMOUNT_UNCHECKED, False, None)


class TwoAmountsOnOneSheet(R6):
    """B11, decision 106 cost (d): two different readable figures on one sheet are an amount Helper cannot check.
    Whichever comes first, it stops and never points at Pay (the mutation took the first figure as the amount)."""
    SHEETS = {
        "two fields, hers first, plain Pay": P([N(1, "Paying Ramesh Kumar", False, 1200, "TextView"), N(2, "₹100", False, 1300, "TextView"),
                                                N(3, "₹500", False, 1400, "TextView"), N(9, "Pay", True, 1900)]),
        "two fields, hers second, plain Pay": P([N(1, "Paying Ramesh Kumar", False, 1200, "TextView"), N(2, "₹500", False, 1300, "TextView"),
                                                 N(3, "₹100", False, 1400, "TextView"), N(9, "Pay", True, 1900)]),
        "Pay ₹100 beside a ₹500 field": P([N(1, "Paying Ramesh Kumar", False, 1200, "TextView"), N(9, "Pay ₹100", True, 1300),
                                           N(3, "₹500", False, 1400, "TextView")]),
    }
    def test_two_different_amounts_stop_after_both_yeses(self):
        for k, scr in self.SHEETS.items():
            sid = self.both_yeses_pp()
            r = self.step(sid, scr)
            self.assertEqual(out(r["step"]), STOP_UNCHECKED, k)
            self.assertNotIn(sid, self.st.sessions, k)
    def test_control_the_same_sheet_with_one_amount_points_at_pay(self):
        # the stop above comes from the second figure, not from anything else on the sheet
        sid = self.both_yeses_pp()
        scr = P([N(1, "Paying Ramesh Kumar", False, 1200, "TextView"), N(9, "Pay ₹100", True, 1300)])
        self.assertEqual(out(self.step(sid, scr)["step"]), ("tap", lines.upi_pay("Pay ₹100", "maa"), False, 9))


class ZeroInTheAmountBox(R6):
    """B8: "₹0" in the amount box is the empty box (the same rule as upi._typed, and round 5's empty-box cases), so
    Helper says "type 100", never "it says 0, erase it". Not written in a decision: a rule of round 5's code and tests."""
    def test_a_box_showing_zero_is_empty(self):
        sid = self.both_yeses_pp()
        scr = P([N(2, "Paying Ramesh Kumar", False, 160, "TextView"), N(6, "₹0", True, 700, "EditText", desc="Amount"),
                 N(8, "", True, 1900, desc="Proceed to pay")])
        self.assertEqual(out(self.step(sid, scr)["step"]), ("tap", lines.upi_type_amount(100), False, 6))


class Recorder:
    """Records what the model was given; never raises (a raise is swallowed upstream and could never fail a test)."""
    name = "fake"
    def __init__(self):
        self.answers, self.steps = [], []
    def next_step(self, task_id, ask, compact, history, listener="maa"):
        self.steps.append((task_id, compact)); return None
    def answer(self, question, task_id, compact, listener="maa"):
        self.answers.append((task_id, compact))
        return {"kind": "answer", "say": "यह एक संदेश है।", "node": 4}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.th = Recorder()
        self.st = server.State(thinker=self.th, cap_path=self.tmp / "cap.json")
        self.st.feedback = feedback.Log(self.tmp / "f.jsonl")
        self.st.log = self.tmp / "steps.jsonl"
    def ask(self, text, scr, session=None):
        body = {"ask": text, "screen": scr, "listener": "maa"}
        if session: body["session"] = session
        return server.handle("POST", "/ask", body, self.st)[1]
    def step(self, sid, scr):
        return server.handle("POST", "/step", {"session": sid, "screen": scr}, self.st)[1]


class DigiLockerAskWithNoSecretWord(Base):
    """B1, decision 101(c): every digit of her words goes in the DigiLocker Task, the first Ask too, before the Task
    exists and before she is in DigiLocker. Every earlier test said "aadhaar" (a secret word), which hid the clause."""
    def test_her_first_digilocker_ask_from_home_is_masked(self):
        for said, kept in [("digilocker kholo 4829", "digilocker kholo ••••"),
                           ("डिजीलॉकर खोलो, 4829 आया है", "डिजीलॉकर खोलो, •••• आया है")]:
            self.assertFalse(secret.names_secret(said), said)   # the premise: no secret word in it
            r = self.ask(said, HOME_SCREEN)
            self.assertEqual(r["task"], "digilocker", said)
            self.assertEqual(self.st.sessions[r["session"]]["ask"], kept)
            self.assertNotIn("4829", json.dumps(r, ensure_ascii=False))
            self.assertNotIn("4829", self.st.log.read_text())
    def test_control_the_same_digits_in_an_ordinary_ask_stay(self):
        # outside DigiLocker, with no secret word, a short number is kept (an amount needs it): the masking above is the Task's
        r = self.ask("wifi 4829 chalu karo", HOME_SCREEN)
        self.assertEqual(self.st.sessions[r["session"]]["ask"], "wifi 4829 chalu karo")


class BlindInTheTask(Base):
    """B7, decision 97 and 104: a question in the money or DigiLocker Task is answered blind, on ANY screen, an ordinary
    one too (an SMS screen she opened mid-Task): the model gets no screen and its answer points at nothing."""
    def test_a_question_mid_task_on_an_ordinary_screen_is_blind(self):
        for start, t in [("digilocker kholo", "digilocker"), ("रमेश को 100 रुपये भेजने हैं", "upi")]:
            self.th.answers.clear()
            sid = self.ask(start, HOME_SCREEN)["session"]
            r = self.ask("yeh kya hai?", SMS_SCREEN, session=sid)
            self.assertEqual(self.th.answers, [(t, "")], t)
            # round 7 (decision 113(d)): the Step for this screen (an SMS app: Home), never "resume"
            self.assertEqual((r["session"], r["step"]["kind"], r["step"]["say"], r["step"]["node"]), (sid, "home", lines.GO_HOME, None), t)
            self.assertNotIn("point", r, t)
    def test_control_with_no_task_the_same_question_sees_the_screen_and_points(self):
        r = self.ask("yeh kya hai?", SMS_SCREEN)
        self.assertEqual(len(self.th.answers), 1)
        self.assertIn("मंदिर", self.th.answers[0][1])
        self.assertEqual(r["point"], SMS_SCREEN["nodes"][1]["bounds"])


class NoDumpInTheBlindTasks(Base):
    """B5, decision 104: DUMP_DIR keeps no screen of the money or DigiLocker Task, a plain one too."""
    def dumps(self, d):
        return sorted(p.name for p in d.glob("*.json")) if d.exists() else []
    def test_a_plain_screen_in_the_money_or_digilocker_task_is_not_saved(self):
        d = self.tmp / "dumps"
        with mock.patch.dict(os.environ, {"DUMP_DIR": str(d)}):
            for start in ("digilocker kholo", "रमेश को 100 रुपये भेजने हैं"):
                sid = self.ask(start, HOME_SCREEN)["session"]
                self.step(sid, SMS_SCREEN)
                self.step(sid, HOME_SCREEN)
                self.assertEqual(self.dumps(d), [], start)
            # control: another Task on the same plain screens is saved, one file per Step
            sid = self.ask("wifi chalu karo", HOME_SCREEN)["session"]
            self.step(sid, SMS_SCREEN)
            self.assertEqual(len(self.dumps(d)), 2)


class PretendScamPoint(unittest.TestCase):
    """Decision 91/103: on Pretend Messages the guide points at the link itself (the tappable "kyc-update-help.site"),
    not at the whole message that quotes it. Before round 6b the test asked only that some point exists."""
    def test_the_point_is_the_link_node(self):
        d = json.loads((Path(server.HERE) / "static" / "pretend" / "screens.json").read_text())["screens"]["pm-scam"]
        tmp = Path(tempfile.mkdtemp())
        st = server.State(thinker=Recorder(), cap_path=tmp / "cap.json")
        st.feedback = feedback.Log(tmp / "f.jsonl"); st.log = tmp / "steps.jsonl"
        r = server.handle("POST", "/ask", {"ask": "यह मैसेज असली है?", "screen": d, "listener": "maa"}, st)[1]
        link = [n for n in d["nodes"] if n["click"] and n["text"] == "kyc-update-help.site"]
        self.assertEqual(len(link), 1)
        self.assertEqual(r["point"], link[0]["bounds"])

if __name__ == "__main__":
    unittest.main()
