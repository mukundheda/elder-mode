"""Round 5, reviewer B's test gaps (decision 108), Brain side.
(a) The lists the phone and the Brain both keep live once in fixtures/shared-lists.json; the Brain's own lists are held
    equal to it here (the phone's suite holds ScreenReader.kt's). Every package list in the Brain must be one of them.
(b) Outside the DigiLocker Task, an ID screen gets one fixed line and a Home pointer: never the Fixed lesson (it can
    quote a button label, a name, into her line, the step log and the history), never the model.
Then the surviving mutations of reviewer B, each with a test that kills it: P5 (a bigger figure proving a smaller
payment), P23 (the anchor is the last THREE payment messages), P7/P8 (the whole spoken scam verdict, per kind), P20
(a number pad of nine digit keys is a PIN pad)."""
import importlib, json, pkgutil, re, tempfile, unittest
from pathlib import Path
import brain
from brain import digilocker, feedback, lines, private, scam, screen, server, stepper, upi

LISTS = json.loads((Path(__file__).parent / "fixtures/shared-lists.json").read_text())

DL = "com.digilocker.android"
GPAY = "com.google.android.apps.nbu.paisa.user"
PP = "com.phonepe.app"
WA = "com.whatsapp"
SMS = "com.google.android.apps.messaging"
OFF = {"wifiOn": False, "wifiConnected": False}

def N(i, text="", click=False, y=0, cls="TextView", desc=""):
    return {"id": i, "text": text, "desc": desc, "cls": cls, "viewId": "", "click": click, "bounds": [40, y, 1000, y + 100]}
def S(pkg, nodes, device=None, **kw):
    return {"package": pkg, "nodes": nodes, "device": dict(device or {"wifiConnected": True}), **kw}

# ---------------------------------------------------------------------------------------------- (a) the shared lists

class SharedLists(unittest.TestCase):
    def test_upi_apps_are_the_shared_list_plus_the_named_brain_only_extra(self):
        extra = set(LISTS["upi_apps_brain_only"])
        self.assertTrue(extra <= set(upi.APPS), "the Brain-only extra is named in the file but not in upi.APPS")
        self.assertEqual(set(upi.APPS) - extra, set(LISTS["upi_apps"]))
        self.assertEqual(screen.UPI_PACKAGES, set(upi.APPS))
    def test_id_apps(self):
        self.assertEqual(set(digilocker.APPS), set(LISTS["id_apps"]))
    def test_payment_words(self):
        self.assertEqual(sorted(screen.PAYMENT_MARKS), sorted(LISTS["payment_marks"]))
    def test_menu_entries(self):
        self.assertEqual(set(screen.MENU_ENTRY), set(LISTS["menu_entry"]))
    def test_pin_words_are_the_union_of_both_brain_lists(self):
        self.assertEqual(set(upi.PIN_MARKS) | set(digilocker.PIN_MARKS), set(LISTS["pin_marks"]))
    def test_every_package_list_in_the_brain_is_a_shared_list(self):
        """The class, not the instances: a list of app packages added to any Brain module later must be one of the
        shared lists, or a named subset with its reason. Today the Brain keeps no message-app list."""
        # An Android package: a reversed domain with a usual first part ("com.whatsapp" has one dot). Web hosts (scam.KNOWN,
        # "sbi.co.in") do not start so; mutation L8 (a one-dot "com.whatsapp" in a new list) survived a two-dot pattern.
        pkg = re.compile(r"^(?:com|net|in|app|org|io|co)(\.[a-z0-9_]+)+$")
        allowed = {"upi": set(LISTS["upi_apps"]) | set(LISTS["upi_apps_brain_only"]), "id": set(LISTS["id_apps"]),
                   "message": set(LISTS["message_apps"])}
        # Named subsets: one rule for one app, not a list the phone keeps.
        subsets = {("brain.upi", "PAUSE_APPS"): "upi"}   # Google Pay alone blocks a payment while Helper is on
        found = {}
        for m in pkgutil.iter_modules(brain.__path__):
            mod = importlib.import_module(f"brain.{m.name}")
            for k, v in vars(mod).items():
                vals = list(v) if isinstance(v, (list, set, frozenset, tuple, dict)) else []
                if vals and all(isinstance(x, str) and pkg.match(x) for x in vals):
                    found[(mod.__name__, k)] = set(vals)
        self.assertTrue(found, "the scan found no package list at all")
        for key, vals in found.items():
            if key in subsets:
                self.assertTrue(vals <= allowed[subsets[key]], key)
            else:
                self.assertIn(vals, list(allowed.values()), f"{key} is a package list that is not in shared-lists.json")

