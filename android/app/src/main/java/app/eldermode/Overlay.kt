package app.eldermode

import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.content.Context
import android.graphics.BlurMaskFilter
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.PixelFormat
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.RadialGradient
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.view.animation.DecelerateInterpolator
import android.widget.TextView
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin

/** Everything the Helper draws, in the round 4 look Mukund picked (28 Nov):
 *  - rest: a small translucent handle, half off the right edge, no text (she presses it for Help)
 *  - listening and thinking: a soft, wide, blurred glow rising from the bottom edge
 *  - caption: one dark glass pill just above the gesture bar, large white words, one line
 *  - the Circle: a spotlight; the screen dims to about 60% except the target, which gets a soft white halo
 *  Only the handle takes touches. Everything else lets her tap go straight to the real button. */
class Overlay(private val ctx: Context, private val onHelp: () -> Unit, private val onHide: () -> Boolean) {
    private val wm = ctx.getSystemService(Context.WINDOW_SERVICE) as WindowManager
    private val dp = ctx.resources.displayMetrics.density
    private var handle: HandleView? = null
    private var handleParams: WindowManager.LayoutParams? = null
    private var glow: GlowView? = null
    private var dim: DimView? = null
    private var halo: HaloView? = null
    private var caption: TextView? = null
    private var xTarget: XView? = null
    private var guide: GuideView? = null

    /** Build 8: the glide guide is the main pointer unless she chose "सिर्फ़ गोला" or the phone's animations are off;
     *  then the ring (halo) alone, as before. */
    fun guideWanted(): Boolean {
        val anim = runCatching { android.provider.Settings.Global.getFloat(ctx.contentResolver, android.provider.Settings.Global.ANIMATOR_DURATION_SCALE, 1f) }.getOrDefault(1f)
        return Prefs.guideOn(ctx) && anim > 0f
    }

    private fun guideView(): GuideView = guide ?: GuideView(ctx, dp).also {
        it.sizeHint = Pair(screenW(), screenH())
        it.homeOf = { val p = handleParams; Pair(((p?.x ?: screenW()) - 18 * dp), ((p?.y ?: (screenH() * 0.26).toInt()) + handleH / 2f)) }
        wm.addView(it, params(WindowManager.LayoutParams.MATCH_PARENT, screenH(), false)); guide = it; guideOnTop = true
        val hp = handleParams
        it.idleAt(((hp?.x ?: screenW()) - 18 * dp), ((hp?.y ?: (screenH() * 0.26).toInt()) + handleH / 2f))
        raiseCaption()
    }

    /** The guide flies to `r` and points at it. */
    fun guideTo(r: Rect) { if (guideWanted()) guideView().flyTo(r) }
    fun guideReplay() { guide?.replay() }
    fun guideThink() { if (guideWanted()) guideView().think() }
    fun guideShy() { if (guideWanted()) guideView().shy() }
    fun guideCelebrate() { guide?.celebrate() }
    fun guideTalking(on: Boolean) { guide?.talking = on }
    fun guideRest() { guide?.dismiss() }
    fun guideGone() { guide?.let { it.stop(); runCatching { wm.removeView(it) } }; guide = null }

    private fun params(w: Int, h: Int, touchable: Boolean) = WindowManager.LayoutParams(
        w, h, WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
        WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
            WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS or
            (if (touchable) 0 else WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE),
        PixelFormat.TRANSLUCENT
    ).apply {
        gravity = Gravity.TOP or Gravity.START
        if (Build.VERSION.SDK_INT >= 28) layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
    }

    private fun screenW() = ctx.resources.displayMetrics.widthPixels
    private fun screenH(): Int =
        if (Build.VERSION.SDK_INT >= 30) wm.currentWindowMetrics.bounds.height() else ctx.resources.displayMetrics.heightPixels

    // ---------------------------------------------------------------- the handle (the Help button)

