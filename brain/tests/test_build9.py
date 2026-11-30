"""Build 9: the pause before Google Pay's pay screen. Google Pay blocks a payment while an unverified accessibility app
is on, and pausing works only before its pay screen opens (his Pixel, 29 Nov). So on the person's page, after both
yeses, Helper points at Pay and asks her to pause it with both volume keys. Back on, a NEW Paid bubble is the only proof."""
import unittest
from brain import lines, upi
from test_upi import Base, GPAY, HOME, PERSON, N, S, is_pay

def page(*bubbles):
    return S(GPAY, [N(1, "", True, 60, desc="Back"), N(2, "Ramesh Kumar", False, 160, "TextView"),
                    N(3, "Banking name: RAMESH KUMAR", False, 230, "TextView"), N(4, "Pay", True, 2000), N(5, "Request", True, 2000)]
             + [N(20 + i, "", True, 1200 + 60 * i, desc=b) for i, b in enumerate(bubbles)])

OLD = "Payment to Ramesh\n₹100\nPaid • 29 Nov"
FIFTY = "Payment to Ramesh\n₹50\nPaid • 29 Nov"
BLIND = {"package": GPAY, "blind": True, "nodes": [], "device": {}}

def back(scr):
    """The first screen after she switched Helper on again: the phone marks it."""
    return dict(scr, resumed=True)

