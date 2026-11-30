"""Review round 8 (decision 115), reviewer A F1. After the pause Step has been given in a money Task, a request from
her (/ask: a question, "फिर से बताओ", her spoken answer, a scam check) never returns a pause Step, a Pay pointer or the
"I am still on" line, whatever the screen and with or without the phone's resumed mark: it returns the looking line.
Only a /step may repeat the pause, and an /ask never re-anchors the Paid bubbles.

The class: every /ask path that reaches upi.step (and so _pause and the anchor):
  1. a question mid Task         -> _fresh (server.py, decision 113(d))
  2. "फिर से बताओ" mid Task       -> _step (server.py, M2)
  3. her spoken answer (pending)  -> _step(answer=...) -> upi.step -> recursion into upi.step
  4. the scam check mid Task      -> _fresh; only on a screen that is not a UPI app (any UPI app screen is the payment
                                     stop first, decision 93(c)), where upi.step never reaches a pause, Pay or still-on.
Each response is pinned whole (every key of the reply and of its Step), and the goal (the anchor) is pinned whole."""
import copy, unittest
from brain import lines, scam, upi
from test_upi import Base, HOME, SHEET, AMOUNT, N, S, GPAY
from test_build9 import page, OLD, FIFTY, BLIND, back

SMS = "com.google.android.apps.messaging"
WAIT = {"kind": "wait", "node": None, "bounds": None, "say": lines.UPI_LOOKING, "done": False, "source": "upi",
        "listen": False}
PAUSE_SAY = lines.upi_pause(100, "maa")

def pk():
    """The person's page showing a shorter name than before, so the name check is asked again after the pause; its
    history has not loaded (no bubbles), so a re-anchor here would show."""
    return S(GPAY, [N(1, "", True, 60, desc="Back"), N(2, "Ramesh K", False, 160, "TextView"),
                    N(4, "Pay", True, 2000), N(5, "Request", True, 2000)])

class Round8(Base):
    def to_pause(self, before):
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, before); self.ask("हाँ", before, session=sid)
        a = self.ask("हाँ", before, session=sid)
        self.assertEqual((a["step"]["kind"], a["step"]["node"], a["say"]), ("pause", 4, PAUSE_SAY))
        return sid
    def goal(self, sid):
        return copy.deepcopy(self.st.sessions[sid]["goal"])
    def whole(self, r, sid, say, **more):
        """The whole reply: session, task, say, the looking Step, and nothing else (seconds is a number)."""
        r = dict(r); secs = r.pop("seconds", None)
        self.assertIsInstance(secs, (int, float))
        self.assertEqual(r, {"session": sid, "task": "upi", "say": say, "step": WAIT, **more})

# ------------------------------------------------------------------------------------- 1. a question mid Task