    /** The handle window is wider than the pill she sees, so it is easy to press. */
    private val handleW get() = (40 * dp).toInt()
    private val handleH get() = (96 * dp).toInt()

    @SuppressLint("ClickableViewAccessibility")
    fun showHelpButton() {
        if (handle != null) return
        val h = HandleView(ctx, dp).apply { contentDescription = "Help button" }
        val p = params(handleW, handleH, true).apply { x = screenW() - handleW; y = (screenH() * 0.26).toInt() }
        var downX = 0f; var downY = 0f; var startY = 0; var moved = false
        h.setOnTouchListener { _, e ->
            when (e.action) {
                MotionEvent.ACTION_DOWN -> { downX = e.rawX; downY = e.rawY; startY = p.y; moved = false }
                MotionEvent.ACTION_MOVE -> {
                    val dx = e.rawX - downX; val dy = e.rawY - downY
                    if (!moved && (abs(dx) > 12 * dp || abs(dy) > 12 * dp)) {
                        moved = true; showX()
                        // While she drags, the handle becomes a round disc under her finger (round 4 "Hide").
                        val d = (64 * dp).toInt(); p.width = d; p.height = d; h.dragging = true
                    }
                    if (moved) {
                        p.x = (e.rawX - p.width / 2).toInt(); p.y = (e.rawY - p.height / 2).toInt()
                        wm.updateViewLayout(h, p); xTarget?.hot = overX(e.rawX, e.rawY)
                    }
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    val drop = moved && e.action == MotionEvent.ACTION_UP && overX(e.rawX, e.rawY)   // a cancelled drag never hides
                    clearX()
                    if (moved) {
                        h.dragging = false; p.width = handleW; p.height = handleH
                        // It always goes back to the right edge: where it was if it could not hide, else at her finger's height.
                        p.x = screenW() - handleW
                        p.y = if (drop) startY else (e.rawY - handleH / 2).toInt().coerceIn((40 * dp).toInt(), screenH() - handleH - (120 * dp).toInt())
                        if (drop && onHide()) { hideHelpButton(); return@setOnTouchListener true }
                        wm.updateViewLayout(h, p)
                    } else if (e.action == MotionEvent.ACTION_UP) onHelp()
                }
            }
            true
        }
        wm.addView(h, p); handle = h; handleParams = p
        refreshHandle()
    }

    fun hideHelpButton() { handle?.let { it.stop(); runCatching { wm.removeView(it) } }; handle = null; handleParams = null }

    /** The X she drops the handle on to hide it (D1). Shown only while she drags. */
    private fun xCentre(): Pair<Float, Float> = Pair(screenW() / 2f, ctx.resources.displayMetrics.heightPixels - 150 * dp)
    private fun overX(x: Float, y: Float): Boolean { val (cx, cy) = xCentre(); return abs(x - cx) < 60 * dp && abs(y - cy) < 60 * dp }
    private fun showX() {
        if (xTarget != null) return
        val size = (88 * dp).toInt(); val (cx, cy) = xCentre()
        val v = XView(ctx, dp)
        wm.addView(v, params(size, size, false).apply { x = (cx - size / 2).toInt(); y = (cy - size / 2).toInt() }); xTarget = v
    }
    private fun clearX() { xTarget?.let { runCatching { wm.removeView(it) } }; xTarget = null }

    /** Moves the handle out of the way when it would sit on or near the target button. */
    fun keepButtonClear(r: Rect) {
        val h = handle ?: return; val p = handleParams ?: return
        val gap = (40 * dp).toInt()
        val mine = Rect(p.x, p.y, p.x + p.width, p.y + p.height)
        if (!Rect.intersects(mine, Rect(r.left - gap, r.top - gap, r.right + gap, r.bottom + gap))) return
        val sh = screenH()
        p.y = if (r.centerY() > sh / 2) (sh * 0.16).toInt() else (sh * 0.62).toInt()
        wm.updateViewLayout(h, p)
    }

    // ---------------------------------------------------------------- states

