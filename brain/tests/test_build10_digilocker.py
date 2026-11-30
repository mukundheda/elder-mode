"""Build 10 (Mukund, 29 Nov): DigiLocker, "download my Aadhaar". Helper points, she presses; she types the mobile number,
the OTP and the PIN herself; Helper never reads, says, stores or sends them, nor anything the document says. Done only
from proof: the Aadhaar document is open."""
import json, os, tempfile, unittest
from pathlib import Path
from brain import digilocker, feedback, lines, server, task

DL = "com.digilocker.android"
LAUNCHER = "com.google.android.apps.nexuslauncher"
def N(i, text="", click=False, y=0, cls="TextView", desc=""):
    return {"id": i, "text": text, "desc": desc, "cls": cls, "viewId": "", "click": click, "bounds": [40, y, 1000, y + 100]}
def S(pkg, nodes): return {"package": pkg, "nodes": nodes, "device": {"wifiConnected": True}}

HOME_SCREEN = S(LAUNCHER, [N(1, "", True, 1500, desc="DigiLocker"), N(2, "", True, 1300, desc="Photos")])
WELCOME = S(DL, [N(1, "DigiLocker", False, 200), N(2, "Sign In", True, 1900, "Button"), N(3, "Create Account", True, 2050, "Button")])
ID_EMPTY = S(DL, [N(1, "Sign In", False, 200), N(2, "", True, 500, "EditText", desc="Enter Mobile / Aadhaar / Username"),
                  N(3, "Next", True, 1900, "Button")])
ID_TYPED = S(DL, [N(1, "Sign In", False, 200), N(2, "••••", True, 500, "EditText", desc="Enter Mobile / Aadhaar / Username"),
                  N(3, "Next", True, 1900, "Button")])
OTP_EMPTY = S(DL, [N(1, "Enter the OTP sent to your mobile ••••", False, 300), N(2, "", True, 500, "EditText", desc="Enter OTP"),
                   N(3, "Verify", True, 1900, "Button"), N(4, "Resend OTP", True, 2050)])
OTP_TYPED = S(DL, [N(1, "Enter the OTP sent to your mobile ••••", False, 300), N(2, "••••", True, 500, "EditText", desc="Enter OTP"),
                   N(3, "Verify", True, 1900, "Button"), N(4, "Resend OTP", True, 2050)])
PIN = {"package": DL, "pin": True, "nodes": [], "device": {}}
PIN_WORDS = S(DL, [N(1, "Enter 6 digit Security PIN", False, 300), N(2, "", True, 500, "EditText")])
HOME = S(DL, [N(1, "Home", False, 200), N(2, "Issued Documents", True, 600), N(3, "Search Documents", True, 750),
              N(4, "Home", True, 2200), N(5, "Issued", True, 2200), N(6, "Search", True, 2200)])
ISSUED = S(DL, [N(1, "Issued Documents", False, 200), N(2, "", True, 500, desc="Aadhaar Card\nUnique Identification Authority of India"),
                N(3, "", True, 650, desc="PAN Verification Record\nIncome Tax Department"),
                N(4, "", True, 800, desc="Driving Licence\nMinistry of Road Transport")])
# Read on his Pixel (30 Nov): the open Aadhaar has no title and no Download; the phone sends only its controls and
# "doc": "aadhaar" (the details, name, gender, address, never leave the phone).
DOC = dict(S(DL, [N(1, "", True, 100, "ImageButton", desc="Go Back"), N(6, "", True, 1300, "ImageView", desc="QR Code"),
                  N(4, "", True, 2000, "FrameLayout", desc="Share"), N(5, "", True, 2000, "FrameLayout", desc="Split Screen")]), doc="aadhaar")