class Question(Round8):
    def test_question_right_after_switch_on_waits_and_keeps_the_anchor(self):
        # probe1: Help pressed within 1.5 s of switching Helper on; the /step that carried resumed was cancelled
        sid = self.to_pause(page(OLD)); g = self.goal(sid)
        r = self.ask("पैसे गए क्या?", page(OLD), session=sid)
        self.whole(r, sid, f"{lines.NO_ANSWER} {lines.UPI_LOOKING}")
        self.assertEqual(self.goal(sid), g)   # no re-anchor, looks and back untouched
        r2 = self.step(sid, back(page(OLD, OLD)))   # the phone's next screen carries resumed; the new bubble shows
        self.assertEqual((r2["step"]["kind"], r2["say"]), ("done", lines.upi_done("Ramesh Kumar", 100)))
    def test_question_on_an_unloaded_page_never_moves_the_anchor(self):
        # at pause the page showed a ₹50; she asks while the page is still empty (history loading). A re-anchor to the
        # empty page would let an earlier same-day ₹100 scrolled into view count as THIS payment (decision 87(a)).
        sid = self.to_pause(page(FIFTY)); g = self.goal(sid)
        self.whole(self.ask("पैसे गए क्या?", page(), session=sid), sid, f"{lines.NO_ANSWER} {lines.UPI_LOOKING}")
        self.assertEqual(self.goal(sid), g)
        self.assertEqual(g["bubbles"], upi.bubbles(page(FIFTY)))
        r = self.step(sid, back(page(OLD)))
        self.assertEqual((r["step"]["kind"], r["say"]), ("wait", lines.UPI_LOOKING))
    def test_question_on_the_hidden_success_screen_is_not_the_still_on_line(self):
        # probe2: /ask on Google Pay's hidden screen right after paying, no resumed mark
        sid = self.to_pause(page(OLD)); g = self.goal(sid)
        r = self.ask("पैसे गए क्या?", BLIND, session=sid)
        self.whole(r, sid, f"{lines.NO_ANSWER} {lines.UPI_LOOKING}")
        self.assertNotIn(lines.upi_still_on("Ramesh Kumar"), r["say"])
        self.assertEqual(self.goal(sid), g)
    def test_question_on_a_visible_pay_sheet_never_points_at_pay(self):
        sid = self.to_pause(page(OLD)); g = self.goal(sid)
        for scr in (SHEET(100), AMOUNT(100)):
            self.whole(self.ask("अब क्या करूँ?", scr, session=sid), sid, f"{lines.NO_ANSWER} {lines.UPI_LOOKING}")
            self.assertEqual(self.goal(sid), g)
    def test_back_on_then_a_question_on_a_visible_pay_sheet_never_points_at_pay(self):
        # "with or without resumed": once back (or with the mark on this very /ask) a question still never points at Pay
        sid = self.to_pause(page(OLD))
        self.step(sid, back(page(OLD)))
        g = self.goal(sid); self.assertEqual((g["back"], g["looks"]), (True, 1))
        self.whole(self.ask("अब क्या करूँ?", SHEET(100), session=sid), sid, f"{lines.NO_ANSWER} {lines.UPI_LOOKING}")
        self.whole(self.ask("फिर से बताओ", back(SHEET(100)), session=sid), sid, lines.UPI_LOOKING, replay=True)
        self.assertEqual(self.goal(sid), g)
    def test_question_with_the_resumed_mark_counts_a_look(self):
        # a phone that carries the mark on /ask (decision 115's open phone change): back, one look spent, still waiting
        sid = self.to_pause(page(OLD)); g = self.goal(sid)
        self.whole(self.ask("पैसे गए क्या?", back(page(OLD)), session=sid), sid, f"{lines.NO_ANSWER} {lines.UPI_LOOKING}")
        self.assertEqual(self.goal(sid), dict(g, back=True, looks=1))
    def test_question_with_the_resumed_mark_on_the_hidden_screen_sends_her_to_the_page(self):
        # not one of 115's three: the "go back to the page" line stays
        sid = self.to_pause(page(OLD))
        r = self.ask("पैसे गए क्या?", back(BLIND), session=sid)
        self.assertEqual(r["step"], dict(WAIT, say=lines.upi_paused_blind("Ramesh Kumar")))
        self.assertEqual(r["say"], f"{lines.NO_ANSWER} {lines.upi_paused_blind('Ramesh Kumar')}")
    def test_the_proof_still_counts_on_a_question(self):
        sid = self.to_pause(page(OLD))
        r = self.ask("पैसे गए क्या?", page(OLD, OLD), session=sid)
        self.assertEqual((r["step"]["kind"], r["step"]["done"], r["say"]),
                         ("done", True, f'{lines.NO_ANSWER} {lines.upi_done("Ramesh Kumar", 100)}'))
    def test_only_a_step_repeats_the_pause_and_it_re_anchors(self):
        sid = self.to_pause(page(OLD))
        self.ask("पैसे गए क्या?", page(), session=sid)
        r = self.step(sid, page(FIFTY))   # no resumed: Helper was never off, so the /step repeats the pause
        self.assertEqual((r["step"]["kind"], r["step"]["node"], r["say"]), ("pause", 4, PAUSE_SAY))
        self.assertEqual(self.st.sessions[sid]["goal"]["bubbles"], upi.bubbles(page(FIFTY)))
    def test_a_question_before_any_pause_is_unchanged(self):
        # 115 starts once the pause Step has been given; before it a question gets the Task's fresh Step (113(d))
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, page(OLD))
        r = self.ask("यह कौन है?", page(OLD), session=sid)
        self.assertEqual(r["step"]["kind"], "question")
        self.assertNotIn("paused", self.st.sessions[sid]["goal"])

