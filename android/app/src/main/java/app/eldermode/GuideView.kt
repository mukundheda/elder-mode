package app.eldermode

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Shader
import android.view.Choreographer
import android.view.View
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.random.Random

/** The glide guide (build 8, Mukund: "the full thing for the Glide"): a small warm firefly with eyes that flies to the
 *  button she should press, leaving a trail of light, lands with a ripple, points while the Helper talks, circles the
 *  button while it waits, spins while it thinks, hides with its eyes shut on a PIN screen, and hops on done.
 *  Drawn on one full-screen window that never takes a touch. It only moves while it is on screen. */
class GuideView(ctx: Context, private val dp: Float) : View(ctx) {
    enum class Mode { IDLE, TRAVEL, POINT, THINK, SHY, CELEBRATE, GONE }

    var mode = Mode.GONE; private set
    var talking = false
    private var x = 0f; private var y = 0f            // the orb's centre, in this view's coordinates
    private var target: RectF? = null
    private var home = Pair(0f, 0f)                   // where it rests (beside the Help handle)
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

    private val r get() = 23 * dp                     // the core's radius (46 dp across: big enough to find at a glance)

    init { setLayerType(LAYER_TYPE_HARDWARE, null) }

    // ---------------------------------------------------------------- what the Helper asks of it

    /** Rest beside the Help handle. `hx, hy` are screen coordinates. */
    fun idleAt(hx: Float, hy: Float) {
        home = Pair(hx, hy)
        if (mode == Mode.GONE) { appear(hx, hy) }
        if (mode != Mode.TRAVEL) go(Mode.IDLE)
    }

    /** Fly to the button `rect` (screen coordinates), then point at it. A fly from nowhere starts at the handle. */
    fun flyTo(rect: Rect) {
        getLocationOnScreen(loc)
        val t = RectF(rect.left - loc[0].toFloat(), rect.top - loc[1].toFloat(), rect.right - loc[0].toFloat(), rect.bottom - loc[1].toFloat())
        val (ex, ey) = perch(t)
        if (mode == Mode.GONE) appear(home.first - loc[0], home.second - loc[1])
        if (target != null && mode == Mode.POINT && abs(ex - x) < 4 * dp && abs(ey - y) < 4 * dp) { target = t; return }
        target = t
        travel(ex, ey, Mode.POINT)
    }

    /** "फिर से बताओ": go back to the handle and fly to the same button again. */
    fun replay() {
        val t = target ?: return
        getLocationOnScreen(loc)
        x = home.first - loc[0]; y = home.second - loc[1]; dots.clear()
        val (ex, ey) = perch(t)
        travel(ex, ey, Mode.POINT)
    }

    fun think() { target = null; if (mode == Mode.GONE) appear(home.first, home.second); if (mode != Mode.TRAVEL) go(Mode.THINK) else afterTravel = Mode.THINK }

    /** A PIN screen: it flies to the top corner and shuts its eyes. It sees nothing there and says so. */
    fun shy() {
        target = null
        if (mode == Mode.GONE) appear(width - 60 * dp, 150 * dp)
        travel(width - 56 * dp, 140 * dp, Mode.SHY)
    }

    fun celebrate() { if (mode == Mode.GONE) return; target = null; go(Mode.CELEBRATE); burst(40) }

    /** Fades away; the trail finishes its life first. */
    fun dismiss() { target = null; alphaWant = 0f; if (mode != Mode.GONE) go(Mode.IDLE) }

    fun isOut() = mode != Mode.GONE

    // ---------------------------------------------------------------- motion

    private fun appear(ax: Float, ay: Float) {
        x = ax; y = ay; dots.clear(); clock = 0f; alphaNow = 0f; alphaWant = 1f; shy = 0f
        mode = Mode.IDLE; start()
    }

    private fun go(m: Mode) { if (mode != m) { mode = m; modeClock = 0f }; if (m != Mode.GONE && alphaWant == 0f && m != Mode.IDLE) alphaWant = 1f }

    /** The orb sits just outside the button's top-right corner (or top-left near the right edge), so it never covers the words. */
    private fun perch(t: RectF): Pair<Float, Float> {
        val off = r * 0.9f
        val right = t.right + off < width - r * 1.4f
        val px = if (right) t.right + off * 0.35f else t.left - off * 0.35f
        val py = max(t.top - off * 0.35f, r * 2.5f)
        return Pair(px.coerceIn(r * 1.4f, width - r * 1.4f), py)
    }