    private var listening = false
    private var thinking = false

    private fun refreshHandle() {
        handle?.state = when {
            listening -> HandleView.LISTEN
            thinking -> HandleView.THINK
            halo != null || circled -> HandleView.STEP
            else -> HandleView.REST
        }
        if (listening || thinking) showGlow(if (listening) 0.5f else 0.38f, listening) else hideGlow()
    }

    /** A Task is running or not. The look follows listening, thinking and the spotlight, so nothing changes here. */
    @Suppress("UNUSED_PARAMETER")
    fun setActive(on: Boolean) { refreshHandle() }
    fun setListening(on: Boolean) { listening = on; refreshHandle() }
    /** D2: while the Brain thinks, the glow stays up and the handle breathes. No spinners. */
    fun setThinking(on: Boolean) { thinking = on; refreshHandle() }

    // ---------------------------------------------------------------- the glow

    private fun showGlow(level: Float, quick: Boolean) {
        val g = glow ?: GlowView(ctx).also {
            val h = (screenH() * 0.42).toInt()
            wm.addView(it, params(WindowManager.LayoutParams.MATCH_PARENT, h, false).apply { y = screenH() - h })
            glow = it; it.alpha = 0f; it.start(); guideOnTop = false
            raiseCaption()
        }
        g.quick = quick
        g.animate().cancel(); g.animate().alpha(level).setDuration(700).setInterpolator(DecelerateInterpolator()).start()
    }

    private fun hideGlow() {
        val g = glow ?: return
        glow = null
        g.animate().cancel(); g.animate().alpha(0f).setDuration(600).withEndAction { g.stop(); runCatching { wm.removeView(g) } }.start()
    }

    // ---------------------------------------------------------------- the Circle (spotlight)

    /** Dim the screen except `r` (screen coordinates) and put a soft white halo on it. It stays until clearCircle(). */
    fun showCircle(r: Rect) {
        clearCircle()
        val d = DimView(ctx, dp, Rect(r))
        wm.addView(d, params(WindowManager.LayoutParams.MATCH_PARENT, screenH(), false)); dim = d; guideOnTop = false
        d.alpha = 0f; d.animate().alpha(1f).setDuration(500).start()
        if (guideWanted()) { guideTo(r); raiseGuide() } else {
            val pad = (34 * dp).toInt()
            val v = HaloView(ctx, dp)
            wm.addView(v, params(r.width() + 2 * pad, r.height() + 2 * pad, false).apply { x = r.left - pad; y = r.top - pad }); halo = v
            v.start()
        }
        circled = true
        raiseCaption()
        refreshHandle()
    }

    /** Windows of one type stack in the order they were added: a dim or glow added later would grey the pill, or
     *  Jugnu and its bubble. */
    private fun raiseCaption() {
        raiseGuide()
        caption?.let { c -> (c.layoutParams as? WindowManager.LayoutParams)?.let { p -> runCatching { wm.removeView(c); wm.addView(c, p) } } }
        for (b in buttons.values) (b.layoutParams as? WindowManager.LayoutParams)?.let { p -> runCatching { wm.removeView(b); wm.addView(b, p) } }
    }

    private var circled = false

    /** The guide sits above the dim (a later window of the same type stacks on top). */
    private var guideOnTop = false
    /** Only when a window was added over it since: taking the window off and back on every line would flicker. */
    private fun raiseGuide() {
        if (guideOnTop) return
        guide?.let { g -> (g.layoutParams as? WindowManager.LayoutParams)?.let { p -> runCatching { wm.removeView(g); wm.addView(g, p) } } }
        guideOnTop = true
    }

    fun clearCircle() {
        circled = false
        halo?.let { it.stop(); runCatching { wm.removeView(it) } }; halo = null
        dim?.let { runCatching { wm.removeView(it) } }; dim = null
        refreshHandle()
    }

    // ---------------------------------------------------------------- the caption pill

