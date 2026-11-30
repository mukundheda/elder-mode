package app.eldermode

import kotlin.math.cos
import kotlin.math.max

import kotlin.math.PI

/** The plain maths behind Jugnu's hands and its speech bubble, kept free of Android so it can be unit tested.
 *  Mukund, 30 Nov: "Jugnu with hands to point, same as HeyClicky does it", and the caption as "a text bubble [that]
 *  always comes with the bot". */
object JugnuMotion {
    /** One loop of a drag gesture, in seconds: reach and grab, drag, let go, glide back. The end meets the start. */
    const val PERIOD = 2.6f
    const val GRAB = 0.35f
    const val DRAG_END = 1.55f
    const val RELEASE_END = 1.85f
    /** How long a hand takes to reach out from Jugnu's side before a loop or a point starts. */
    const val REACH = 0.35f

    /** Where a drag starts and ends on the screen (`w`, `h` in pixels). */
    data class Stroke(val sx: Float, val sy: Float, val ex: Float, val ey: Float)

    fun stroke(kind: String, w: Float, h: Float, dp: Float): Stroke = when (kind) {
        "swipe_down" -> Stroke(w * 0.3f, 10 * dp, w * 0.3f, h * 0.40f)      // pull the drawer down from the top edge, left of centre (notifications on every phone)
        "home" -> Stroke(w * 0.5f, h - 14 * dp, w * 0.5f, h * 0.64f)          // swipe up from the gesture bar
        "back" -> Stroke(6 * dp, h * 0.48f, w * 0.40f, h * 0.48f)             // swipe in from the left edge
        else -> Stroke(w * 0.5f, h * 0.70f, w * 0.5f, h * 0.36f)              // scroll: push the page up
    }

    /** Jugnu's body sits beside the hand, never on the path its finger takes. Offsets are in units of its radius. */
    fun bodyOffset(kind: String, r: Float): Pair<Float, Float> = when (kind) {
        "swipe_down" -> Pair(r * 1.9f, r * 1.3f)
        "home" -> Pair(r * 1.9f, -r * 1.4f)
        "back" -> Pair(r * 1.2f, -r * 1.9f)
        else -> Pair(r * 1.9f, r * 0.4f)
    }

    /** The hand at one moment of the loop. `grip` 0 open .. 1 closed on the glass; the light streak runs from the
     *  stroke's start to `streak` (0..1 along it) at `streakAlpha`. */
    data class Pose(val px: Float, val py: Float, val grip: Float, val streak: Float, val streakAlpha: Float)

    fun pose(s: Stroke, t: Float): Pose {
        val u = ((t % PERIOD) + PERIOD) % PERIOD
        return when {
            u < GRAB -> smooth(u / GRAB).let { g -> Pose(s.sx, s.sy, g, 0f, g) }   // the streak lights as the hand grips
            u < DRAG_END -> {
                val e = ease((u - GRAB) / (DRAG_END - GRAB))
                Pose(lerp(s.sx, s.ex, e), lerp(s.sy, s.ey, e), 1f, e, 1f)
            }
            u < RELEASE_END -> Pose(s.ex, s.ey, 1 - smooth((u - DRAG_END) / (RELEASE_END - DRAG_END)), 1f, 1f)
            else -> {
                val e = ease((u - RELEASE_END) / (PERIOD - RELEASE_END))
                Pose(lerp(s.ex, s.sx, e), lerp(s.ey, s.sy, e), 0f, 1f, 1 - e)
            }
        }
    }

    /** A tap: how far the pointing finger has pressed in (0 back .. 1 on the button), a soft 1.2 s rhythm. */
    fun press(t: Float): Float = (0.5f - 0.5f * cos(t * 2 * PI.toFloat() / 1.2f)).let { it * it * (3 - 2 * it) }

    // ------------------------------------------------------------ the speech bubble

    data class Box(val l: Float, val t: Float, val r: Float, val b: Float) {
        fun hits(o: Box) = l < o.r && o.l < r && t < o.b && o.t < b
    }

    /** Where the bubble (`bw` x `bh`) goes for Jugnu at `jx, jy` with radius `r`, on a `w` x `h` screen.
     *  Below Jugnu by default, else above; on each side it tries centred on Jugnu, then slid clear of `avoid` (the button
     *  or the gesture's path) to its right or left. It keeps its side (`wasBelow`) while that side is clean, so it never
     *  flickers. If nothing is clean it stays beside Jugnu, fully on screen. Returns the box and whether it is below. */
    fun placeBubble(bw: Float, bh: Float, jx: Float, jy: Float, r: Float, w: Float, h: Float, margin: Float,
                    gap: Float, avoid: Box?, wasBelow: Boolean?): Pair<Box, Boolean> {
        val maxL = max(margin, w - margin - bw)
        val lefts = ArrayList<Float>(3).apply {
            add((jx - bw / 2).coerceIn(margin, maxL))
            if (avoid != null) { add(avoid.r + gap); add(avoid.l - gap - bw) }
        }
        fun at(l: Float, below: Boolean): Box {
            val t = if (below) jy + r + gap else jy - r - gap - bh
            return Box(l, t, l + bw, t + bh)
        }
        fun ok(b: Box) = b.l >= margin - 0.5f && b.r <= w - margin + 0.5f && b.t >= margin && b.b <= h - margin &&
            (avoid == null || !b.hits(avoid))
        val sides = if (wasBelow == false) listOf(false, true) else listOf(true, false)
        for (s in sides) for (l in lefts) { val b = at(l, s); if (ok(b)) return Pair(b, s) }
        // next: right under or over the thing it must not cover (a wide line beside a drag path, a wide bar up top)
        if (avoid != null) {
            for (t in listOf(avoid.b + gap, avoid.t - gap - bh)) {
                val b = Box(lefts[0], t, lefts[0] + bw, t + bh)
                if (ok(b)) return Pair(b, b.t > jy)
            }
        }
        // nothing is clean: centred, on the side that fits the screen, pushed on screen
        val s = at(lefts[0], true).b <= h - margin
        val b = at(lefts[0], s)
        val dy = when { b.t < margin -> margin - b.t; b.b > h - margin -> h - margin - b.b; else -> 0f }
        return Pair(Box(b.l, b.t + dy, b.r, b.b + dy), s)
    }

    /** The tail's x: under Jugnu, but kept off the bubble's rounded corners. */
    fun tailX(jx: Float, box: Box, corner: Float): Float = jx.coerceIn(box.l + corner, max(box.l + corner, box.r - corner))

    fun lerp(a: Float, b: Float, f: Float) = a + (b - a) * f
    fun smooth(t: Float): Float { val x = t.coerceIn(0f, 1f); return x * x * (3 - 2 * x) }
    fun ease(t: Float): Float { val x = t.coerceIn(0f, 1f); return if (x < 0.5f) 4 * x * x * x else 1 - (-2 * x + 2).let { it * it * it } / 2 }
}
