"""Build 11: Codex round 4 on build 10 (30 Nov). Decision 101."""
import unittest
from brain import digilocker
from test_build10_digilocker import DOC, HOME, Base

class CutOffTree(Base):
    """Round 4's next attack: the phone stops reading at 180 nodes. A cut-off screen is never the document: what was
    left out may be the box to type in or the "Get Document" button."""
    def test_a_truncated_document_view_is_not_proof(self):
        self.assertTrue(digilocker.is_document(DOC))
        self.assertFalse(digilocker.is_document(dict(DOC, truncated=True)))
    def test_a_truncated_document_view_never_ends_the_task_done(self):
        sid = self.ask("aadhaar download karna hai", HOME)["session"]
        r = self.step(sid, dict(DOC, truncated=True))
        self.assertFalse(r["step"]["done"])
        self.assertNotEqual(r["step"]["kind"], "done")

if __name__ == "__main__":
    unittest.main()


# --------------------------------------------------------------------------- finding 3: what she says
import json, re
from pathlib import Path
from brain import server

CASES = json.loads((Path(__file__).parent / "fixtures/speech-redact-cases.json").read_text())["cases"]
DIGIT = re.compile(r"[0-9०-९]")

class SpokenNumbers(Base):
    """Codex round 4 finding 3 (decision 97, 101): a number she says (an Aadhaar number, an OTP, a PIN) is kept and
    sent by the Brain only with its digits taken out, whatever the phone sent."""
    def setUp(self):
        super().setUp()
        seen = self.seen = []
        class Th(self.Th):
            def answer(self, ask, task_id, compact, listener):
                seen.append(ask); return {"kind": "cannot"}
        self.st.thinker = Th()

    def test_the_shared_cases(self):
        from brain import secret
        for c in CASES:
            self.assertEqual(secret.redact(c["text"], c["id"]), c["want"], c)

    def test_a_digilocker_ask_is_kept_without_the_number(self):
        r = self.ask("aadhaar download karna hai 1234 5678 9012", HOME)
        sess = self.st.sessions[r["session"]]
        self.assertFalse(DIGIT.search(sess["ask"]), sess["ask"])

    def test_a_short_otp_said_mid_task_never_reaches_the_model(self):
        sid = self.ask("aadhaar download karna hai", HOME)["session"]
        self.ask("482 aaya hai, ab kya karun", HOME, session=sid)
        self.assertTrue(self.seen)
        self.assertFalse(any(DIGIT.search(a) for a in self.seen), self.seen)

    def test_mid_digilocker_task_on_another_screen_a_short_number_still_goes(self):
        # The Task, not only the screen, says she is in DigiLocker: the home screen is not DigiLocker's.
        sid = self.ask("aadhaar download karna hai", HOME_SCREEN_X)["session"]
        self.ask("482 aaya hai, ab kya karun", HOME_SCREEN_X, session=sid)
        self.assertTrue(self.seen)
        self.assertFalse(any(DIGIT.search(a) for a in self.seen), self.seen)

    def test_the_phones_digilocker_mark_masks_her_words_with_no_task(self):
        # DigiLocker in split screen under another app: the phone marks the dump "idApp".
        scr = dict(HOME_SCREEN_X, package="com.android.chrome", idApp=True)
        self.ask("482 aaya hai, ye kya hai", scr)
        self.assertTrue(self.seen)
        self.assertFalse(any(DIGIT.search(a) for a in self.seen), self.seen)

    def test_a_spoken_aadhaar_number_with_no_task_never_reaches_the_model_or_the_log(self):
        body = {"ask": "mera aadhaar number 1234 5678 9012 hai, ye kya hai", "screen": HOME_SCREEN_X, "listener": "maa",
                "consent": True}
        server.handle("POST", "/ask", body, self.st)
        self.assertTrue(self.seen)
        self.assertFalse(any(DIGIT.search(a) for a in self.seen), self.seen)
        rows = [json.loads(l) for l in self.st.feedback.path.read_text().splitlines()]
        self.assertEqual([r["kind"] for r in rows], ["cantdo"])
        self.assertFalse(DIGIT.search(rows[0]["ask"]), rows)

    def test_a_done_digilocker_task_keeps_no_digit_for_its_feedback(self):
        body = {"ask": "aadhaar download karna hai 48", "screen": HOME, "listener": "maa", "consent": True}
        sid = server.handle("POST", "/ask", body, self.st)[1]["session"]
        r = self.step(sid, DOC)
        self.assertTrue(r["step"]["done"])
        self.assertFalse(DIGIT.search(self.st.ended[sid]["ask"]), self.st.ended[sid])
        server.handle("POST", "/feedback", {"session": sid, "answer": "nahi 1234"}, self.st)
        rows = [json.loads(l) for l in self.st.feedback.path.read_text().splitlines()]
        self.assertTrue(rows)
        self.assertFalse(any(DIGIT.search(r["ask"]) for r in rows), rows)

    def test_a_money_ask_keeps_its_amount(self):
        from test_upi import HOME as GP_HOME
        r = self.ask("Ramesh Kumar ko 500 rupaye bhejo", GP_HOME)
        self.assertEqual(self.st.sessions[r["session"]]["goal"]["amount"], 500)