    private fun travel(ex: Float, ey: Float, then: Mode) {
        alphaWant = 1f
        p0x = x; p0y = y; p1x = ex; p1y = ey
        val d = hypot(ex - x, ey - y)
        // A curve, not a line: the control point sits off to one side, a quarter of the distance away.
        val nx = -(ey - y) / max(d, 1f); val ny = (ex - x) / max(d, 1f)
        val bend = d * 0.28f * (if (ex > x) -1f else 1f)
        cx = (x + ex) / 2 + nx * bend; cy = (y + ey) / 2 + ny * bend - d * 0.08f
        travelDur = (0.55f + d / max(height, 1) * 0.75f).coerceIn(0.55f, 1.15f)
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
            step(dt); invalidate()
            if (mode == Mode.GONE && dots.isEmpty()) { running = false; last = 0L; return }
            Choreographer.getInstance().postFrameCallback(this)
        }
    }

    private fun start() { if (!running) { running = true; last = 0L; Choreographer.getInstance().postFrameCallback(frame) } }
    fun stop() { running = false; mode = Mode.GONE; dots.clear() }

    private fun step(dt: Float) {
        clock += dt; modeClock += dt
        alphaNow += (alphaWant - alphaNow) * min(1f, dt * 6f)
        if (alphaWant == 0f && alphaNow < 0.02f && mode != Mode.GONE) { mode = Mode.GONE; alphaNow = 0f }
        val ox = x; val oy = y
        when (mode) {
            Mode.TRAVEL -> {
                travelT = min(1f, travelT + dt / travelDur)
                val e = easeInOut(travelT); val u = 1 - e
                x = u * u * p0x + 2 * u * e * cx + e * e * p1x
                y = u * u * p0y + 2 * u * e * cy + e * e * p1y
                spawnTrail(5, 1f)
                if (travelT >= 1f) { ripple = 0f; burst(10); go(afterTravel) }
            }
            Mode.POINT -> {
                // Pointing while she listens: a slow figure-of-eight around the perch, a quicker pulse while it talks.
                val t = target
                if (t != null) {
                    val (px, py) = perch(t)
                    val w = if (modeClock < 2.2f || talking) 0.25f else 1f   // after the words: circle the button
                    val a = clock * 1.6f
                    x = px + sin(a) * 6 * dp * w + (if (w == 1f) cos(a * 0.5f) * 10 * dp else 0f)
                    y = py + sin(a * 2) * 4 * dp
                }
                if (rnd.nextFloat() < dt * 5) spawnTrail(1, 0.5f)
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
                if (modeClock > 1.8f) alphaWant = 0f
            }
            Mode.GONE -> {}
        }
        if (mode != Mode.SHY) shy = max(0f, shy - dt * 3f)
        vx = (x - ox) / max(dt, 0.001f); vy = (y - oy) / max(dt, 0.001f)
        // blink every few seconds, never while shut
        if (clock > blinkAt) { blink = 1f; blinkAt = clock + 2.6f + rnd.nextFloat() * 2.4f }
        blink = max(0f, blink - dt * 7f)
        if (ripple >= 0f) { ripple += dt; if (ripple > 1.15f) ripple = -1f }
        val it = dots.iterator()
        while (it.hasNext()) { val d = it.next(); d.age += dt; d.x += d.vx * dt; d.y += d.vy * dt; d.vx *= 0.94f; d.vy = d.vy * 0.94f + 12 * dp * dt; if (d.age >= d.life) it.remove() }
        if (dots.size > 200) dots.subList(0, dots.size - 200).clear()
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
        // the pointer: a soft tip leaning toward the button while it points
        if (t != null && (mode == Mode.POINT)) {
            val ang = atan2(t.centerY() - yy, t.centerX() - x)
            val tip = r * 1.75f
            path.reset()
            path.moveTo(x + cos(ang) * tip, yy + sin(ang) * tip)
            path.lineTo(x + cos(ang + 0.55f) * r * 0.9f, yy + sin(ang + 0.55f) * r * 0.9f)
            path.lineTo(x + cos(ang - 0.55f) * r * 0.9f, yy + sin(ang - 0.55f) * r * 0.9f)
            path.close()
            paint.shader = null; paint.color = Color.rgb(255, 205, 120); paint.alpha = (235 * A).toInt()
            c.drawPath(path, paint)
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
        // the face: eyes look where it is going, or at the button
        val lookA: Float; val lookD: Float
        if (speed > 40 * dp) { lookA = atan2(vy, vx); lookD = 1f }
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
                val h = r * 0.24f * (1 - shut)
                eye.alpha = (255 * A).toInt()
                c.drawOval(RectF(px - r * 0.12f, py - h, px + r * 0.12f, py + h), eye)
                glint.alpha = (255 * A).toInt()
                c.drawCircle(px + r * 0.04f, py - h * 0.45f, r * 0.045f, glint)
            }
        }
        // cheeks: a touch of pink, so it reads as a face and not a ball
        paint.shader = null; paint.color = Color.parseColor("#FF6FA8"); paint.alpha = (70 * A * dim).toInt()
        c.drawCircle(x - r * 0.55f + lx, yy + r * 0.28f + ly, r * 0.14f, paint)
        c.drawCircle(x + r * 0.55f + lx, yy + r * 0.28f + ly, r * 0.14f, paint)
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