# ---------------------------------------------------------------------------- (b) an ID screen outside its own Task

class Recorder:
    name = "fake"
    def __init__(self):
        self.calls = []
    def next_step(self, task_id, ask, compact, history, listener="maa"):
        self.calls.append(("next_step", compact)); return None
    def answer(self, question, task_id, compact, listener="maa"):
        self.calls.append(("answer", compact)); return None

class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.th = Recorder()
        self.st = server.State(thinker=self.th, cap_path=self.tmp / "cap.json")
        self.st.feedback = feedback.Log(self.tmp / "f.jsonl")
        self.st.log = self.tmp / "steps.jsonl"
        self._today = upi.today; upi.today = lambda: "29 nov"
        self.addCleanup(setattr, upi, "today", self._today)
    def ask(self, text, scr, session=None):
        body = {"ask": text, "screen": scr, "listener": "maa"}
        if session: body["session"] = session
        return server.handle("POST", "/ask", body, self.st)[1]
    def step(self, sid, scr):
        return server.handle("POST", "/step", {"session": sid, "screen": scr}, self.st)[1]

# Every Fixed lesson that quotes a label, fed a label that carries her name (decision 108(b)): Sound, Display, a junk
# cleaner's button, a WhatsApp chat row (split screen with DigiLocker, so the phone's idApp mark), a Wi-Fi row.
NAMED = [N(1, "Welcome, Sunita Devi", False, 290), N(2, "Clean junk files of Sunita Devi", True, 600, "Button"),
         N(5, "Sunita Devi, C/O Ram, Jaipur", True, 1000, "LinearLayout"),
         N(3, "Wi-Fi", True, 800, "Button"), N(4, "Network & internet Sunita Devi", True, 900, "Button")]
DL_NAMED = S(DL, NAMED, OFF)
SPLIT_WA = S(WA, NAMED, OFF, idApp=True)                 # WhatsApp beside DigiLocker: the phone marks the dump
LOCKER = S("app.eldermode.pretendlocker", NAMED, OFF)     # the Pretend phone's ID app
ID_SCREENS = {"digilocker": DL_NAMED, "split": SPLIT_WA, "pretend": LOCKER}
ASKS = {"wifi": "wifi chalu karo", "volume": "awaaz badhao", "brightness": "roshni badhao",
        "storage": "phone mein jagah khali karo", "video_call": "Sunita ko video call karni hai",
        "photo": "Sunita ko photo bhejni hai", "upi": "ramesh ko 100 rupaye bhejo"}
HOME_STEP = {"kind": "home", "node": None, "bounds": None, "say": getattr(lines, "ID_HOME", "(no ID_HOME line yet)"), "done": False,
             "source": "guard"}
PLAIN = S("com.android.settings", [N(1, "Network & internet", True, 400, "Button")], OFF)