HOME_SCREEN_X = {"package": "com.google.android.apps.nexuslauncher", "nodes": [], "device": {"wifiConnected": True}}


@unittest.skipUnless((Path(__file__).parents[2] / "android").exists(), "the phone's source is not in the docker image")
class PhoneSpeech(unittest.TestCase):
    KT = Path(__file__).parents[2] / "android/app/src/main/java/app/eldermode"
    def test_every_request_with_her_words_redacts_them_first(self):
        src = (self.KT / "HelperService.kt").read_text()
        self.assertRegex(src, r"brain\.ask\(said, ")
        self.assertIn("val said = Secrets.redactSpeech(text, ", src)
        self.assertRegex(src, r"brain\.feedback\(sid, Secrets\.redactSpeech\(text, true\), ")
        # no other request carries her words
        self.assertEqual(len(re.findall(r"brain\.(ask|feedback)\(", src)), 2)
    def test_phone_and_brain_share_the_secret_words(self):
        from brain import secret
        kt = (self.KT / "Secrets.kt").read_text()
        words = set(re.findall(r'"([^"]+)"', re.search(r"WORDS = listOf\((.+?)\)", kt, re.S).group(1)))
        self.assertEqual(words, set(secret.WORDS))


@unittest.skipUnless((Path(__file__).parents[2] / "android").exists(), "the phone's source is not in the docker image")
class PhoneCapture(unittest.TestCase):
    """Codex round 4 finding 2 (decision 97, 101): a screenshot is checked again AFTER it is taken. The decision itself is
    unit tested on the JVM (CaptureTest.kt); these hold that every screenshot goes through it."""
    KT = Path(__file__).parents[2] / "android/app/src/main/java/app/eldermode"
    def test_one_place_takes_screenshots(self):
        hits = {f.name: f.read_text().count("takeScreenshot(") for f in self.KT.glob("*.kt")}
        self.assertEqual({k: v for k, v in hits.items() if v}, {"Capture.kt": 1})
    def test_share_and_family_go_through_it(self):
        # the check run before AND after the picture is the whole privacy check of each: Share's private screen, and
        # Family's paused() (lock screen, private screen, password box)
        self.assertIn("Capture.take(svc, { ScreenReader.isPrivate(ScreenReader.dump(svc)) })", (self.KT / "Share.kt").read_text())
        fam = (self.KT / "Family.kt").read_text()
        self.assertIn("Capture.take(svc, { paused() != null })", fam)
        self.assertIn('if (ScreenReader.isPrivate(dump)) return "payment"', fam)
    def test_the_check_runs_again_after_the_picture_and_the_screen_must_not_have_moved(self):
        src = (self.KT / "Capture.kt").read_text()
        self.assertIn("verdict(g0, svc.screenGen, false, blocked())", src)
        hs = (self.KT / "HelperService.kt").read_text()
        # the first thing the event handler does: any window change, and a new screen in any app but Helper's own
        self.assertRegex(hs, r"fun onAccessibilityEvent\(e: AccessibilityEvent\) \{\s+if \(e\.eventType == AccessibilityEvent\.TYPE_WINDOWS_CHANGED \|\|\s+\(e\.eventType == AccessibilityEvent\.TYPE_WINDOW_STATE_CHANGED && e\.packageName\?\.toString\(\) != packageName\)\) screenGen\+\+")