# Home as read on his Pixel: the Aadhaar card is a tappable card right on Home (its text joins its children's).
HOME_REAL = S(DL, [N(1, "Welcome!", False, 290), N(2, "Issued Documents", False, 517), N(3, "See All", True, 500, "LinearLayout"),
                   N(4, "Aadhaar Card xxxxxxxx•••• Unique Identification Authority of India (UIDAI)", True, 600, "FrameLayout"),
                   N(5, "", True, 2010, "FrameLayout", desc="Home"), N(6, "", True, 2010, "FrameLayout", desc="Search"),
                   N(7, "", True, 2010, "FrameLayout", desc="Issued"), N(8, "", True, 2010, "FrameLayout", desc="Menu")])
SEARCH_EMPTY = S(DL, [N(1, "Issued Documents", False, 200), N(2, "No documents yet", False, 600), N(3, "Search Documents", True, 900)])
GET = S(DL, [N(1, "Aadhaar Card", False, 200), N(2, "Unique Identification Authority of India", False, 300),
             N(3, "I provide my consent to DigiLocker to fetch my documents", True, 900, "CheckBox"), N(4, "Get Document", True, 1900, "Button")])

class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        # Round 5 (F8): the thinker RECORDS its Step calls; a raise here was swallowed by the stepper and could never fail.
        steps = self.thinker_steps = []
        self.addCleanup(lambda: self.assertEqual(steps, [], "the DigiLocker Task never asks the thinker for a Step"))
        class Th:
            name = "fake"
            def next_step(self, *a, **k): steps.append(a); return None
            def answer(self, ask, task_id, compact, listener):
                Th.seen = compact; return {"kind": "answer", "say": "यह आपका आधार है।"}
        self.Th = Th
        self.st = server.State(thinker=Th(), cap_path=self.tmp / "cap.json")
        self.st.feedback = feedback.Log(self.tmp / "f.jsonl")
        self.st.log = self.tmp / "steps.jsonl"
    def ask(self, text, scr, session=None, listener="maa"):
        body = {"ask": text, "screen": scr, "listener": listener}
        if session: body["session"] = session
        return server.handle("POST", "/ask", body, self.st)[1]
    def step(self, sid, scr):
        return server.handle("POST", "/step", {"session": sid, "screen": scr}, self.st)[1]

class Words(unittest.TestCase):
    def test_asks(self):
        for a in ["digilocker se aadhaar nikalna hai", "mujhe aadhaar card download karna hai", "आधार कार्ड चाहिए",
                  "डिजीलॉकर खोलो", "aadhar download kaise karte hain", "आधार की कॉपी चाहिए"]:
            self.assertEqual(task.task_from_ask(a), "digilocker", a)
    def test_not_this_task(self):
        self.assertIsNone(task.task_from_ask("digilocker kya hai?"))   # a question, not a Task
        self.assertEqual(task.task_from_ask("yeh aadhaar update message asli hai?"), "scam")
        self.assertEqual(task.task_from_ask("Ramesh ko 100 rupaye bhejo"), "upi")

