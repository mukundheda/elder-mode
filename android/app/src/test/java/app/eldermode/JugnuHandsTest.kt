package app.eldermode

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs
import kotlin.math.hypot

/** Jugnu's hands and speech bubble (30 Nov, his words: "more seamless", "no jumps"; the bubble "always comes with the bot"). */
class JugnuHandsTest {
    private val dp = 2.75f
    private val w = 1080f; private val h = 2400f
    private val kinds = listOf("swipe_down", "home", "back", "scroll")

    @Test fun gestureLoopNeverJumps() {
        for (k in kinds) {
            val s = JugnuMotion.stroke(k, w, h, dp)
            var prev = JugnuMotion.pose(s, 0f)
            var t = 0f
            while (t < JugnuMotion.PERIOD * 2) {
                t += 1f / 120
                val p = JugnuMotion.pose(s, t)
                // at 120 frames a second the hand moves well under 40 dp a frame, and the grip never snaps
                assertTrue("$k jumped at $t", hypot(p.px - prev.px, p.py - prev.py) < 40 * dp)
                assertTrue("$k grip snapped at $t", abs(p.grip - prev.grip) < 0.1f)
                assertTrue("$k streak snapped at $t", abs(p.streakAlpha - prev.streakAlpha) < 0.1f)
                prev = p
            }
        }
    }

    @Test fun loopEndsWhereItStarts() {
        for (k in kinds) {
            val s = JugnuMotion.stroke(k, w, h, dp)
            val a = JugnuMotion.pose(s, 0f); val b = JugnuMotion.pose(s, JugnuMotion.PERIOD - 0.0001f)
            assertEquals(a.px, b.px, 1f); assertEquals(a.py, b.py, 1f); assertEquals(a.grip, b.grip, 0.01f)
        }
    }

    @Test fun handHoldsOnWhileDraggingAndLetsGoComingBack() {
        val s = JugnuMotion.stroke("swipe_down", w, h, dp)
        val mid = JugnuMotion.pose(s, (JugnuMotion.GRAB + JugnuMotion.DRAG_END) / 2)
        assertEquals(1f, mid.grip, 0f)
        assertTrue("drags downward", mid.py > s.sy && mid.py < s.ey)
        val back = JugnuMotion.pose(s, (JugnuMotion.RELEASE_END + JugnuMotion.PERIOD) / 2)
        assertEquals("lifted off the glass on the way back", 0f, back.grip, 0f)
    }

    @Test fun strokesGoTheRightWay() {
        val down = JugnuMotion.stroke("swipe_down", w, h, dp); assertTrue(down.sy < 20 * dp && down.ey > down.sy)
        val home = JugnuMotion.stroke("home", w, h, dp); assertTrue(home.sy > h - 20 * dp && home.ey < home.sy)
        val back = JugnuMotion.stroke("back", w, h, dp); assertTrue(back.sx < 10 * dp && back.ex > back.sx)
        val scroll = JugnuMotion.stroke("scroll", w, h, dp); assertTrue(scroll.ey < scroll.sy)
    }

    @Test fun bodyStaysOffTheFingerPath() {
        val r = 23 * dp
        for (k in kinds) {
            val (ox, oy) = JugnuMotion.bodyOffset(k, r)
            assertTrue("$k body too close to its hand", hypot(ox, oy) > r * 1.5f)
        }
    }

    @Test fun pressIsSmoothAndInRange() {
        var prev = JugnuMotion.press(0f)
        var t = 0f
        while (t < 3f) { t += 1f / 120; val p = JugnuMotion.press(t); assertTrue(p in 0f..1f); assertTrue(abs(p - prev) < 0.06f); prev = p }
    }

    // ---- the bubble

    private val r = 23 * dp * 1.15f
    private val m = 12 * dp
    private val gap = 13 * dp

    private fun onScreen(b: JugnuMotion.Box) = b.l >= m - 1 && b.r <= w - m + 1 && b.t >= m - 1 && b.b <= h - m + 1

    @Test fun bubbleSitsUnderJugnuByDefault() {
        val (b, below) = JugnuMotion.placeBubble(600f, 160f, 540f, 1000f, r, w, h, m, gap, null, null)
        assertTrue(below); assertTrue(b.t > 1000f); assertEquals(540f, (b.l + b.r) / 2, 1f)
    }