# ------------------------------------------------------------------------------------- 2. "फिर से बताओ"

class Repeat(Round8):
    def test_repeat_after_the_pause_waits(self):
        sid = self.to_pause(page(OLD)); g = self.goal(sid)
        self.whole(self.ask("फिर से बताओ", page(OLD), session=sid), sid, lines.UPI_LOOKING, replay=True)
        self.assertEqual(self.goal(sid), g)
    def test_repeat_on_an_unloaded_page_never_moves_the_anchor(self):
        sid = self.to_pause(page(FIFTY)); g = self.goal(sid)
        self.whole(self.ask("फिर से बताओ", page(), session=sid), sid, lines.UPI_LOOKING, replay=True)
        self.assertEqual(self.goal(sid), g)
    def test_repeat_on_the_hidden_screen_is_not_the_still_on_line(self):
        sid = self.to_pause(page(OLD)); g = self.goal(sid)
        self.whole(self.ask("फिर से बताओ", BLIND, session=sid), sid, lines.UPI_LOOKING, replay=True)
        self.assertEqual(self.goal(sid), g)
    def test_repeat_on_a_visible_pay_sheet_never_points_at_pay(self):
        sid = self.to_pause(page(OLD))
        self.whole(self.ask("फिर से बताओ", SHEET(100), session=sid), sid, lines.UPI_LOOKING, replay=True)
    def test_a_step_still_repeats_the_still_on_line(self):
        sid = self.to_pause(page(OLD))
        self.ask("फिर से बताओ", BLIND, session=sid)
        s = self.step(sid, BLIND)["step"]
        self.assertEqual(s, dict(WAIT, say=lines.upi_still_on("Ramesh Kumar")))

# ------------------------------------------------------------------------------------- 3. her spoken answer

class Answer(Round8):
    def test_her_yes_after_the_pause_never_gives_the_pause_again(self):
        sid = self.to_pause(page(OLD)); anchor = self.goal(sid)["bubbles"]
        q = self.step(sid, pk())["step"]   # a different name on the page: the name check is asked again
        self.assertEqual((q["kind"], q["say"]), ("question", lines.upi_name_q("Ramesh K")))
        q = self.ask("हाँ", pk(), session=sid)["step"]
        self.assertEqual((q["kind"], q["say"]), ("question", lines.upi_confirm_q("Ramesh K", 100, "maa")))
        r = self.ask("हाँ", pk(), session=sid)
        self.whole(r, sid, lines.UPI_LOOKING)
        g = self.goal(sid)
        self.assertEqual((g["paused"], g["back"], g["looks"], g["bubbles"]), (True, False, 0, anchor))
        r = self.step(sid, pk())   # only a /step repeats the pause, and it takes the page's bubbles again
        self.assertEqual((r["step"]["kind"], r["step"]["node"], r["say"]), ("pause", 4, PAUSE_SAY))
        self.assertEqual(self.goal(sid)["bubbles"], [])
    def test_the_first_pause_still_comes_from_her_yes(self):
        # the normal flow: her second yes (an /ask) on the person's page gives the pause Step (to_pause pins it whole)
        sid = self.to_pause(page(OLD))
        g = self.goal(sid)
        self.assertEqual((g["paused"], g["back"], g["looks"], g["bubbles"]),
                         (True, False, 0, upi.bubbles(page(OLD))))