    /** One dark glass pill above the gesture bar; at the top when `top` (the target is down there). */
    private val fade = CaptionFade()
    private val fadeMain = android.os.Handler(android.os.Looper.getMainLooper())

    /** `spoken`: the line is being said now, and fades a few seconds after it ends (captionSpoken). Otherwise it fades
     *  on its own a little later. `stay`: never on its own (the family question with its buttons, the "one second" line). */
    fun showCaption(text: String, top: Boolean = false, trim: Boolean = false, spoken: Boolean = true, stay: Boolean = false) {
        if (!fade.show(text, spoken, stay)) return
        if (!spoken && !stay) fadeAfter(fade.silentMs)
        // Look B (his pick, 30 Nov): Jugnu says the line in a speech bubble that flies with it. The pill stays for when
        // Jugnu is off (her "सिर्फ़ गोला" choice, or the phone's animations off).
        if (guideWanted()) {
            caption?.let { it.animate().cancel(); runCatching { wm.removeView(it) } }; caption = null
            guideView().say(text, trim); raiseCaption()
            return
        }
        val c = caption ?: TextView(ctx).apply {
            setTextColor(Color.WHITE); typeface = Typeface.create(Typeface.DEFAULT, Typeface.BOLD)
            gravity = Gravity.CENTER; setLineSpacing(0f, 1.1f)
            setPadding((24 * dp).toInt(), (13 * dp).toInt(), (24 * dp).toInt(), (13 * dp).toInt())
        }.also {
            wm.addView(it, params(WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT, false)
                .apply { gravity = Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL; y = (40 * dp).toInt() })
            caption = it
        }
        // a soft fade in for a new pill; a pill caught mid fade-out comes back to full
        c.animate().cancel()
        if (c.alpha < 1f || c.parent == null || c.text.isNullOrEmpty()) { c.alpha = if (c.text.isNullOrEmpty()) 0f else c.alpha; c.animate().alpha(1f).setDuration(220).start() }
        val maxW = screenW() - (32 * dp).toInt()
        c.maxWidth = maxW
        val probe = Paint(c.paint)
        val fit = fitCaption(text, trim, maxW - c.paddingLeft - c.paddingRight - (2 * dp).toInt(), 21f) { s, sp ->
            // applyDimension follows Android 14's non-linear font scaling, the same as setTextSize
            probe.textSize = android.util.TypedValue.applyDimension(android.util.TypedValue.COMPLEX_UNIT_SP, sp, ctx.resources.displayMetrics); probe.measureText(s)
        }
        // Never maxLines=1: measureText under-measures some Devanagari lines, and one line then lost its last words on
        // his Pixel (phone test 29 Nov, "...बटन को एक"). If the measure was wrong the line wraps instead of being cut.
        c.textSize = fit.size; c.maxLines = 8; c.ellipsize = null; c.text = fit.text
        fun pill(lines: Int) = GradientDrawable().apply {
            cornerRadius = (if (lines <= 1) 100 else 22) * dp
            setColor(Color.argb(168, 16, 17, 22)); setStroke((1 * dp).toInt(), Color.argb(41, 255, 255, 255))
        }
        c.background = pill(fit.lines)
        c.post { if (c.lineCount > 1 && fit.lines == 1) c.background = pill(c.lineCount) }
        (c.layoutParams as? WindowManager.LayoutParams)?.let { p ->
            val g = (if (top) Gravity.TOP else Gravity.BOTTOM) or Gravity.CENTER_HORIZONTAL
            // build 9: at the top, below the app's header row, so the person's name (Google Pay) stays readable
            val y = ((if (top) 132 else 40) * dp).toInt()
            if (p.gravity != g || p.y != y) { p.gravity = g; p.y = y; wm.updateViewLayout(c, p) }
        }
    }

    data class Fit(val text: String, val size: Float, val lines: Int)