class IdScreenOutsideItsTask(Base):
    def assertNothingFromTheScreen(self, where, *outs):
        blob = json.dumps(outs, ensure_ascii=False)
        for bad in ("Sunita", "Jaipur", "C/O"):
            self.assertNotIn(bad, blob, where)
            self.assertNotIn(bad, self.st.log.read_text() if self.st.log.exists() else "", where)
            for sess in self.st.sessions.values():
                self.assertNotIn(bad, json.dumps(sess["history"], ensure_ascii=False), where)
        # The model may have read a plain screen earlier in the Task; never anything from the ID screen.
        self.assertEqual([c for c in self.th.calls if any(w in c[1] for w in ("Sunita", "Jaipur", DL, "pretendlocker"))], [], where)

    def test_every_task_started_on_an_id_screen_gets_the_one_line_and_home(self):
        for k, scr in ID_SCREENS.items():
            for t, said in ASKS.items():
                r = self.ask(said, scr)
                self.assertEqual(r["task"], t, (k, t))
                self.assertEqual(r["step"], HOME_STEP, (k, t))
                self.assertEqual(r["say"], f'{lines.START[t]} {lines.ID_HOME}', (k, t))
                self.assertNothingFromTheScreen((k, t), r)
                self.assertEqual(self.th.calls, [], (k, t))   # started here: the model saw nothing at all
                self.assertIn(r["session"], self.st.sessions, (k, t))   # the Task carries on from the home screen

    def test_a_step_onto_an_id_screen_mid_task(self):
        for k, scr in ID_SCREENS.items():
            for t, said in ASKS.items():
                if t in ("video_call", "photo", "upi"):
                    continue   # these start with a question on a plain screen; their answers are the next test
                r = self.ask(said, PLAIN)
                r = self.step(r["session"], scr)
                self.assertEqual((r["step"], r["say"]), (HOME_STEP, lines.ID_HOME), (k, t))
                self.assertNothingFromTheScreen((k, t), r)

    def test_her_answer_given_on_an_id_screen(self):
        for k, scr in ID_SCREENS.items():
            r = self.ask("photo bhejni hai", PLAIN); sid = r["session"]   # the Helper asks for the name
            r = self.ask("Sunita", scr, session=sid)
            self.assertEqual((r["step"], r["say"]), (HOME_STEP, lines.ID_HOME), k)
            r = self.ask("wifi chalu karo", PLAIN); sid = r["session"]
            sess = self.st.sessions[sid]
            sess["pending"], sess["pending_say"], sess["unclear"] = "password", lines.FIX_PASSWORD_Q, 0
            sess["fix"], sess["fix_at"] = ["wifi_off", "wifi_on", "router", "router_wait", "end"], 0
            r = self.ask("haan", scr, session=sid)
            self.assertEqual((r["step"], r["say"]), (HOME_STEP, lines.ID_HOME), k)
            self.assertNothingFromTheScreen(k, r)

    def test_back_on_a_plain_screen_the_task_goes_on(self):
        r = self.ask("wifi chalu karo", DL_NAMED); sid = r["session"]
        r = self.step(sid, PLAIN)
        self.assertNotEqual(r["say"], lines.ID_HOME)
        self.assertEqual(r["step"]["source"], "fixed_lesson")   # the fake thinker returns nothing

    def test_the_stepper_itself_never_runs_a_lesson_on_an_id_screen(self):
        # The boundary: the Fixed lesson runs only in stepper.next_step, so the stepper refuses an ID screen itself.
        for k, scr in ID_SCREENS.items():
            for t in ("wifi", "wifi_off", "airplane_off", "volume", "brightness", "storage", "video_call", "photo"):
                th = Recorder()
                s = stepper.next_step(t, "", scr, [], th, goal={"who": "Sunita"})
                self.assertEqual(s, HOME_STEP, (k, t))
                self.assertEqual(th.calls, [], (k, t))

    def test_money_beside_an_id_app(self):
        both = S(GPAY, [N(2, "Ramesh Kumar", False, 160), N(4, "Pay", True, 2000, "Button")] + NAMED, OFF,
                 idApp=True, moneyApp=True)
        r = self.ask("wifi chalu karo", both)   # outside the money Task the payment stop still wins: it ends the Task
        self.assertEqual((r["step"]["kind"], r["step"]["say"]), ("stop", lines.PAYMENT))
        r = self.ask("ramesh ko 100 rupaye bhejo", both)   # the money Task never guides beside an ID app
        self.assertEqual(r["step"], HOME_STEP)
        self.assertNothingFromTheScreen("both", r)

    def test_the_digilocker_task_is_not_sent_home(self):
        r = self.ask("aadhaar download karna hai", DL_NAMED)
        self.assertEqual(r["task"], "digilocker")
        self.assertNotEqual(r["step"]["say"], lines.ID_HOME)

    def test_the_line_is_fixed_and_hers(self):
        self.assertIn("मैं", lines.ID_HOME)
        self.assertIn("पढ़ती", lines.ID_HOME)   # feminine first person, as every Helper line
        self.assertIn("Home", lines.ID_HOME)
        self.assertNotRegex(lines.ID_HOME, r"[0-9{}]")