class Flow(Base):
    def test_whole_flow_points_she_types_done_only_on_the_document(self):
        r = self.ask("digilocker se aadhaar nikalna hai", HOME_SCREEN)
        self.assertEqual(r["task"], "digilocker"); sid = r["session"]
        self.assertEqual((r["step"]["kind"], r["step"]["node"]), ("tap", 1)); self.assertIn(lines.DL_START, r["say"])
        want = [(WELCOME, "tap", 2, lines.DL_SIGN_IN), (ID_EMPTY, "tap", 2, lines.DL_ID_BOX), (ID_TYPED, "tap", 3, lines.DL_ID_SEND),
                (OTP_EMPTY, "tap", 2, lines.DL_OTP), (OTP_TYPED, "tap", 3, lines.DL_OTP_SEND), (PIN, "shy", None, lines.DL_PIN),
                (HOME, "tap", 2, lines.DL_ISSUED), (ISSUED, "tap", 2, lines.DL_AADHAAR), (HOME_REAL, "tap", 4, lines.DL_AADHAAR)]
        for scr, kind, node, say in want:
            s = self.step(sid, scr)["step"]
            self.assertEqual((s["kind"], s["node"], s["say"], s["done"]), (kind, node, say, False), scr["nodes"][:1])
        r = self.step(sid, DOC)
        self.assertEqual((r["step"]["kind"], r["step"]["done"], r["say"]), ("done", True, lines.dl_done("maa")))
        self.assertNotIn(sid, self.st.sessions)
    def test_the_list_is_not_proof(self):
        # Round 5 (reviewer B F7): the list screens never carry the phone's mark (decision 100), so they are not proof.
        # The OTP and Get Document screens are given the mark ("doc": "aadhaar") so each fails on its OWN rule, the box
        # to type in and the "Get Document" button; without the mark they passed for the missing mark alone.
        sid = self.ask("aadhaar download karna hai", HOME)["session"]
        for scr in (HOME, ISSUED, WELCOME, SEARCH_EMPTY, dict(OTP_TYPED, doc="aadhaar"), dict(GET, doc="aadhaar")):
            self.assertFalse(self.step(sid, scr)["step"]["done"], scr["nodes"][:1])
    def test_document_screen_in_another_app_is_not_proof(self):
        other = dict(DOC, package="com.google.android.apps.docs")
        self.assertFalse(digilocker.is_document(other))
    def test_the_pin_pad_is_shy_and_points_at_nothing(self):
        sid = self.ask("aadhaar download karna hai", HOME)["session"]
        for p in (PIN, PIN_WORDS):
            s = self.step(sid, p)["step"]
            self.assertEqual((s["kind"], s["bounds"], s["say"]), ("shy", None, lines.DL_PIN))
    def test_not_issued_yet_points_at_get_document_not_the_consent(self):
        sid = self.ask("aadhaar download karna hai", GET)["session"]
        s = self.step(sid, GET)["step"]
        self.assertEqual((s["kind"], s["node"]), ("tap", 4))
    def test_unknown_screen_waits_then_back(self):
        sid = self.ask("aadhaar download karna hai", HOME)["session"]
        odd = S(DL, [N(1, "Something new", False, 300)])
        kinds = [self.step(sid, odd)["step"]["kind"] for _ in range(digilocker.LOOKS + 1)]
        self.assertEqual(kinds, ["wait"] * digilocker.LOOKS + ["back"])
    def test_papa_hears_the_male_form(self):
        sid = self.ask("aadhaar download karna hai", HOME, listener="papa")["session"]
        self.assertIn("सकते हैं", self.step(sid, DOC)["say"])

class Privacy(Base):
    SECRET = S(DL, [N(1, "Aadhaar Card", False, 200), N(2, "Your OTP is 482913", False, 300),
                    N(3, "1234 5678 9012", False, 400), N(4, "Mobile 9876543210", False, 500),
                    N(5, "Sunita Devi, House 12, Jaipur", False, 600), N(6, "Download", True, 2100, "Button")])
    def test_nothing_on_her_screen_is_ever_said(self):
        r = self.ask("aadhaar download karna hai", self.SECRET)
        for bad in ("482913", "1234", "9012", "9876543210", "Sunita", "Jaipur", "House"):
            self.assertNotIn(bad, r["say"])
        rows = self.st.log.read_text()
        for bad in ("482913", "9012", "9876543210", "Sunita", "Jaipur"):
            self.assertNotIn(bad, rows)
    def test_the_model_never_sees_a_digilocker_screen(self):
        r = self.ask("aadhaar download karna hai", HOME); sid = r["session"]
        self.Th.seen = None
        self.ask("yeh kya hai?", self.SECRET, session=sid)
        self.assertEqual(self.Th.seen, "")
        self.Th.seen = None
        r = self.ask("yeh kya hai?", self.SECRET)   # no Task: still no screen to the model inside DigiLocker
        self.assertEqual(self.Th.seen, ""); self.assertNotIn("point", r)
    def test_no_digilocker_screen_is_ever_saved(self):
        d = self.tmp / "dumps"; os.environ["DUMP_DIR"] = str(d); self.addCleanup(os.environ.pop, "DUMP_DIR", None)
        sid = self.ask("aadhaar download karna hai", HOME)["session"]
        self.step(sid, self.SECRET)
        r = self.ask("wifi chalu karo", self.SECRET)   # another Task on a DigiLocker screen: still not saved
        self.assertFalse(d.exists() and any(d.iterdir()))
    def test_replay_looks_again_never_reuses_an_old_step(self):
        sid = self.ask("aadhaar download karna hai", HOME)["session"]
        r = self.ask("phir se batao", DOC, session=sid)
        self.assertEqual(r["step"]["kind"], "done")