    /** One line if at all possible: the whole line; else, for a Step only (`trim`), the last sentence (what to do now;
     *  she hears the whole line); then a slightly smaller size; then wrapping. Words are never cut off. A question, the
     *  payment line or any other line is never trimmed: its first sentence carries the reason. */
    private fun fitCaption(text: String, trim: Boolean, maxW: Int, base: Float, measure: (String, Float) -> Float): Fit {
        var t = text.replace('\n', ' ').trim()
        if (trim && measure(t, base) > maxW) {
            val parts = t.split(Regex("(?<=[।?!.])\\s+")).filter { it.isNotBlank() }
            if (parts.size > 1) t = parts.last()
        }
        var size = base
        while (measure(t, size) > maxW && size > base * 0.86f) size -= 0.5f
        return if (measure(t, size) <= maxW) Fit(t, size, 1) else Fit(t, base, 2)
    }

    /** The line on the caption has been said: it goes a few seconds later, unless a newer one came. */
    fun captionSpoken() = fadeAfter(fade.holdMs)

    private fun fadeAfter(ms: Long) {
        val t = fade.token()
        fadeMain.postDelayed({ if (fade.due(t)) fadeOutCaption() }, ms)
    }

    /** His Pixel, 30 Nov: a soft fade, never a blink. A newer caption during the fade takes the pill back (showCaption). */
    private fun fadeOutCaption() {
        guide?.unsay(fast = false)
        val c = caption ?: return
        c.animate().cancel()
        c.animate().alpha(0f).setDuration(450).withEndAction { if (caption === c && c.alpha == 0f) removeCaption() }.start()
    }

    private fun removeCaption() { guide?.unsay(fast = true); caption?.let { it.animate().cancel(); runCatching { wm.removeView(it) } }; caption = null }

    fun clearCaption() { fade.cleared(); removeCaption() }

    // ---------------------------------------------------------------- a Step that is not a tap

    private var arrow: TextView? = null
    private var arrowAnim: ValueAnimator? = null

    /** A hint for a Step that is not a tap (swipe_down, home, back, scroll). Jugnu shows the move with its hand, looping
     *  until the screen changes (30 Nov: "Jugnu with hands to point, same as HeyClicky"). The same Step again keeps the
     *  loop running smoothly. With Jugnu off, an arrow she follows with her finger, as before. */
    fun showArrow(kind: String) {
        clearArrowGlyph()
        if (guideWanted()) { guideView().gesture(kind); raiseCaption(); return }
        guide?.endGesture()   // Jugnu was turned off mid-loop: the arrow takes over, never both
        val (glyph, yFrac) = when (kind) { "swipe_down" -> "⬇" to 0.12; "home" -> "⬇" to 0.82; else -> "⬆" to 0.55 }
        val size = (120 * dp).toInt()
        val a = TextView(ctx).apply {
            text = glyph; textSize = 52f; setTextColor(Color.WHITE); alpha = 0.92f; gravity = Gravity.CENTER
            setShadowLayer(14 * dp, 0f, 0f, Color.argb(150, 0, 0, 0))
        }
        val p = params(size, size, false).apply { x = (screenW() - size) / 2; y = (ctx.resources.displayMetrics.heightPixels * yFrac).toInt() }
        wm.addView(a, p); arrow = a
        arrowAnim = ValueAnimator.ofFloat(0f, 1f).apply { duration = 900; repeatCount = ValueAnimator.INFINITE; repeatMode = ValueAnimator.REVERSE
            addUpdateListener { a.translationY = (it.animatedValue as Float) * 30 * dp * (if (glyph == "⬆") -1 else 1) } }.also { it.start() }
    }

    fun clearArrow() { clearArrowGlyph(); guide?.endGesture() }
    private fun clearArrowGlyph() { arrowAnim?.cancel(); arrowAnim = null; arrow?.let { runCatching { wm.removeView(it) } }; arrow = null }

    // ---------------------------------------------------------------- big buttons (D3b share, D13 her yes, D13 banner)

    private val buttons = mutableMapOf<String, TextView>()