# ------------------------------------------------------------------------------------- 4. the scam check

class ScamCheck(Round8):
    def test_scam_check_on_google_pay_is_the_payment_stop(self):
        # decision 93(c): any UPI app screen stops the scam check (no verdict, the Task ends); never a pause
        sid = self.to_pause(page(OLD))
        r = self.ask("यह मैसेज असली है?", page(OLD), session=sid)
        self.assertEqual(r, {"session": None, "task": "upi", "say": lines.PAYMENT,
                             "step": {"kind": "stop", "node": None, "bounds": None, "say": lines.PAYMENT, "done": False,
                                      "source": "guard"}})
    def test_scam_check_in_an_sms_after_the_pause_keeps_the_anchor(self):
        sid = self.to_pause(page(OLD)); g = self.goal(sid)
        sms = S(SMS, [N(1, "Your KYC is pending, update now or your account will be blocked", False, 400, "TextView")])
        r = self.ask("यह मैसेज असली है?", sms, session=sid)
        verdict, point = scam.check(sms)
        self.assertTrue(point)
        r = dict(r); r.pop("seconds")
        self.assertEqual(r, {"session": sid, "task": "upi", "say": f"{verdict} {lines.GO_HOME}",
                             "step": {"kind": "home", "node": None, "bounds": None, "say": lines.GO_HOME, "done": False,
                                      "source": "upi", "listen": False}, "point": point})
        self.assertEqual(self.goal(sid), g)

# ------------------------------------------------------------------------------------- the same class: kept words

class FixedLinesAreNotKept(Round8):
    """server._step keeps a Step's first words while kind and target stay the same. The money Task's lines are fixed, so
    there a different line is a different Step: a looking line from an /ask must not swallow the next /step's line, nor
    the still-on line the "go back to the page" line (this second one was wrong before round 8 too)."""
    def test_still_on_then_back_on_the_hidden_screen(self):
        sid = self.to_pause(page(OLD))
        self.assertEqual(self.step(sid, BLIND)["step"], dict(WAIT, say=lines.upi_still_on("Ramesh Kumar")))
        self.assertEqual(self.step(sid, back(BLIND))["step"], dict(WAIT, say=lines.upi_paused_blind("Ramesh Kumar")))
    def test_a_question_then_the_phones_step_on_the_hidden_screen(self):
        sid = self.to_pause(page(OLD))
        self.ask("पैसे गए क्या?", BLIND, session=sid)
        self.assertEqual(self.step(sid, BLIND)["step"], dict(WAIT, say=lines.upi_still_on("Ramesh Kumar")))

# ------------------------------------------------------------------------------------- decision 88, the /step side