# ------------------------------------------------------------------------------------ P5, P23: the proof of payment

def page(*bubbles, y0=600):
    """A Google Pay person page holding these payment messages, top to bottom."""
    return S(GPAY, [N(2, "Ramesh Kumar", False, 160)] + [N(10 + i, b, False, y0 + 100 * i) for i, b in enumerate(bubbles)]
             + [N(4, "Pay", True, 2000, "Button")])

class ProofFigures(Base):
    def test_a_bigger_figure_never_proves_a_smaller_payment(self):
        # P5: the old match was "₹100" followed by no digit or comma; round 5 reads the whole figure. Either way, a
        # bubble for ₹1000 is not the ₹100 she sent.
        for shown, amt in (("₹1000", 100), ("₹1,000", 100), ("₹100", 10), ("₹1000", 10), ("₹10", 1), ("₹1,00,000", 100),
                           ("₹ 1000", 100), ("₹1001", 100)):
            b = f"Payment to Ramesh Kumar {shown} Paid • 29 Nov"
            self.assertFalse(upi._paid_bubble(page(b), amt), (shown, amt))
            self.assertFalse(upi.new_payment([], page(b), amt), (shown, amt))
            self.assertFalse(upi.new_payment(["Received ₹5 • 28 nov"], page("Received ₹5 • 28 Nov", b), amt), (shown, amt))
        for shown, amt in (("₹100", 100), ("₹1,000", 1000), ("₹1000", 1000), ("₹1,00,000", 100000)):   # control
            b = f"Payment to Ramesh Kumar {shown} Paid • 29 Nov"
            self.assertTrue(upi._paid_bubble(page(b), amt), (shown, amt))
            self.assertTrue(upi.new_payment([], page(b), amt), (shown, amt))

    def test_a_bigger_bubble_after_the_pause_is_never_done(self):
        old = "Payment to Ramesh Kumar ₹20 Paid • 27 Nov"
        r = self.ask("ramesh ko 100 rupaye bhejo", page(old)); sid = r["session"]
        self.ask("हाँ", page(old), session=sid); r = self.ask("हाँ", page(old), session=sid)
        self.assertEqual(r["step"]["kind"], "pause")
        r = self.step(sid, dict(page(old, "Payment to Ramesh Kumar ₹1000 Paid • 29 Nov"), resumed=True))
        self.assertEqual((r["step"]["kind"], r["step"]["done"], r["say"]), ("wait", False, lines.UPI_LOOKING))

    def test_the_anchor_is_the_last_three_messages(self):
        # P23, decision 87: "the last three payment messages on the page when she paused". A page whose last TWO
        # match but whose third does not is not the page she left (she scrolled to older history): not seen.
        a, b, c = ("Payment to Ramesh Kumar ₹20 Paid • 27 Nov", "Received ₹50 • 28 Nov", "Payment to Ramesh Kumar ₹30 Paid • 28 Nov")
        q, new = "Payment to Ramesh Kumar ₹40 Paid • 26 Nov", "Payment to Ramesh Kumar ₹100 Paid • 29 Nov"
        before = upi.bubbles(page(a, b, c))
        self.assertEqual(len(before), 3)
        self.assertTrue(upi.new_payment(before, page(a, b, c, new), 100))     # the anchor, then her payment
        self.assertFalse(upi.new_payment(before, page(q, b, c, new), 100))    # two of three match: not the anchor
        self.assertFalse(upi.new_payment(before, page(b, c, new), 100))       # the third scrolled away: not seen
        longer = upi.bubbles(page(q, a, b, c))
        self.assertTrue(upi.new_payment(longer, page(a, b, c, new), 100))     # only the last three count, not all four