if __name__ == "__main__":
    unittest.main()

class PretendLocker(Base):
    """The Pretend phone's practice DigiLocker: follow the Circle from the home screen to the sample Aadhaar."""
    def test_walk_by_the_circle_to_done(self):
        d = json.loads((Path(server.HERE) / "static" / "pretend" / "screens.json").read_text())
        cur = "pixel-home"
        r = self.ask("मुझे आधार कार्ड डाउनलोड करना है", d["screens"][cur]); sid = r["session"]
        path, st = [cur], r["step"]
        for _ in range(20):
            if st["done"]:
                break
            if st["kind"] == "shy":          # the PIN: she types it; any key stands for her six taps
                cur = d["next"][cur][next(iter(d["next"][cur]))]
            else:
                self.assertEqual(st["kind"], "tap", (cur, st))
                cur = d["next"][cur][str(st["node"])]
            path.append(cur)
            st = self.step(sid, d["screens"][cur])["step"]
        self.assertTrue(st["done"]); self.assertEqual(cur, "pl-doc")
        self.assertEqual(path, ["pixel-home", "pl-welcome", "pl-id", "pl-id-typed", "pl-otp", "pl-otp-typed", "pl-pin",
                                "pl-home", "pl-doc"])   # as on his Pixel: the Aadhaar card sits on Home
    def test_the_sample_has_no_number_and_no_name(self):
        d = json.loads((Path(server.HERE) / "static" / "pretend" / "screens.json").read_text())
        for k, v in d["screens"].items():
            if k.startswith("pl-"):
                text = " | ".join(n["text"] + " | " + n["desc"] for n in v["nodes"])
                self.assertNotRegex(text, r"\d[\d ]*\d", k)   # no number of two or more digits (the PIN pad keys are single)
                self.assertEqual(v["package"], "app.eldermode.pretendlocker")

class ProofEdges(Base):
    """Mutation round 1 (build 10): five rules no test held."""
    # Round 5 (reviewer B F7): decision 100 retired decision 96's button and one-entry rules. A title or a list is not
    # proof now only because the phone never marks it "doc": "aadhaar" (it marks the document view alone, by its QR Code
    # and Address: labels). These two hold that, under names that say so; with the mark the Brain would take either.
    def test_aadhaar_title_without_the_phones_mark_is_not_proof(self):
        loading = S(DL, [N(1, "", True, 100, desc="Back"), N(2, "Aadhaar Card", False, 200), N(3, "Loading…", False, 900)])
        self.assertFalse(digilocker.is_document(loading))
    def test_a_list_with_download_buttons_and_no_mark_is_not_proof(self):
        lst = S(DL, [N(1, "Issued Documents", False, 200), N(2, "", True, 500, desc="Aadhaar Card"), N(3, "Download", True, 500),
                     N(4, "", True, 650, desc="PAN Verification Record"), N(5, "", True, 800, desc="Driving Licence")])
        self.assertFalse(digilocker.is_document(lst))
    def test_get_document_page_is_not_proof_even_with_the_mark_and_a_download_button(self):
        # With the mark, so only the "Get Document" rule can refuse it (mutation P1 survived without the mark).
        get = dict(S(DL, [N(1, "Aadhaar Card", False, 200), N(2, "Get Document", True, 1900, "Button"), N(3, "Download", True, 2050)]),
                   doc="aadhaar")
        self.assertTrue(digilocker.is_document(dict(get, nodes=[get["nodes"][0], get["nodes"][2]])))   # control
        self.assertFalse(digilocker.is_document(get))
    def test_a_box_showing_its_own_hint_is_empty(self):
        sid = self.ask("aadhaar download karna hai", HOME)["session"]
        box = S(DL, [N(1, "Enter the OTP", False, 300), N(2, "Type here", True, 500, "EditText", desc="Type here"), N(3, "Verify", True, 1900, "Button")])
        s = self.step(sid, box)["step"]
        self.assertEqual((s["node"], s["say"]), (2, lines.DL_OTP))
    def test_an_update_or_link_aadhaar_banner_is_not_her_aadhaar(self):
        sid = self.ask("aadhaar download karna hai", HOME)["session"]
        home = S(DL, [N(1, "Home", False, 200), N(2, "Update Aadhaar mobile number", True, 400), N(3, "Link Aadhaar", True, 500),
                      N(4, "Issued Documents", True, 700)])
        s = self.step(sid, home)["step"]
        self.assertEqual((s["node"], s["say"]), (4, lines.DL_ISSUED))

