package app.eldermode

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint
import android.util.TypedValue
import android.view.Choreographer
import android.view.View
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.ceil
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.random.Random

/** The glide guide, Jugnu (build 8, Mukund: "the full thing for the Glide"): a small warm firefly with eyes that flies to
 *  the button she should press, leaving a trail of light, lands with a ripple, and points at it with a little hand while
 *  the Helper talks. For a Step that is not a tap it shows the move with its hand: it grabs the top edge and pulls the
 *  drawer down, or swipes up from the bottom, or in from the left, looping until the screen changes (30 Nov: "Jugnu with
 *  hands to point, same as HeyClicky does it"). It says each line in a speech bubble that flies with it (30 Nov, look B:
 *  "the text bubble always comes with the bot"). It spins while it thinks, hides with its eyes shut on a PIN screen, and
 *  hops on done. Drawn on one full-screen window that never takes a touch, by one frame loop that only runs while it
 *  is on screen. */
class GuideView(ctx: Context, private val dp: Float) : View(ctx) {
    enum class Mode { IDLE, TRAVEL, POINT, GESTURE, THINK, SHY, CELEBRATE, GONE }

    var mode = Mode.GONE; private set
    var talking = false
    private var x = 0f; private var y = 0f            // the orb's centre, in this view's coordinates
    private var target: RectF? = null
    private var home = Pair(0f, 0f)                   // where it rests (beside the Help handle), screen coordinates
    private val loc = IntArray(2)

    // travel along a curved path
    private var p0x = 0f; private var p0y = 0f; private var cx = 0f; private var cy = 0f; private var p1x = 0f; private var p1y = 0f
    private var travelT = 0f; private var travelDur = 0.8f; private var afterTravel: Mode = Mode.POINT
    private var vx = 0f; private var vy = 0f          // last velocity, for the eyes and the stretch

    private var clock = 0f                            // seconds since shown
    private var modeClock = 0f                        // seconds in this mode
    private var blinkAt = 2.5f; private var blink = 0f
    private var ripple = -1f                          // landing ripple age in seconds, -1 when none
    private var shy = 0f                              // 0 eyes open .. 1 eyes shut and dim
    private var hop = 0f
    private var alphaNow = 0f; private var alphaWant = 0f

    // a drag gesture it is showing (swipe_down, home, back, scroll), null when none
    private var gKind: String? = null
    private var gPose: JugnuMotion.Pose? = null
    // a rest asked for; applied on the next frame, so "rest, then show this gesture" in one go never flickers
    private var restPending = false
    private var restAfterBubble = false

    private class Dot(var x: Float, var y: Float, var vx: Float, var vy: Float, var age: Float, val life: Float, val size: Float, val star: Boolean, val spin: Float)
    private val dots = ArrayList<Dot>(220)
    private val rnd = Random(7)