# ------------------------------------------------------------------------- P7, P8: the whole spoken scam verdict

def verdict(*kinds):
    return " ".join([lines.SCAM_YES] + [lines.SCAM_WHY[k] for k in kinds] + [lines.SCAM_DO])

class ScamVerdictWhole(Base):
    CASES = [   # (message, the whole line she hears)
        ("Congratulations, you have won a lucky draw.", verdict("prize")),
        ("Dear customer, your KYC is pending. Visit your branch.", verdict("kyc")),
        ("Your electricity connection will be disconnected tonight. Call the office.", verdict("threat")),
        ("Please share the OTP you received with our agent.", verdict("otp")),
        ("Your photos are at mypics.site", lines.SCAM_LINK),
        ("Offer ends today, see mypics.site", verdict("link", "urgent")),
        ("Offer ends today, come to the shop.", lines.SCAM_NO_SIGNS),   # urgency alone is not a sign of a scam
        ("Beta, khana kha liya?", lines.SCAM_NO_SIGNS),
    ]
    def test_each_kind_alone_gives_its_whole_line_and_points_at_the_message(self):
        for msg, want in self.CASES:
            scr = S(SMS, [N(1, "AX-SENDER", False, 120), N(2, msg, False, 600)])
            say, b = scam.check(scr)
            self.assertEqual(say, want, msg)
            self.assertEqual(b, None if want == lines.SCAM_NO_SIGNS else [40, 600, 1000, 700], msg)
            r = self.ask("यह मैसेज असली है?", scr)
            point = {} if want == lines.SCAM_NO_SIGNS else {"point": [40, 600, 1000, 700]}
            self.assertEqual(r, {"session": None, "task": "scam", "step": None, "say": want, **point}, msg)

# ------------------------------------------------------------------------------------- P20: the PIN pad by its keys

class PinPadByKeys(Base):
    def pad(self, keys):
        return S(PP, [N(20 + i, k, True, 1200 + 10 * i, "Button") for i, k in enumerate(keys)] + [N(1, "", True, 100, desc="Back")])
    def test_nine_digit_keys_are_a_pin_pad_eight_are_not(self):
        self.assertTrue(upi.is_pin(self.pad([str(i) for i in range(10)])))
        self.assertTrue(upi.is_pin(self.pad([str(i) for i in range(1, 10)])))   # a pad whose 0 key has no label
        self.assertFalse(upi.is_pin(self.pad([str(i) for i in range(1, 9)])))
    def test_in_the_money_task_a_nine_key_pad_is_shy(self):
        # Round 6, decision 109(a) replaces "shy + the PIN line" here: a PIN pad before both yeses is the payment stop.
        # The stop still shows the nine keys were read as a PIN pad (a screen of plain buttons would get "wait").
        r = self.ask("ramesh ko 100 rupaye bhejo", self.pad([str(i) for i in range(1, 10)]))
        self.assertEqual((r["step"]["kind"], r["step"]["node"], r["step"]["bounds"], r["step"]["say"]),
                         ("stop", None, None, lines.PAYMENT))

if __name__ == "__main__":
    unittest.main()