class Pause(Base):
    def to_pause(self, before=page()):
        r = self.start(scr=HOME); sid = r["session"]
        self.step(sid, before); self.ask("हाँ", before, session=sid)
        a = self.ask("हाँ", before, session=sid)
        return sid, a
    def test_pause_only_after_both_yeses_and_points_at_pay(self):
        r = self.start(scr=HOME); sid = r["session"]
        s = self.step(sid, PERSON)["step"]; self.assertNotEqual(s["kind"], "pause")
        a = self.ask("हाँ", PERSON, session=sid); self.assertNotEqual(a["step"]["kind"], "pause")
        a = self.ask("हाँ", PERSON, session=sid)
        self.assertEqual((a["step"]["kind"], a["step"]["node"], a["step"]["bounds"]), ("pause", 4, [40, 2000, 1000, 2100]))
        self.assertEqual(a["say"], lines.upi_pause(100, "maa"))
    def test_back_with_a_new_bubble_is_done(self):
        sid, _ = self.to_pause(page(OLD))
        r = self.step(sid, back(page(OLD, OLD)))   # the same words twice: a second ₹100 on the same day, below the anchor
        self.assertEqual(r["step"]["kind"], "done"); self.assertIn("100 रुपये चले गए", r["say"])
    def test_new_bubble_below_a_distinct_anchor_is_done(self):
        sid, _ = self.to_pause(page(OLD, FIFTY))
        self.assertEqual(self.step(sid, back(page(OLD, FIFTY, OLD)))["step"]["kind"], "done")
    def test_no_proof_looks_three_times_then_stops_never_pay_again(self):
        sid, _ = self.to_pause(page(OLD))
        for _ in range(upi.LOOKS):
            r = self.step(sid, back(page(OLD)))
            self.assertEqual((r["step"]["kind"], r["say"], r["step"]["bounds"]), ("wait", lines.UPI_LOOKING, None))
        r = self.step(sid, page(OLD))
        self.assertEqual((r["step"]["kind"], r["say"]), ("stop", lines.UPI_NOT_SEEN))
        self.assertNotIn(sid, self.st.sessions)
    def test_late_history_is_waited_for(self):
        sid, _ = self.to_pause(page(OLD))
        self.assertEqual(self.step(sid, back(page()))["step"]["kind"], "wait")   # history not loaded yet: no anchor
        self.assertEqual(self.step(sid, page(OLD, OLD))["step"]["kind"], "done")
    def test_after_the_pause_pay_is_never_pointed_at_again(self):
        sid, _ = self.to_pause(page(OLD))
        steps = [self.step(sid, back(page(OLD)) if i == 0 else page(OLD))["step"] for i in range(upi.LOOKS + 1)]
        self.assertFalse(any(st["kind"] in ("pause", "tap") or is_pay(st, page(OLD)) for st in steps))
    def test_same_day_payment_scrolled_into_view_is_not_new(self):
        # Codex round 1: at pause the page showed only a ₹50; she scrolls up to an earlier ₹100 from today
        sid, _ = self.to_pause(page(FIFTY))
        r = self.step(sid, back(page(OLD)))
        self.assertNotEqual(r["step"]["kind"], "done")
    def test_the_latest_anchor_is_used_when_older_history_repeats_it(self):
        # at pause only the last two messages showed; more history loads above, repeating the same pair: no new payment
        sid, _ = self.to_pause(page(FIFTY, OLD))
        r = self.step(sid, back(page(FIFTY, OLD, OLD, FIFTY, OLD)))
        self.assertNotEqual(r["step"]["kind"], "done")
    def test_old_dated_bubble_with_nothing_at_pause_is_not_new(self):
        sid, _ = self.to_pause(page())
        r = self.step(sid, back(page("Payment to Ramesh\n₹100\nPaid • 9 Nov")))
        self.assertNotEqual(r["step"]["kind"], "done")
    def test_nothing_at_pause_then_todays_bubble_is_done(self):
        # decision 87's cost: with no payment on the page at pause, a today-dated bubble for her amount counts
        sid, _ = self.to_pause(page())
        self.assertEqual(self.step(sid, back(page(OLD)))["step"]["kind"], "done")
    def test_hidden_screen_after_pause_sends_her_to_the_page(self):
        sid, _ = self.to_pause()
        s = self.step(sid, back(BLIND))["step"]
        self.assertEqual((s["kind"], s["node"], s["bounds"]), ("wait", None, None))
        self.assertEqual(s["say"], lines.upi_paused_blind("Ramesh Kumar"))
    def test_pay_pressed_without_pausing_says_google_pay_will_block(self):
        sid, _ = self.to_pause()
        s = self.step(sid, BLIND)["step"]   # no "resumed": Helper never went off
        self.assertEqual((s["kind"], s["bounds"], s["say"]), ("wait", None, lines.upi_still_on("Ramesh Kumar")))
    def test_never_switched_off_back_on_the_page_gets_the_pause_again(self):
        sid, a = self.to_pause(page(OLD))
        r = self.step(sid, page(OLD))
        self.assertEqual((r["step"]["kind"], r["say"]), ("pause", a["say"]))
    def test_a_new_bubble_is_done_even_without_the_resumed_mark(self):
        sid, _ = self.to_pause(page(OLD))
        self.assertEqual(self.step(sid, page(OLD, OLD))["step"]["kind"], "done")
    def test_pretend_pay_needs_no_pause(self):
        pp = "app.eldermode.pretendpay"
        pg = S(pp, [N(2, "Ramesh Kumar", False, 160, "TextView"), N(4, "Pay", True, 2000)])
        r = self.ask("रमेश को 100 रुपये भेजने हैं", pg); sid = r["session"]
        self.ask("हाँ", pg, session=sid); a = self.ask("हाँ", pg, session=sid)
        self.assertEqual((a["step"]["kind"], a["step"]["node"]), ("tap", 4))
    def test_replay_of_the_pause_waits(self):
        sid, a = self.to_pause()
        r = self.ask("फिर से बताओ", page(), session=sid)
        # Decision 115 (replaces this test's old pin): after the pause Step an /ask never gives the pause again (the
        # phone's resumed mark may have been lost to a Help tap); only the next /step repeats it.
        self.assertEqual((r["step"]["kind"], r["say"], r["replay"]), ("wait", lines.UPI_LOOKING, True))
        self.assertEqual((self.step(sid, page())["step"]["kind"]), "pause")

if __name__ == "__main__":
    unittest.main()

# Round 6b: PhoneMask (the phone's DIGIT_RUN read out of ScreenReader.kt and run with Python's regex) was removed. It
# could not catch a Kotlin-only bug (round 6's D1 mutation, DIGIT_RUN back to ASCII \d, passed it), and the phone's JVM
# tests now run the real pattern through seal(): PrivacyTest (UPI amounts and numbers, the lock screen's "OTP 482-917",
# "+91 98765 43210", "Sun, 29 Nov"), Round5Test ("+91 98765 43210" in every message app), Round6Test ("1234-5678-9012").