    @Test fun bubbleNeverLeavesTheScreen() {
        val pts = listOf(0f to 0f, w to 0f, 0f to h, w to h, w / 2 to 40f, w / 2 to h - 40f, 30f to h / 2, w - 30f to h / 2)
        for ((jx, jy) in pts) for (prev in listOf(null, true, false)) {
            val (b, _) = JugnuMotion.placeBubble(700f, 220f, jx, jy, r, w, h, m, gap, null, prev)
            assertTrue("off screen at $jx,$jy", onScreen(b))
        }
    }

    @Test fun bubbleFlipsAboveNearTheBottom() {
        val (b, below) = JugnuMotion.placeBubble(600f, 160f, 540f, h - 120f, r, w, h, m, gap, null, null)
        assertFalse(below); assertTrue(b.b < h - 120f)
    }

    @Test fun bubbleNeverCoversTheButtonWhenThereIsRoom() {
        // Jugnu perched above-right of a Pay button low on the screen
        val button = JugnuMotion.Box(80f, 1700f, 1000f, 1860f)
        val (b, below) = JugnuMotion.placeBubble(600f, 160f, 900f, 1600f, r, w, h, m, gap, button, null)
        assertFalse("must not hide the button", b.hits(button))
        assertFalse(below)
    }

    @Test fun bubbleKeepsItsSideWhileThatSideIsClean() {
        // above was chosen before; below is also clean here, but it must not flip back and forth
        val (_, below) = JugnuMotion.placeBubble(600f, 160f, 540f, 1200f, r, w, h, m, gap, null, false)
        assertFalse(below)
    }

    @Test fun bubbleSlidesClearOfTheDrawerPull() {
        val s = JugnuMotion.stroke("swipe_down", w, h, dp)
        val (ox, oy) = JugnuMotion.bodyOffset("swipe_down", 23 * dp)
        val path = JugnuMotion.Box(s.sx - 30 * dp, s.sy - 30 * dp, s.sx + 30 * dp, s.ey + 30 * dp)
        val bw = 1080f * 0.66f - 300f   // a short line
        val (b, _) = JugnuMotion.placeBubble(bw, 170f, s.sx + ox, s.sy + oy, r, w, h, m, gap, path, null)
        assertFalse("the words must not hide the finger's path", b.hits(path))
        assertTrue(onScreen(b))
    }

    @Test fun wideLineNeverCoversTheScrollOrHomeHand() {
        // review finding, 30 Nov: a wrapped Hindi line too wide to sit beside the centred drag path
        for (k in listOf("scroll", "home")) {
            val s = JugnuMotion.stroke(k, w, h, dp)
            val (ox, oy) = JugnuMotion.bodyOffset(k, 23 * dp)
            val path = JugnuMotion.Box(minOf(s.sx, s.ex) - 30 * dp, minOf(s.sy, s.ey) - 30 * dp, maxOf(s.sx, s.ex) + 30 * dp, maxOf(s.sy, s.ey) + 30 * dp)
            val (b, _) = JugnuMotion.placeBubble(w * 0.66f, 260f, s.sx + ox, s.sy + oy, r, w, h, m, gap, path, null)
            assertFalse("$k: the words must not hide the hand", b.hits(path))
            assertTrue(onScreen(b))
        }
    }

    @Test fun wideBarNearTheTopIsNotCovered() {
        val bar = JugnuMotion.Box(40f, 150f, w - 40f, 300f)
        val (b, _) = JugnuMotion.placeBubble(w * 0.66f, 200f, w - 160f, 23 * dp * 2.5f, r, w, h, m, gap, bar, null)
        assertFalse(b.hits(bar)); assertTrue(onScreen(b))
    }

    @Test fun tailStaysOffTheCorners() {
        val box = JugnuMotion.Box(100f, 100f, 700f, 260f)
        assertEquals(100f + 50f, JugnuMotion.tailX(0f, box, 50f), 0f)
        assertEquals(700f - 50f, JugnuMotion.tailX(5000f, box, 50f), 0f)
        assertEquals(400f, JugnuMotion.tailX(400f, box, 50f), 0f)
    }
}