    /** One big pill she presses, at the bottom (or the top): green for "yes, do it", dark glass otherwise.
     *  `slot` names it, so the same button is replaced, never stacked. Raised above the dim and glow. */
    @SuppressLint("ClickableViewAccessibility")
    fun showButton(slot: String, text: String, green: Boolean, bottomDp: Int, onTap: () -> Unit, top: Boolean = false, widthFrac: Float = 0.86f) {
        clearButton(slot)
        val b = TextView(ctx).apply {
            this.text = text; textSize = 22f; setTextColor(Color.WHITE); gravity = Gravity.CENTER
            typeface = Typeface.create(Typeface.DEFAULT, Typeface.BOLD)
            setPadding((20 * dp).toInt(), (16 * dp).toInt(), (20 * dp).toInt(), (16 * dp).toInt())
            minHeight = (64 * dp).toInt()
            background = GradientDrawable().apply {
                cornerRadius = 100 * dp
                setColor(if (green) Color.rgb(31, 140, 76) else Color.argb(214, 16, 17, 22))
                setStroke((1 * dp).toInt(), Color.argb(60, 255, 255, 255))
            }
            contentDescription = text
            setOnClickListener { onTap() }
        }
        val p = params((screenW() * widthFrac).toInt(), WindowManager.LayoutParams.WRAP_CONTENT, true).apply {
            gravity = (if (top) Gravity.TOP else Gravity.BOTTOM) or Gravity.CENTER_HORIZONTAL; y = (bottomDp * dp).toInt()
        }
        wm.addView(b, p); buttons[slot] = b; guideOnTop = false
    }

    fun clearButton(slot: String) { buttons.remove(slot)?.let { runCatching { wm.removeView(it) } } }
    fun hasButton(slot: String) = buttons.containsKey(slot)

    /** Everything but the family share's own buttons: the banner (and her yes/no) belong to Family, which ends them. */
    fun clearAll() {
        buttons.keys.filter { !it.startsWith("family_") }.forEach { clearButton(it) }
        clearCircle(); clearArrow(); clearCaption(); clearX(); guideGone()
        glow?.let { it.animate().cancel(); it.stop(); runCatching { wm.removeView(it) } }; glow = null
    }

    // ================================================================ views