@unittest.skipUnless((Path(__file__).parents[2] / "android").exists(), "the phone's source is not in the docker image")
class PhoneSource(unittest.TestCase):
    """Android has no unit tests: these read the phone's source for the DigiLocker rules the Brain relies on."""
    KT = Path(__file__).parents[2] / "android/app/src/main/java/app/eldermode"
    # Round 6b: "the phone and the Brain name the same ID apps" was removed: the phone's SharedListsTest holds ID_APPS
    # equal to fixtures/shared-lists.json and test_review12_round5b holds digilocker.APPS equal to the same file.
    def test_phone_masks_digits_in_digilocker(self):
        # Build 11: the masking itself is unit tested on the JVM (PrivacyTest, Round5bTest run seal()); here only that
        # every dump goes through it (dump() runs only on a phone, so no JVM test reaches this line). Round 6b: the
        # '"security pin"' check went: SharedListsTest holds PIN_MARKS to the file and every_pin_mark_makes_a_pin_pad.
        kt = (self.KT / "ScreenReader.kt").read_text()
        self.assertIn("val out = seal(pkg, visible, nodes, truncated)", kt)
    def test_no_picture_of_digilocker_ever_leaves_the_phone(self):
        # Build 11: Share checks twice (old phones with no picture, and Capture's check before and after the picture)
        for f, n in (("Share.kt", 2), ("Family.kt", 2), ("HelperService.kt", 3)):
            src = (self.KT / f).read_text()
            # Decision 112(b): HelperService's two share offers call mayOfferShare, which is isPrivate inside (JVM-tested).
            self.assertEqual(src.count("ScreenReader.isPrivate(") + src.count("ScreenReader.mayOfferShare("), n, f)


class RealDocument(Base):
    """Read on his Pixel (30 Nov)."""
    def test_another_document_open_goes_back(self):
        sid = self.ask("aadhaar download karna hai", HOME)["session"]
        r = self.step(sid, dict(DOC, doc="other"))
        self.assertEqual((r["step"]["kind"], r["say"], r["step"]["done"]), ("back", lines.DL_OTHER_DOC, False))
    def test_a_title_and_download_without_the_phones_mark_is_not_proof(self):
        old = S(DL, [N(2, "Aadhaar Card", False, 200), N(4, "Download", True, 2100, "Button"), N(5, "Share", True, 2100, "Button")])
        self.assertFalse(digilocker.is_document(old))
    def test_the_mark_with_a_box_to_type_in_is_not_proof(self):
        self.assertFalse(digilocker.is_document(dict(DOC, nodes=DOC["nodes"] + [N(9, "", True, 900, "EditText", desc="Type here")])))
    def test_home_as_read_points_at_the_aadhaar_card(self):
        sid = self.ask("aadhaar download karna hai", HOME_REAL)["session"]
        s = self.step(sid, HOME_REAL)["step"]
        self.assertEqual((s["node"], s["say"]), (4, lines.DL_AADHAAR))

# Round 6b: PhoneDocStrip (three lines of ScreenReader.kt's source) was removed: the phone's Round5bTest runs seal() on
# the document view and pins its whole output, controls only with text "" (the_whole_output_of_the_aadhaar_view,
# another_document_is_other_and_sends_controls_only).