class StepOnAPaySheetAfterThePause(Round8):
    """Main, after round 8: once the pause Step has been given, no request (/step included, with or without the resumed
    mark) points at Pay or gives the pause on a visible pay sheet or amount screen: the looking line. Proof and "not
    seen" are unchanged. (Google Pay hides these screens in real use; this is the path if one ever shows.)"""
    def test_a_step_on_a_visible_sheet_or_amount_screen_waits(self):
        for mark in (False, True):
            for scr in (SHEET(100), AMOUNT(100)):
                sid = self.to_pause(page(OLD))
                if mark:
                    self.step(sid, back(page(OLD)))   # back on, one look spent
                g = self.goal(sid)
                for s, want in ((scr, g), (back(scr), dict(g, back=True))):
                    r = dict(self.step(sid, s)); secs = r.pop("seconds")
                    self.assertIsInstance(secs, (int, float))
                    self.assertEqual(r, {"step": WAIT, "say": lines.UPI_LOOKING}, (mark, s))
                    self.assertEqual(self.goal(sid), want, (mark, s))
    def test_the_proof_still_counts_after_a_sheet(self):
        sid = self.to_pause(page(OLD))
        self.step(sid, SHEET(100))
        r = self.step(sid, back(page(OLD, OLD)))
        self.assertEqual((r["step"]["kind"], r["say"]), ("done", lines.upi_done("Ramesh Kumar", 100)))
    def test_not_seen_still_comes_after_three_looks(self):
        sid = self.to_pause(page(OLD))
        self.step(sid, back(SHEET(100)))
        for _ in range(upi.LOOKS):
            self.assertEqual(self.step(sid, page(OLD))["step"], WAIT)
        r = self.step(sid, page(OLD))
        self.assertEqual((r["step"]["kind"], r["say"]), ("stop", lines.UPI_NOT_SEEN))
    def test_the_person_page_step_still_repeats_the_pause(self):
        sid = self.to_pause(page(OLD))
        self.step(sid, SHEET(100))
        r = self.step(sid, page(OLD))   # no resumed: Helper was never off
        self.assertEqual((r["step"]["kind"], r["step"]["node"], r["say"]), ("pause", 4, PAUSE_SAY))
    def test_before_the_pause_the_sheet_still_points_at_pay(self):
        # the normal flow before any pause is untouched: the name yes on the person page, the read-back left
        # unanswered, then the read-back again on the amount screen, her yes, Proceed, the sheet's Pay
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, page(OLD))
        q = self.ask("हाँ", page(OLD), session=sid)["step"]
        self.assertEqual((q["kind"], q["say"]), ("question", lines.upi_confirm_q("Ramesh Kumar", 100, "maa")))
        q = self.step(sid, AMOUNT(100))["step"]
        self.assertEqual((q["kind"], q["say"]), ("question", lines.upi_confirm_q("Ramesh Kumar", 100, "maa")))
        r = self.ask("हाँ", AMOUNT(100), session=sid)["step"]
        self.assertEqual((r["kind"], r["node"], r["say"]), ("tap", 8, lines.upi_pay("Proceed to pay", "maa")))
        r = self.step(sid, SHEET(100))["step"]
        self.assertEqual((r["kind"], r["node"], r["say"]), ("tap", 9, lines.upi_pay("Pay ₹100", "maa")))
        self.assertNotIn("paused", self.st.sessions[sid]["goal"])

# ------------------------------------------------------------------------------------- the same shape (main, after round 8)

from test_upi import AMOUNT_EMPTY, PIN_WORDS, PIN as GP_PIN
from test_review13_round6 import PP_PERSON, PP_AMOUNT, PP_PIN, PP_HOME

STOP = {"kind": "stop", "node": None, "bounds": None, "say": lines.PAYMENT, "done": False, "source": "upi", "listen": False}