    /** The handle: a small translucent pill, half off the right edge. A faint dark edge keeps it visible on light screens. */
    class HandleView(ctx: Context, private val dp: Float) : View(ctx) {
        companion object { const val REST = 0; const val LISTEN = 1; const val THINK = 2; const val STEP = 3 }
        var state = -1; set(v) { if (field != v) { field = v; if (v == THINK) anim.start() else { anim.cancel(); phase = 0f }; slide(); invalidate() } }
        var dragging = false; set(v) { field = v; invalidate() }
        private var phase = 0f
        private var inset = 0f   // how far the pill has slid in from the edge (round 4: 22 of 1008 px when active)
        private val fill = Paint(Paint.ANTI_ALIAS_FLAG)
        private val edge = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeWidth = 1 * dp }
        private val shade = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeWidth = 1 * dp; color = Color.argb(46, 0, 0, 0) }
        private val anim = ValueAnimator.ofFloat(0f, 1f).apply { duration = 1500; repeatCount = ValueAnimator.INFINITE; repeatMode = ValueAnimator.REVERSE
            addUpdateListener { phase = it.animatedValue as Float; invalidate() } }
        private var slideAnim: ValueAnimator? = null
        private fun slide() {
            val to = if (state == LISTEN || state == THINK) 8 * dp else 0f
            slideAnim?.cancel()
            slideAnim = ValueAnimator.ofFloat(inset, to).apply { duration = 600; addUpdateListener { inset = it.animatedValue as Float; invalidate() } }.also { it.start() }
        }
        fun stop() { anim.cancel(); slideAnim?.cancel() }
        // The handle sits on the right edge, where gesture navigation's Back swipe lives. Claim the handle's own
        // small area so a press-and-drag moves the handle instead of going Back (Android 10+; 96 dp is under the 200 dp cap).
        override fun onLayout(changed: Boolean, l: Int, t: Int, r: Int, b: Int) {
            super.onLayout(changed, l, t, r, b)
            if (Build.VERSION.SDK_INT >= 29) systemGestureExclusionRects = listOf(Rect(0, 0, width, height))
        }
        override fun onDraw(c: Canvas) {
            if (dragging) {
                val r = minOf(width, height) / 2f - 2 * dp
                fill.color = Color.argb(128, 255, 255, 255); c.drawCircle(width / 2f, height / 2f, r, fill)
                edge.color = Color.argb(150, 255, 255, 255); c.drawCircle(width / 2f, height / 2f, r, edge)
                c.drawCircle(width / 2f, height / 2f, r + 1 * dp, shade)
                return
            }
            val pw = 27 * dp; val ph = 76 * dp
            val left = width - 14 * dp - inset; val top = (height - ph) / 2f
            val rect = RectF(left, top, left + pw, top + ph)
            val a = when (state) { LISTEN -> 0.5f; THINK -> 0.5f - 0.16f * phase; else -> 0.26f }
            alpha = if (state == STEP) 0.4f else 1f
            fill.color = Color.argb((a * 255).toInt(), 255, 255, 255)
            edge.color = Color.argb(97, 255, 255, 255)
            c.drawRoundRect(rect, pw / 2, pw / 2, fill)
            c.drawRoundRect(rect, pw / 2, pw / 2, edge)
            val outer = RectF(rect.left - 1 * dp, rect.top - 1 * dp, rect.right + 1 * dp, rect.bottom + 1 * dp)
            c.drawRoundRect(outer, pw / 2 + dp, pw / 2 + dp, shade)
        }
    }

    /** The glow: four soft colour clouds rising from the bottom edge and drifting slowly. */
    class GlowView(ctx: Context) : View(ctx) {
        var quick = false
        private val colors = intArrayOf(Color.parseColor("#3E78FF"), Color.parseColor("#8A5CFF"), Color.parseColor("#FF6FA8"), Color.parseColor("#FFA85C"))
        private val xs = floatArrayOf(0.12f, 0.38f, 0.64f, 0.88f)
        private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.SCREEN) }
        private var t = 0f
        private val anim = ValueAnimator.ofFloat(0f, (2 * Math.PI).toFloat()).apply { duration = 8000; repeatCount = ValueAnimator.INFINITE
            interpolator = null; addUpdateListener { t = it.animatedValue as Float; invalidate() } }
        fun start() = anim.start()
        fun stop() = anim.cancel()
        override fun onDraw(c: Canvas) {
            val w = width.toFloat(); val h = height.toFloat(); val r = w * 0.5f
            val sp = if (quick) 3f else 1f   // whole numbers keep the loop seamless
            for (i in 0 until 4) {
                val ph = t * sp + i * 1.7f
                val cx = w * xs[i] + sin(ph) * w * 0.05f
                val cy = h + r * 0.15f + cos(ph) * h * 0.06f
                val rr = r * (1f + 0.08f * sin(ph * 2f))
                val col = colors[i]
                paint.shader = RadialGradient(cx, cy, rr, intArrayOf(col, Color.argb(210, Color.red(col), Color.green(col), Color.blue(col)), Color.TRANSPARENT),
                    floatArrayOf(0f, 0.55f, 1f), Shader.TileMode.CLAMP)
                c.drawCircle(cx, cy, rr, paint)
            }
        }
    }

    /** The dim: black at 40% (the screen at about 60%) everywhere except a soft-edged hole over the target. */
    class DimView(ctx: Context, private val dp: Float, private val target: Rect) : View(ctx) {
        private val hole = Paint(Paint.ANTI_ALIAS_FLAG).apply { xfermode = PorterDuffXfermode(PorterDuff.Mode.DST_OUT) }
        private val loc = IntArray(2)
        init { setLayerType(LAYER_TYPE_HARDWARE, null) }
        override fun onDraw(c: Canvas) {
            getLocationOnScreen(loc)   // the window may not start at the top of the screen: work in screen coordinates
            c.drawColor(Color.argb(102, 0, 0, 0))
            val cx = target.exactCenterX() - loc[0]; val cy = target.exactCenterY() - loc[1]
            val rx = target.width() * 0.72f + 18 * dp; val ry = target.height() * 0.72f + 18 * dp
            c.save(); c.translate(cx, cy); c.scale(1f, ry / rx)
            hole.shader = RadialGradient(0f, 0f, rx, intArrayOf(Color.BLACK, Color.BLACK, Color.TRANSPARENT), floatArrayOf(0f, 0.62f, 1f), Shader.TileMode.CLAMP)
            c.drawCircle(0f, 0f, rx, hole)
            c.restore()
        }
    }

    /** The halo: a bright white ring with a soft glow, hugging the target's shape, breathing slowly.
     *  Brighter than round 4's halo (Mukund: "make the halo brighter"). The inside stays clear. */
    class HaloView(ctx: Context, private val dp: Float) : View(ctx) {
        private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeWidth = 2.2f * dp; color = Color.argb(225, 255, 255, 255) }
        private val soft = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; color = Color.WHITE }
        private var phase = 0f
        private val wide = BlurMaskFilter(16 * dp, BlurMaskFilter.Blur.NORMAL)   // made once, not every frame
        private val near = BlurMaskFilter(6 * dp, BlurMaskFilter.Blur.NORMAL)
        private val anim = ValueAnimator.ofFloat(0f, 1f).apply { duration = 1600; repeatCount = ValueAnimator.INFINITE; repeatMode = ValueAnimator.REVERSE
            addUpdateListener { phase = it.animatedValue as Float; invalidate() } }
        init { setLayerType(LAYER_TYPE_SOFTWARE, null) }
        fun start() = anim.start()
        fun stop() = anim.cancel()
        override fun onDraw(c: Canvas) {
            val pad = 26 * dp   // 34 dp of room on every side for the glow; the ring sits 8 dp outside the target
            val grow = 2.5f * dp * phase
            val r = RectF(pad - grow, pad - grow, width - pad + grow, height - pad + grow)
            val rad = minOf(r.width(), r.height()) / 2
            soft.strokeWidth = 22 * dp; soft.alpha = (70 + 40 * phase).toInt(); soft.maskFilter = wide
            c.drawRoundRect(r, rad, rad, soft)
            soft.strokeWidth = 9 * dp; soft.alpha = (150 + 60 * phase).toInt(); soft.maskFilter = near
            c.drawRoundRect(r, rad, rad, soft)
            c.drawRoundRect(r, rad, rad, ring)
        }
    }

    /** The drop target for hiding the handle: dark glass with a white X. Turns red when the handle is over it. */
    class XView(ctx: Context, private val dp: Float) : View(ctx) {
        var hot = false; set(v) { if (field != v) { field = v; invalidate() } }
        private val disc = Paint(Paint.ANTI_ALIAS_FLAG)
        private val rim = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeWidth = 1.2f * dp; color = Color.argb(140, 255, 255, 255) }
        private val mark = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE; strokeWidth = 3.4f * dp; strokeCap = Paint.Cap.ROUND }
        override fun onDraw(c: Canvas) {
            val cx = width / 2f; val cy = height / 2f; val r = (if (hot) 40 else 32) * dp; val m = 9 * dp
            disc.color = if (hot) Color.argb(230, 201, 42, 42) else Color.argb(153, 16, 17, 22)
            c.drawCircle(cx, cy, r, disc); c.drawCircle(cx, cy, r, rim)
            c.drawLine(cx - m, cy - m, cx + m, cy + m, mark); c.drawLine(cx - m, cy + m, cx + m, cy - m, mark)
        }
    }
}