    // Round-4 palette, warmest first: the trail ages from gold to pink to violet to blue.
    private val trailCols = intArrayOf(Color.rgb(255, 214, 128), Color.parseColor("#FFA85C"), Color.parseColor("#FF6FA8"),
        Color.parseColor("#8A5CFF"), Color.parseColor("#3E78FF"))
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val eye = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(46, 26, 14) }
    private val glint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE }
    private val lid = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(46, 26, 14); style = Paint.Style.STROKE; strokeCap = Paint.Cap.ROUND }
    private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val path = Path()

    // hands: warm gold with a thin amber edge, so they read on a white screen as well as a dark one
    private val handFill = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(255, 214, 128) }
    private val handEdge = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.rgb(214, 128, 52) }
    private val arm = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeCap = Paint.Cap.ROUND }
    private val streak = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeCap = Paint.Cap.ROUND }
    private val armPath = Path()

    private val r get() = 23 * dp                     // the core's radius (46 dp across: big enough to find at a glance)

    init { setLayerType(LAYER_TYPE_HARDWARE, null) }

    /** The window's size before it is laid out (Overlay sets it: the window is made this tall), so the first flight
     *  aims where the gesture will really start. */
    var sizeHint: Pair<Int, Int>? = null
    /** Where the Help handle is now (screen coordinates): it moves out of a button's way and she can drag it. */
    var homeOf: (() -> Pair<Float, Float>)? = null
    private fun w() = if (width > 0) width.toFloat() else (sizeHint?.first ?: resources.displayMetrics.widthPixels).toFloat()
    private fun h() = if (height > 0) height.toFloat() else (sizeHint?.second ?: resources.displayMetrics.heightPixels).toFloat()
    private fun homeHere(): Pair<Float, Float> {
        val hm = homeOf?.invoke() ?: home
        getLocationOnScreen(loc); return Pair(hm.first - loc[0], hm.second - loc[1])
    }

    // ---------------------------------------------------------------- what the Helper asks of it

    /** Rest beside the Help handle. `hx, hy` are screen coordinates. */
    fun idleAt(hx: Float, hy: Float) {
        home = Pair(hx, hy)
        if (mode == Mode.GONE) { val (a, b) = homeHere(); appear(a, b) }
        if (mode != Mode.TRAVEL) go(Mode.IDLE)
    }

    /** Fly to the button `rect` (screen coordinates), then point at it. A fly from nowhere starts at the handle. */
    fun flyTo(rect: Rect) {
        restPending = false; restAfterBubble = false; gKind = null
        getLocationOnScreen(loc)
        val t = RectF(rect.left - loc[0].toFloat(), rect.top - loc[1].toFloat(), rect.right - loc[0].toFloat(), rect.bottom - loc[1].toFloat())
        val (ex, ey) = perch(t)
        if (mode == Mode.GONE) { val (a, b) = homeHere(); appear(a, b) }
        if (target != null && mode == Mode.POINT && abs(ex - x) < 4 * dp && abs(ey - y) < 4 * dp) { target = t; return }
        target = t
        travel(ex, ey, Mode.POINT)
    }

    /** "फिर से बताओ": go back to the handle and fly to the same button again. */
    fun replay() {
        val t = target ?: return
        restPending = false; restAfterBubble = false
        val (a, b) = homeHere()
        x = a; y = b; dots.clear()
        val (ex, ey) = perch(t)
        travel(ex, ey, Mode.POINT)
    }

    /** Show a move that is not a tap with its hand, looping until it is told to stop. The same move again keeps the loop
     *  going where it is (the Helper looks again every few seconds), a new one flies over to start it. */
    fun gesture(kind: String) {
        restPending = false; restAfterBubble = false; target = null
        if (gKind == kind && (mode == Mode.GESTURE || (mode == Mode.TRAVEL && afterTravel == Mode.GESTURE))) { alphaWant = 1f; return }
        gKind = kind
        if (mode == Mode.GONE) { val (a, b) = homeHere(); appear(a, b) }
        val (bx, by) = gestureBody(JugnuMotion.pose(gStroke(), 0f), 0f)
        travel(bx, by, Mode.GESTURE)
    }

    /** The gesture is over (the screen changed or a new Step came). Jugnu rests unless it is told something else now. */
    fun endGesture() { if (gKind == null) return; gKind = null; dismiss() }

    fun think() {
        restPending = false; restAfterBubble = false; target = null; gKind = null
        if (mode == Mode.GONE) { val (a, b) = homeHere(); appear(a, b) }
        if (mode != Mode.TRAVEL) go(Mode.THINK) else afterTravel = Mode.THINK
    }

    /** A PIN screen: it flies to the top corner and shuts its eyes. It sees nothing there and says so. */
    fun shy() {
        restPending = false; restAfterBubble = false; target = null; gKind = null
        if (mode == Mode.GONE) appear(w() - 60 * dp, 150 * dp)
        travel(w() - 56 * dp, 140 * dp, Mode.SHY)
    }

    fun celebrate() { if (mode == Mode.GONE) return; restPending = false; target = null; gKind = null; go(Mode.CELEBRATE); burst(40) }

    /** Fades away; the trail finishes its life first. While it is still saying something it goes back to the handle and
     *  waits there until the bubble has faded. Applied on the next frame. */
    fun dismiss() { if (mode != Mode.GONE) restPending = true }

    fun isOut() = mode != Mode.GONE

    // ---------------------------------------------------------------- the speech bubble

    private val bubblePaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE; typeface = Typeface.create(Typeface.DEFAULT, Typeface.BOLD) }
    private val bubbleBg = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.argb(240, 18, 18, 22) }
    private val bubbleRim = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeWidth = 1 * dp; color = Color.argb(36, 255, 255, 255) }
    private val bubbleShade = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.argb(46, 0, 0, 0) }
    private val bubblePath = Path()
    private var bubText: String? = null
    private var bubLayout: StaticLayout? = null
    private var bubW = 0f; private var bubH = 0f
    private var bubA = 0f; private var bubWant = 0f; private var bubFadeRate = 1f / 0.45f
    private var bubL = 0f; private var bubT = 0f; private var bubBelow: Boolean? = null; private var bubPlaced = false
    private var bubPop = 1f
    private val padH get() = 16 * dp
    private val padV get() = 11 * dp
    private val tailH get() = 9 * dp
    private val corner get() = 18 * dp

    /** Jugnu says `text` in its bubble. The bubble flies with it; a new line swaps the words with a small pop. Brings
     *  Jugnu out (at the handle) if it was not on screen: the words always come with it. */
    fun say(text: String, trim: Boolean) {
        val maxW = min(w() * 0.66f, 300 * dp)
        bubblePaint.textSize = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, 21f, resources.displayMetrics)
        var t = text.replace('\n', ' ').trim()
        // a Step's long line: the last sentence (what to do now); she hears the whole line
        if (trim && bubblePaint.measureText(t) > (maxW - 2 * padH) * 2) {
            val parts = t.split(Regex("(?<=[।?!.])\\s+")).filter { it.isNotBlank() }
            if (parts.size > 1) t = parts.last()
        }
        val inner = (maxW - 2 * padH).toInt().coerceAtLeast(1)
        var lay = layout(t, inner)
        // hug the words: rebuild at the widest line's width (measureText can under-measure Devanagari, so add a little)
        var widest = 0f
        for (i in 0 until lay.lineCount) widest = max(widest, lay.getLineWidth(i))
        val snug = min(inner, ceil(widest + 2 * dp).toInt())
        if (snug < inner) lay = layout(t, snug)
        val changed = bubText != null && bubA > 0.05f && t != bubText
        bubText = t; bubLayout = lay
        bubW = lay.width + 2 * padH; bubH = lay.height + 2 * padV
        if (changed) bubPop = 0.94f
        if (bubA < 0.05f) bubPlaced = false
        bubWant = 1f
        if (mode == Mode.GONE) { val (a, b) = homeHere(); appear(a, b) }
        alphaWant = 1f
        start()
    }

    private fun layout(t: String, width: Int): StaticLayout =
        StaticLayout.Builder.obtain(t, 0, t.length, bubblePaint, width)
            .setAlignment(Layout.Alignment.ALIGN_NORMAL).setLineSpacing(0f, 1.12f).setIncludePad(true).build()

    /** The words go: a soft fade (450 ms), or a quick one when `fast`. */
    fun unsay(fast: Boolean) { bubWant = 0f; bubFadeRate = if (fast) 1f / 0.15f else 1f / 0.45f }

    fun saying() = bubWant > 0f

    // ---------------------------------------------------------------- motion

    private fun appear(ax: Float, ay: Float) {
        x = ax; y = ay; dots.clear(); clock = 0f; alphaNow = 0f; alphaWant = 1f; shy = 0f
        mode = Mode.IDLE; start()
    }

    private fun go(m: Mode) { if (mode != m) { mode = m; modeClock = 0f }; if (m != Mode.GONE && alphaWant == 0f && m != Mode.IDLE) alphaWant = 1f }

    /** The orb sits off the button's top-right corner (top-left near the right edge), far enough out that its hand has
     *  room to reach in and point, and it never covers the words. */
    private fun perch(t: RectF): Pair<Float, Float> {
        val off = r * 1.25f
        val right = t.right + off < w() - r * 1.4f
        val px = if (right) t.right + off * 0.7f else t.left - off * 0.7f
        val py = max(t.top - off * 0.8f, r * 2.5f)
        return Pair(px.coerceIn(r * 1.4f, w() - r * 1.4f), py)
    }

    /** Where the pointing finger touches: just inside the button's corner nearest Jugnu. */
    private fun aim(t: RectF): Pair<Float, Float> {
        val ix = min(16 * dp, t.width() * 0.25f); val iy = min(10 * dp, t.height() * 0.3f)
        val right = x > t.centerX()
        return Pair(if (right) t.right - ix else t.left + ix, t.top + iy)
    }

    private fun gStroke() = JugnuMotion.stroke(gKind ?: "scroll", w(), h(), dp)

    private fun gestureBody(p: JugnuMotion.Pose, bob: Float): Pair<Float, Float> {
        val (ox, oy) = JugnuMotion.bodyOffset(gKind ?: "scroll", r)
        return Pair((p.px + ox).coerceIn(r * 1.4f, w() - r * 1.4f), (p.py + oy + bob).coerceIn(r * 1.4f, h() - r * 1.4f))
    }

    private fun travel(ex: Float, ey: Float, then: Mode) {
        alphaWant = 1f
        p0x = x; p0y = y; p1x = ex; p1y = ey
        val d = hypot(ex - x, ey - y)
        // A curve, not a line: the control point sits off to one side, a quarter of the distance away.
        val nx = -(ey - y) / max(d, 1f); val ny = (ex - x) / max(d, 1f)
        val bend = d * 0.28f * (if (ex > x) -1f else 1f)
        cx = (x + ex) / 2 + nx * bend; cy = (y + ey) / 2 + ny * bend - d * 0.08f
        travelDur = (0.55f + d / max(h(), 1f) * 0.75f).coerceIn(0.55f, 1.15f)
        travelT = 0f; afterTravel = then; ripple = -1f
        go(Mode.TRAVEL)
    }

    private fun easeInOut(t: Float) = if (t < 0.5f) 4 * t * t * t else 1 - (-2 * t + 2).pow(3) / 2

    private var running = false
    private var last = 0L
    private val frame = object : Choreographer.FrameCallback {
        override fun doFrame(now: Long) {
            if (!running) return
            val dt = if (last == 0L) 0.016f else ((now - last) / 1e9f).coerceIn(0f, 0.05f)
            last = now
            step(dt); invalidate()   // a full-screen hardware layer: Android redraws the whole layer anyway (API 28+)
            if (mode == Mode.GONE && dots.isEmpty()) { running = false; last = 0L; return }
            Choreographer.getInstance().postFrameCallback(this)
        }
    }

    private fun start() { if (!running) { running = true; last = 0L; Choreographer.getInstance().postFrameCallback(frame) } }
    fun stop() { running = false; mode = Mode.GONE; dots.clear(); gKind = null; bubA = 0f; bubWant = 0f; bubText = null }

    private fun rest() {
        target = null; gKind = null
        if (bubWant > 0f) {
            // still talking: back to the handle, the words with it; it fades once they have
            restAfterBubble = true
            val (a, b) = homeHere()
            if (mode != Mode.IDLE || hypot(a - x, b - y) > 6 * dp) travel(a, b, Mode.IDLE)
        } else { alphaWant = 0f; if (mode != Mode.GONE) go(Mode.IDLE) }
    }

    private fun step(dt: Float) {
        if (restPending) { restPending = false; rest() }
        clock += dt; modeClock += dt
        alphaNow += (alphaWant - alphaNow) * min(1f, dt * 6f)
        if (alphaWant == 0f && alphaNow < 0.02f && mode != Mode.GONE) { mode = Mode.GONE; alphaNow = 0f; bubA = 0f; bubWant = 0f }
        val ox = x; val oy = y
        when (mode) {
            Mode.TRAVEL -> {
                travelT = min(1f, travelT + dt / travelDur)
                // flying to start a gesture: aim at where the loop really starts, even if the window was laid out since
                if (afterTravel == Mode.GESTURE && gKind != null) gestureBody(JugnuMotion.pose(gStroke(), 0f), 0f).let { (a, b) -> p1x = a; p1y = b }
                val e = easeInOut(travelT); val u = 1 - e
                x = u * u * p0x + 2 * u * e * cx + e * e * p1x
                y = u * u * p0y + 2 * u * e * cy + e * e * p1y
                spawnTrail(5, 1f)
                if (travelT >= 1f) {
                    if (afterTravel == Mode.POINT) { ripple = 0f; burst(10) }
                    if (afterTravel == Mode.GESTURE && gKind == null) go(Mode.IDLE) else go(afterTravel)
                }
            }
            Mode.POINT -> {
                // Pointing while she listens: a slow figure-of-eight around the perch, a quicker pulse while it talks.
                val t = target
                if (t != null) {
                    val (px, py) = perch(t)
                    val w = if (modeClock < 2.2f || talking) 0.25f else 1f   // after the words: circle the button
                    val a = clock * 1.6f
                    val k = JugnuMotion.smooth(modeClock / 0.6f)          // ease into the sway: no jump on landing
                    x = px + k * (sin(a) * 6 * dp * w + (if (w == 1f) cos(a * 0.5f) * 10 * dp else 0f))
                    y = py + k * sin(a * 2) * 4 * dp
                }
                if (rnd.nextFloat() < dt * 5) spawnTrail(1, 0.5f)
            }
            Mode.GESTURE -> {
                if (gKind == null) go(Mode.IDLE) else {
                    val p = JugnuMotion.pose(gStroke(), max(0f, modeClock - JugnuMotion.REACH))
                    gPose = p
                    val bob = sin(clock * 2.1f) * 2.5f * dp * JugnuMotion.smooth(modeClock / 0.6f)
                    val (bx, by) = gestureBody(p, bob)
                    x = bx; y = by
                    if (p.grip > 0.9f && p.streakAlpha > 0.9f && rnd.nextFloat() < dt * 14) spawnAt(p.px, p.py)
                }
            }
            Mode.IDLE -> {
                if (alphaWant > 0f) { y += sin(clock * 2.1f) * 0.35f * dp; x += cos(clock * 1.3f) * 0.2f * dp }
                if (rnd.nextFloat() < dt * 3) spawnTrail(1, 0.4f)
            }
            Mode.THINK -> {
                if (rnd.nextFloat() < dt * 18) {   // sparkles spun off in a ring
                    val a = clock * 5f + rnd.nextFloat() * 0.6f
                    dots.add(Dot(x + cos(a) * r * 1.6f, y + sin(a) * r * 1.6f, cos(a + PI.toFloat() / 2) * 60 * dp, sin(a + PI.toFloat() / 2) * 60 * dp, 0f, 0.7f, 3.5f * dp, true, rnd.nextFloat() * 6))
                }
                y += sin(clock * 3f) * 0.3f * dp
            }
            Mode.SHY -> { shy = min(1f, shy + dt * 2f) }
            Mode.CELEBRATE -> {
                hop = abs(sin(modeClock * 7f)) * (1 - min(1f, modeClock / 1.4f)) * 18 * dp
                if (modeClock < 0.8f && rnd.nextFloat() < dt * 30) burst(1)
                if (modeClock > 1.8f) { if (bubWant == 0f) alphaWant = 0f else restAfterBubble = true }
            }
            Mode.GONE -> {}
        }
        if (mode != Mode.SHY) shy = max(0f, shy - dt * 3f)
        vx = (x - ox) / max(dt, 0.001f); vy = (y - oy) / max(dt, 0.001f)
        // blink every few seconds, never while shut
        if (clock > blinkAt) { blink = 1f; blinkAt = clock + 2.6f + rnd.nextFloat() * 2.4f }
        blink = max(0f, blink - dt * 7f)
        if (ripple >= 0f) { ripple += dt; if (ripple > 1.15f) ripple = -1f }
        stepBubble(dt)
        val it = dots.iterator()
        while (it.hasNext()) { val d = it.next(); d.age += dt; d.x += d.vx * dt; d.y += d.vy * dt; d.vx *= 0.94f; d.vy = d.vy * 0.94f + 12 * dp * dt; if (d.age >= d.life) it.remove() }
        if (dots.size > 200) dots.subList(0, dots.size - 200).clear()
    }

    private fun stepBubble(dt: Float) {
        bubA = if (bubWant > bubA) min(bubWant, bubA + dt / 0.22f) else max(bubWant, bubA - dt * bubFadeRate)
        bubPop = min(1f, bubPop + dt * 0.6f)   // 0.94 back to 1 in a tenth of a second
        if (bubA <= 0f && bubWant == 0f) {
            bubText = null; bubLayout = null; bubPlaced = false; bubBelow = null
            if (restAfterBubble) { restAfterBubble = false; alphaWant = 0f }
            return
        }
        if (bubLayout == null) return
        // keep clear of the button it points at, or of the path its finger drags along
        val t = target
        val avoid = when {
            t != null && (mode == Mode.POINT || (mode == Mode.TRAVEL && afterTravel == Mode.POINT)) ->
                JugnuMotion.Box(t.left - 8 * dp, t.top - 8 * dp, t.right + 8 * dp, t.bottom + 8 * dp)
            gKind != null -> gStroke().let { s ->
                val m = 30 * dp
                JugnuMotion.Box(min(s.sx, s.ex) - m, min(s.sy, s.ey) - m, max(s.sx, s.ex) + m, max(s.sy, s.ey) + m)
            }
            else -> null
        }
        val (box, below) = JugnuMotion.placeBubble(bubW, bubH, x, y - hop, r * 1.15f, w(), h(), 12 * dp, tailH + 4 * dp, avoid, bubBelow)
        bubBelow = below
        if (!bubPlaced) { bubL = box.l; bubT = box.t; bubPlaced = true }
        else {
            // follow Jugnu closely, with a touch of lag so a side change glides instead of jumping
            val k = min(1f, dt * 14f)
            bubL += (box.l - bubL) * k; bubT += (box.t - bubT) * k
        }
    }

    private fun spawnTrail(n: Int, strength: Float) {
        repeat(n) {
            val j = r * 0.5f
            dots.add(Dot(x + (rnd.nextFloat() - 0.5f) * j, y + (rnd.nextFloat() - 0.5f) * j,
                (rnd.nextFloat() - 0.5f) * 30 * dp, (rnd.nextFloat() - 0.5f) * 30 * dp, 0f,
                0.55f + rnd.nextFloat() * 0.5f * strength, (3.5f + rnd.nextFloat() * 5.5f) * dp * (0.6f + 0.4f * strength),
                rnd.nextFloat() < 0.22f, rnd.nextFloat() * 6))
        }
    }

    /** A few sparks shed by the hand as it drags. */
    private fun spawnAt(sx: Float, sy: Float) {
        dots.add(Dot(sx + (rnd.nextFloat() - 0.5f) * 8 * dp, sy + (rnd.nextFloat() - 0.5f) * 8 * dp,
            (rnd.nextFloat() - 0.5f) * 24 * dp, (rnd.nextFloat() - 0.5f) * 24 * dp, 0f, 0.5f + rnd.nextFloat() * 0.3f,
            (2.5f + rnd.nextFloat() * 3f) * dp, rnd.nextFloat() < 0.3f, rnd.nextFloat() * 6))
    }

    private fun burst(n: Int) {
        repeat(n) {
            val a = rnd.nextFloat() * 2 * PI.toFloat(); val s = (60 + rnd.nextFloat() * 160) * dp
            dots.add(Dot(x, y, cos(a) * s, sin(a) * s - 40 * dp, 0f, 0.6f + rnd.nextFloat() * 0.6f, (3f + rnd.nextFloat() * 4f) * dp, rnd.nextFloat() < 0.5f, rnd.nextFloat() * 6))
        }
    }

    // ---------------------------------------------------------------- drawing

    private fun mix(a: Int, b: Int, f: Float): Int = Color.rgb(
        (Color.red(a) + (Color.red(b) - Color.red(a)) * f).toInt(),
        (Color.green(a) + (Color.green(b) - Color.green(a)) * f).toInt(),
        (Color.blue(a) + (Color.blue(b) - Color.blue(a)) * f).toInt())

    private fun trailColour(age: Float): Int {
        val p = (age * (trailCols.size - 1)).coerceIn(0f, trailCols.size - 1.001f)
        val i = p.toInt()
        return mix(trailCols[i], trailCols[i + 1], p - i)
    }

    override fun onDraw(c: Canvas) {
        if (mode == Mode.GONE && dots.isEmpty()) return
        val A = alphaNow
        // the trail and sparkles
        for (d in dots) {
            val f = d.age / d.life
            val col = trailColour(f)
            val a = ((1 - f) * (1 - f * 0.5f) * 255 * max(A, 0.3f)).toInt().coerceAtMost(255)
            if (d.star) drawStar(c, d.x, d.y, d.size * (1.2f - f * 0.5f), d.spin + d.age * 3, col, a)
            else {
                paint.shader = null; paint.color = col
                paint.alpha = a / 4; c.drawCircle(d.x, d.y, d.size * (2.6f - f), paint)   // its glow
                paint.alpha = a; c.drawCircle(d.x, d.y, d.size * (1 - f * 0.6f), paint)
            }
        }
        if (mode == Mode.GONE) return
        val yy = y - hop
        // the landing ripple around the button
        val t = target
        if (ripple >= 0f && t != null) {
            val g = ripple / 0.9f  // the second ring runs to 1.15 s
            for (k in 0..1) {
                val gk = (g - k * 0.25f).coerceIn(0f, 1f); if (g < k * 0.25f) continue
                ring.strokeWidth = (8 - 6 * gk) * dp; ring.color = if (k == 0) Color.rgb(255, 214, 128) else Color.parseColor("#FF6FA8")
                ring.alpha = ((1 - gk) * 235 * A).toInt()
                val grow = 6 * dp + gk * 30 * dp
                val rr = RectF(t.left - grow, t.top - grow, t.right + grow, t.bottom + grow)
                c.drawRoundRect(rr, min(rr.width(), rr.height()) / 2, min(rr.width(), rr.height()) / 2, ring)
            }
        }
        val talk = if (talking && mode == Mode.POINT) 0.08f * abs(sin(clock * 11f)) else 0f
        val breathe = 1f + 0.05f * sin(clock * 2.4f) + talk
        val dim = 1f - 0.45f * shy
        // outer halo: warm, tinted pink at its edge
        val halo = r * 3.1f * breathe
        paint.shader = RadialGradient(x, yy, halo, intArrayOf(Color.argb((190 * A * dim).toInt(), 255, 196, 112),
            Color.argb((95 * A * dim).toInt(), 255, 111, 168), Color.TRANSPARENT), floatArrayOf(0f, 0.45f, 1f), Shader.TileMode.CLAMP)
        c.drawCircle(x, yy, halo, paint)
        paint.shader = null

        // which hand is busy, and where it reaches: a pointing hand at the button, or a hand dragging the screen
        val reach = JugnuMotion.smooth((modeClock / JugnuMotion.REACH))
        var busySide = 0f                                  // -1 left hand, 1 right hand, 0 both resting
        var handX = 0f; var handY = 0f
        val p = gPose
        if (mode == Mode.POINT && t != null) {
            val (ax, ay) = aim(t)
            val dir = atan2(ay - yy, ax - x)
            val back = (1 - JugnuMotion.press(clock)) * 7 * dp
            handX = ax - cos(dir) * back; handY = ay - sin(dir) * back
            busySide = if (ax < x) -1f else 1f
        } else if (mode == Mode.GESTURE && p != null && gKind != null) {
            handX = p.px; handY = p.py
            busySide = if (p.px < x) -1f else 1f
            drawStreak(c, p, A)
        }
        // resting hands peek out from behind the body
        val sway = (-vx / (900 * dp)).coerceIn(-0.3f, 0.3f) * r
        val bobH = sin(clock * 2.4f + 0.8f) * 1.5f * dp
        for (s in floatArrayOf(-1f, 1f)) {
            if (s == busySide && reach > 0.02f) continue
            drawMitt(c, x + s * r * 0.98f + sway, yy + r * 0.42f + bobH, r * 0.27f, A * dim)
        }
        if (busySide != 0f) {
            val restX = x + busySide * r * 0.98f; val restY = yy + r * 0.42f
            val hx = JugnuMotion.lerp(restX, handX, reach); val hy = JugnuMotion.lerp(restY, handY, reach)
            if (mode == Mode.POINT) drawPointingArm(c, hx, hy, yy, A)
            else drawGrabArm(c, hx, hy, yy, p?.grip ?: 0f, A)
        }

        // the body: stretched a little along its flight
        val speed = hypot(vx, vy)
        val stretch = 1f + min(0.32f, speed / (2200 * dp))
        val ang = atan2(vy, vx) * 180f / PI.toFloat()
        c.save(); c.translate(x, yy); c.rotate(ang); c.scale(stretch * breathe, breathe / stretch)
        paint.shader = RadialGradient(-r * 0.25f, -r * 0.3f, r * 1.15f, intArrayOf(
            Color.argb((255 * A).toInt(), 255, 249, 228), Color.argb((255 * A).toInt(), 255, 214, 128),
            Color.argb((255 * A).toInt(), 255, 168, 92)), floatArrayOf(0f, 0.5f, 1f), Shader.TileMode.CLAMP)
        paint.alpha = (255 * dim).toInt()
        c.drawCircle(0f, 0f, r, paint)
        c.restore()
        paint.shader = null
        // the face: eyes look where it is going, at its hand, or at the button
        val lookA: Float; val lookD: Float
        if (speed > 40 * dp && mode != Mode.GESTURE) { lookA = atan2(vy, vx); lookD = 1f }
        else if (busySide != 0f) { lookA = atan2(handY - yy, handX - x); lookD = 0.85f }
        else if (t != null) { lookA = atan2(t.centerY() - yy, t.centerX() - x); lookD = 0.8f }
        else { lookA = sin(clock * 0.7f) * 0.8f; lookD = 0.35f }
        val lx = cos(lookA) * r * 0.16f * lookD; val ly = sin(lookA) * r * 0.12f * lookD
        val ex = r * 0.34f; val ey = -r * 0.06f
        val shut = max(blink, shy)
        for (s in floatArrayOf(-1f, 1f)) {
            val px = x + s * ex + lx; val py = yy + ey + ly
            if (shut > 0.6f) {
                // shut: a little smiling arc
                lid.strokeWidth = 2.4f * dp; lid.alpha = (255 * A).toInt()
                c.drawArc(RectF(px - r * 0.17f, py - r * 0.12f, px + r * 0.17f, py + r * 0.14f), 20f, 140f, false, lid)
            } else {
                val eh = r * 0.24f * (1 - shut)
                eye.alpha = (255 * A).toInt()
                c.drawOval(RectF(px - r * 0.12f, py - eh, px + r * 0.12f, py + eh), eye)
                glint.alpha = (255 * A).toInt()
                c.drawCircle(px + r * 0.04f, py - eh * 0.45f, r * 0.045f, glint)
            }
        }
        // cheeks: a touch of pink, so it reads as a face and not a ball
        paint.color = Color.parseColor("#FF6FA8"); paint.alpha = (70 * A * dim).toInt()
        c.drawCircle(x - r * 0.55f + lx, yy + r * 0.28f + ly, r * 0.14f, paint)
        c.drawCircle(x + r * 0.55f + lx, yy + r * 0.28f + ly, r * 0.14f, paint)

        drawBubble(c, A)
    }

    /** A soft arm from the body's edge to the hand: a gentle curve, amber edge, gold inside. The hand goes on top. */
    private fun drawArm(c: Canvas, hx: Float, hy: Float, yy: Float, A: Float) {
        val d = atan2(hy - yy, hx - x)
        val sx = x + cos(d) * r * 0.78f; val sy = yy + sin(d) * r * 0.78f
        val mx = (sx + hx) / 2; val my = (sy + hy) / 2
        val len = hypot(hx - sx, hy - sy)
        val bend = len * 0.12f
        armPath.reset(); armPath.moveTo(sx, sy)
        armPath.quadTo(mx - sin(d) * bend, my + cos(d) * bend, hx, hy)
        arm.shader = null
        arm.strokeWidth = r * 0.24f + 2.4f * dp; arm.color = handEdge.color; arm.alpha = (220 * A).toInt()
        c.drawPath(armPath, arm)
        arm.strokeWidth = r * 0.24f; arm.color = handFill.color; arm.alpha = (255 * A).toInt()
        c.drawPath(armPath, arm)
    }

    /** The pointing hand: a round palm and one finger whose tip is at `tx, ty`, pressing in and out softly. */
    private fun drawPointingArm(c: Canvas, tx: Float, ty: Float, yy: Float, A: Float) {
        val d = atan2(ty - yy, tx - x)
        val palmR = r * 0.34f; val finger = r * 0.52f; val fw = r * 0.24f
        val pcx = tx - cos(d) * (finger + palmR * 0.45f); val pcy = ty - sin(d) * (finger + palmR * 0.45f)
        drawArm(c, pcx, pcy, yy, A)
        c.save(); c.translate(pcx, pcy); c.rotate(d * 180f / PI.toFloat())
        val e = 1.2f * dp
        val side = if (cos(d) >= 0) -1f else 1f       // the thumb sits on the upper side of the hand
        for (pass in 0..1) {
            val grow = if (pass == 0) e else 0f
            val pnt = if (pass == 0) handEdge else handFill
            pnt.alpha = ((if (pass == 0) 220 else 255) * A).toInt()
            c.drawRoundRect(RectF(0f - grow, -fw / 2 - grow, palmR * 0.45f + finger + grow, fw / 2 + grow), fw / 2 + grow, fw / 2 + grow, pnt)
            c.drawCircle(0f, 0f, palmR + grow, pnt)
            c.drawCircle(palmR * 0.25f, side * palmR * 0.85f, r * 0.12f + grow, pnt)
        }
        c.restore()
    }

    /** The dragging hand: an open palm with three fingers that curl in as it grips the glass, and a soft touch mark
     *  under it while it holds on. */
    private fun drawGrabArm(c: Canvas, hx: Float, hy: Float, yy: Float, grip: Float, A: Float) {
        if (grip > 0.05f) {
            paint.shader = RadialGradient(hx, hy, r * 1.1f, intArrayOf(Color.argb((110 * grip * A).toInt(), 255, 255, 255), Color.TRANSPARENT),
                floatArrayOf(0f, 1f), Shader.TileMode.CLAMP)
            c.drawCircle(hx, hy, r * 1.1f, paint); paint.shader = null
        }
        drawArm(c, hx, hy, yy, A)
        val d = atan2(hy - yy, hx - x)
        val palmR = r * 0.36f * (1 - 0.08f * grip)
        val fingerR = r * 0.13f
        val e = 1.2f * dp
        for (pass in 0..1) {
            val grow = if (pass == 0) e else 0f
            val pnt = if (pass == 0) handEdge else handFill
            pnt.alpha = ((if (pass == 0) 220 else 255) * A).toInt()
            for (k in -1..1) {
                val a = d + k * 0.55f
                val dist = palmR * (1.05f - 0.42f * grip)
                c.drawCircle(hx + cos(a) * dist, hy + sin(a) * dist, fingerR + grow, pnt)
            }
            c.drawCircle(hx, hy, palmR + grow, pnt)
        }
    }

    /** A resting hand: a small round mitt. */
    private fun drawMitt(c: Canvas, mx: Float, my: Float, mr: Float, A: Float) {
        handEdge.alpha = (200 * A).toInt(); c.drawCircle(mx, my, mr + 1.2f * dp, handEdge)
        handFill.alpha = (255 * A).toInt(); c.drawCircle(mx, my, mr, handFill)
    }

    /** The light the dragging finger leaves on the glass: from where it grabbed to where it is, brightest at the hand. */
    private fun drawStreak(c: Canvas, p: JugnuMotion.Pose, A: Float) {
        if (p.streakAlpha <= 0.01f || p.streak <= 0.01f) return
        val s = gStroke()
        val ex = JugnuMotion.lerp(s.sx, s.ex, p.streak); val ey = JugnuMotion.lerp(s.sy, s.ey, p.streak)
        val a = p.streakAlpha * A
        streak.shader = LinearGradient(s.sx, s.sy, ex, ey, intArrayOf(Color.argb(0, 255, 214, 128), Color.argb((150 * a).toInt(), 255, 214, 128)),
            floatArrayOf(0f, 1f), Shader.TileMode.CLAMP)
        streak.strokeWidth = 14 * dp
        c.drawLine(s.sx, s.sy, ex, ey, streak)
        streak.shader = LinearGradient(s.sx, s.sy, ex, ey, intArrayOf(Color.argb(0, 255, 255, 255), Color.argb((200 * a).toInt(), 255, 255, 255)),
            floatArrayOf(0f, 1f), Shader.TileMode.CLAMP)
        streak.strokeWidth = 4 * dp
        c.drawLine(s.sx, s.sy, ex, ey, streak)
        streak.shader = null
    }

    /** The speech bubble: dark, solid, rounded, with a small tail that points at Jugnu. */
    private fun drawBubble(c: Canvas, A: Float) {
        val lay = bubLayout ?: return
        val a = bubA * A
        if (a <= 0.01f || !bubPlaced) return
        val below = bubBelow ?: true
        val box = RectF(bubL, bubT, bubL + bubW, bubT + bubH)
        val scale = JugnuMotion.lerp(0.92f, 1f, JugnuMotion.smooth(bubA)) * bubPop
        val tx = JugnuMotion.tailX(x, JugnuMotion.Box(box.left, box.top, box.right, box.bottom), corner + 4 * dp)
        val ty = if (below) box.top else box.bottom
        c.save()
        c.scale(scale, scale, tx, ty)   // it grows out of its tail, towards Jugnu
        bubblePath.reset()
        bubblePath.addRoundRect(box, corner, corner, Path.Direction.CW)
        val tw = 9 * dp
        if (below) { bubblePath.moveTo(tx - tw, ty + 1); bubblePath.quadTo(tx - 2 * dp, ty - tailH * 0.4f, tx, ty - tailH); bubblePath.quadTo(tx + 2 * dp, ty - tailH * 0.4f, tx + tw, ty + 1) }
        else { bubblePath.moveTo(tx - tw, ty - 1); bubblePath.quadTo(tx - 2 * dp, ty + tailH * 0.4f, tx, ty + tailH); bubblePath.quadTo(tx + 2 * dp, ty + tailH * 0.4f, tx + tw, ty - 1) }
        bubblePath.close()
        // a soft lift under it, so it sits on a white screen without a heavy border
        c.save(); c.translate(0f, 2 * dp); bubbleShade.alpha = (46 * a).toInt(); c.drawPath(bubblePath, bubbleShade); c.restore()
        bubbleBg.alpha = (240 * a).toInt(); c.drawPath(bubblePath, bubbleBg)
        bubbleRim.alpha = (36 * a).toInt(); c.drawRoundRect(box, corner, corner, bubbleRim)
        c.save(); c.translate(box.left + padH, box.top + padV)
        bubblePaint.alpha = (255 * a).toInt()
        lay.draw(c)
        c.restore()
        c.restore()
    }

    private fun drawStar(c: Canvas, sx: Float, sy: Float, s: Float, rot: Float, col: Int, a: Int) {
        path.reset()
        for (i in 0 until 8) {
            val ang = rot + i * PI.toFloat() / 4
            val rr = if (i % 2 == 0) s * 1.6f else s * 0.42f
            val px = sx + cos(ang) * rr; val py = sy + sin(ang) * rr
            if (i == 0) path.moveTo(px, py) else path.lineTo(px, py)
        }
        path.close()
        paint.shader = null; paint.color = col; paint.alpha = a
        c.drawPath(path, paint)
    }
}
