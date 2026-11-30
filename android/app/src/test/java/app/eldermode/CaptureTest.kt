package app.eldermode

import app.eldermode.Capture.Verdict
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** Build 11, Codex round 4 finding 2: a picture leaves the phone only when the screen was not private when it was
 *  asked for, is not private after it was taken, and no window changed in between. */
class CaptureTest {
    @Test fun the_whole_table() {
        val want = mapOf(
            listOf(1, 1, false, false) to Verdict.SEND,
            listOf(1, 2, false, false) to Verdict.MOVED,     // a window changed while the picture was taken
            listOf(1, 1, false, true) to Verdict.PRIVATE,    // DigiLocker (or a pay screen) is there now
            listOf(1, 2, false, true) to Verdict.PRIVATE,
            listOf(1, 1, true, false) to Verdict.PRIVATE,    // it was private when asked for
            listOf(1, 2, true, true) to Verdict.PRIVATE)
        for ((k, v) in want) assertEquals(k.toString(), v, Capture.verdict(k[0] as Int, k[1] as Int, k[2] as Boolean, k[3] as Boolean))
    }

    @Test fun it_waits_longer_than_android_batches_window_events() {
        // Read from the service's own config, not copied: a change during the picture must have arrived by then.
        val xml = File("src/main/res/xml/helper_service.xml").readText()
        val timeout = Regex("notificationTimeout=\"(\\d+)\"").find(xml)!!.groupValues[1].toLong()
        assertEquals(200L, timeout)   // so a change to the config is seen here too
        assertTrue("SETTLE_MS ${Capture.SETTLE_MS} must be longer than $timeout", Capture.SETTLE_MS > timeout)
    }

    // ------------------------------------------------------------- round 5b (reviewer B F2): take() itself, run with a fake

    /** Stands in for the phone. The picture is a String; `later` holds the delayed check until the test runs it, so the
     *  test can move the screen while the picture "settles", as Android would. */
    private class Fake(var gen: Int = 7, val picture: String? = "pic", val fails: Boolean = false) : Capture.Camera<String> {
        val calls = mutableListOf<String>()
        var pending: (() -> Unit)? = null
        override val screenGen: Int get() = gen
        override fun shoot(ok: (String?) -> Unit, failed: () -> Unit) { calls.add("shoot"); if (fails) failed() else ok(picture) }
        override fun later(ms: Long, f: () -> Unit) { calls.add("later $ms"); pending = f }
        override fun drop(b: String, v: Verdict) { calls.add("drop $b $v") }
        fun settle() { val f = pending!!; pending = null; f() }
    }
    private class Got { val seen = mutableListOf<Pair<String?, Verdict>>(); fun add(b: String?, v: Verdict) { seen.add(b to v) } }

    /** Runs take() on the fake: `blockedSeq` answers blocked() in turn; `during` runs between the picture and the check. */
    private fun go(cam: Fake, vararg blockedSeq: Boolean, during: () -> Unit = {}): Pair<Got, Int> {
        val got = Got(); var asked = 0
        Capture.take(cam, { blockedSeq[asked++] }, got::add)
        if (cam.pending != null) { assertEquals("the second check waits for the settle", 1, asked); during(); cam.settle() }
        return got to asked
    }

    @Test fun a_screen_that_stays_still_and_not_private_sends_the_picture() {
        val cam = Fake()
        val (got, asked) = go(cam, false, false)
        assertEquals(listOf<Pair<String?, Verdict>>("pic" to Verdict.SEND), got.seen)
        assertEquals(listOf("shoot", "later ${Capture.SETTLE_MS}"), cam.calls)   // nothing dropped
        assertEquals(2, asked)
    }

    @Test fun private_before_never_takes_a_picture() {
        val cam = Fake()
        val (got, asked) = go(cam, true)
        assertEquals(listOf<Pair<String?, Verdict>>(null to Verdict.PRIVATE), got.seen)
        assertEquals(emptyList<String>(), cam.calls)
        assertEquals(1, asked)
    }

    @Test fun a_window_that_moves_while_the_picture_settles_throws_it_away() {
        val cam = Fake()
        val (got, _) = go(cam, false, false, during = { cam.gen++ })
        assertEquals(listOf<Pair<String?, Verdict>>(null to Verdict.MOVED), got.seen)
        assertEquals(listOf("shoot", "later ${Capture.SETTLE_MS}", "drop pic MOVED"), cam.calls)
    }

    @Test fun a_screen_that_turns_private_while_the_picture_settles_throws_it_away() {
        // DigiLocker opens after the first check: the second check (after the settle) says private
        val cam = Fake()
        val (got, asked) = go(cam, false, true)
        assertEquals(listOf<Pair<String?, Verdict>>(null to Verdict.PRIVATE), got.seen)
        assertEquals(listOf("shoot", "later ${Capture.SETTLE_MS}", "drop pic PRIVATE"), cam.calls)
        assertEquals(2, asked)
        // private and moved: private wins, still dropped
        val c2 = Fake()
        val (g2, _) = go(c2, false, true, during = { c2.gen++ })
        assertEquals(listOf<Pair<String?, Verdict>>(null to Verdict.PRIVATE), g2.seen)
        assertEquals("drop pic PRIVATE", c2.calls.last())
    }

    @Test fun the_window_count_is_read_before_the_first_check_not_after_the_picture() {
        // a window that changed between asking and the picture counts as moved: g0 is taken at the start
        val cam = Fake()
        val got = Got()
        Capture.take(cam, { false }, got::add)
        cam.gen++          // moved before the settle ran
        cam.settle()
        assertEquals(listOf<Pair<String?, Verdict>>(null to Verdict.MOVED), got.seen)
    }

    @Test fun no_picture_or_a_failed_picture_is_failed_and_never_waits() {
        val none = Fake(picture = null)
        val (g1, a1) = go(none, false)
        assertEquals(listOf<Pair<String?, Verdict>>(null to Verdict.FAILED), g1.seen)
        assertEquals(listOf("shoot"), none.calls); assertEquals(1, a1)
        val failed = Fake(fails = true)
        val (g2, a2) = go(failed, false)
        assertEquals(listOf<Pair<String?, Verdict>>(null to Verdict.FAILED), g2.seen)
        assertEquals(listOf("shoot"), failed.calls); assertEquals(1, a2)
    }
}