class SameShapeAfterThePause(Round8):
    """After the Google Pay pause Step, with Helper still on: (1) an empty or wrong amount box gets the looking line, not
    "type 100"; (2) a PIN pad gets the looking line, not the PIN line, and never counts toward done; (3) another UPI app
    ends the Task with the payment stop (the Task paused on Google Pay), never a pause Step or a Pay pointer."""
    def reply(self, r):
        r = dict(r); secs = r.pop("seconds"); self.assertIsInstance(secs, (int, float)); return r
    def test_1_an_amount_box_after_the_pause_gets_the_looking_line(self):
        for scr in (AMOUNT_EMPTY, AMOUNT(50)):
            sid = self.to_pause(page(OLD)); g = self.goal(sid)
            self.assertEqual(self.reply(self.step(sid, scr)), {"step": WAIT, "say": lines.UPI_LOOKING}, scr)
            self.whole(self.ask("अब क्या करूँ?", scr, session=sid), sid, f"{lines.NO_ANSWER} {lines.UPI_LOOKING}")
            self.assertEqual(self.goal(sid), g)
    def test_2_a_pin_pad_after_the_pause_gets_the_looking_line_and_never_counts(self):
        for pad in (PIN_WORDS, GP_PIN):
            sid = self.to_pause(page(OLD)); g = self.goal(sid)
            self.assertEqual(self.reply(self.step(sid, pad)), {"step": WAIT, "say": lines.UPI_LOOKING}, pad)
            self.assertEqual(self.goal(sid), dict(g, pin_paused=True))   # no pin_for: it never counts toward done
            self.assertNotIn("pin_for", self.goal(sid))
            r = self.step(sid, back(page(OLD, OLD)))   # the anchored proof is still the way to done
            self.assertEqual((r["step"]["kind"], r["say"]), ("done", lines.upi_done("Ramesh Kumar", 100)))
        # Helper saw the pad, so it was on and Google Pay blocked it: back on the page unmarked, the pause repeats (89)
        sid = self.to_pause(page(OLD)); self.step(sid, PIN_WORDS)
        r = self.step(sid, page(OLD))
        self.assertEqual((r["step"]["kind"], r["step"]["node"], r["say"]), ("pause", 4, PAUSE_SAY))
    def test_2_a_failed_receipt_after_that_pin_pad_is_still_said(self):
        sid = self.to_pause(page(OLD)); self.step(sid, GP_PIN)
        fail = S(GPAY, [N(1, "Payment unsuccessful", False, 400, "TextView"), N(2, "₹100", False, 450, "TextView"), N(4, "Payment to Ramesh Kumar", False, 500, "TextView"), N(3, "Done", True, 1900)])   # 117(a)
        r = self.step(sid, fail)
        self.assertEqual((r["step"]["kind"], r["say"]), ("stop", lines.UPI_FAILED))
    def test_2_after_a_pin_pad_no_proof_is_still_not_seen(self):
        sid = self.to_pause(page(OLD))
        self.step(sid, PIN_WORDS)
        for _ in range(upi.LOOKS):
            self.assertEqual(self.step(sid, back(page(OLD)))["step"], WAIT)
        r = self.step(sid, page(OLD))
        self.assertEqual((r["step"]["kind"], r["say"]), ("stop", lines.UPI_NOT_SEEN))
    def test_2_before_the_pause_a_pin_pad_after_both_yeses_still_gets_the_pin_line(self):
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, page(OLD)); self.ask("हाँ", page(OLD), session=sid)
        self.step(sid, AMOUNT(100)); self.ask("हाँ", AMOUNT(100), session=sid)
        s = self.step(sid, PIN_WORDS)["step"]
        self.assertEqual((s["kind"], s["say"]), ("shy", lines.UPI_PIN))
        self.assertEqual(self.st.sessions[sid]["goal"]["pin_for"], ["Ramesh Kumar", 100])
    def test_3_another_upi_app_after_the_pause_is_the_payment_stop(self):
        for scr in (PP_PERSON, PP_AMOUNT, PP_PIN, PP_HOME):
            sid = self.to_pause(page(OLD))
            self.assertEqual(self.reply(self.step(sid, scr)), {"step": STOP, "say": lines.PAYMENT}, scr["nodes"][:1])
            self.assertNotIn(sid, self.st.sessions)
    def test_3_a_question_on_another_upi_app_after_the_pause_is_the_payment_stop(self):
        sid = self.to_pause(page(OLD))
        r = self.reply(self.ask("अब क्या करूँ?", PP_PERSON, session=sid))
        self.assertEqual(r, {"session": sid, "task": "upi", "say": f"{lines.NO_ANSWER} {lines.PAYMENT}", "step": STOP})
        self.assertNotIn(sid, self.st.sessions)
    def test_3_google_pay_itself_after_the_pause_carries_on(self):
        sid = self.to_pause(page(OLD))
        self.assertEqual(self.step(sid, back(page(OLD)))["step"], WAIT)
        self.assertIn(sid, self.st.sessions)
    def test_3_before_any_pause_another_upi_app_is_still_the_task(self):
        r = self.start(scr=HOME); sid = r["session"]
        s = self.step(sid, PP_PERSON)["step"]
        self.assertEqual((s["kind"], s["say"]), ("question", lines.upi_name_q("Ramesh Kumar")))

if __name__ == "__main__":
    unittest.main()
