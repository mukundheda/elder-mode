package app.eldermode

import android.accessibilityservice.AccessibilityService
import android.graphics.Bitmap
import android.graphics.Rect
import android.os.Build
import android.os.PowerManager
import android.util.Base64
import android.util.Log
import android.view.Display
import android.view.accessibility.AccessibilityNodeInfo
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

/** D13 level 1 (Mukund, 28 Nov): her son sees her screen and points; she taps.
 *  - Nothing is sent until she says "हाँ, मदद करो" on her own phone, every time he asks.
 *  - While it is on, a banner at the top says who is watching; one tap on it ends the share.
 *  - No picture of a payment screen or a password box is ever sent: the son sees "paused" instead.
 *  - The Helper never taps: his click becomes a Circle (the same spotlight) and she presses it herself. */
class Family(private val svc: HelperService, private val overlay: Overlay, private val voice: Voice) {
    private val io = Executors.newSingleThreadExecutor()
    private val main get() = svc.main
    private var state = "idle"
    private var name = ""
    private var stopped = false
    private var asks = 0
    private val tick = Runnable { loop() }

    fun start() { stopped = false; main.post(tick) }
    fun stop() { stopped = true; main.removeCallbacks(tick); if (state == "live") end(sayIt = false); io.shutdown() }   // the end post still goes
    private fun run(r: () -> Unit) { runCatching { io.execute(r) } }   // after stop() nothing new is queued, and nothing throws

    private fun loop() {
        if (stopped) return
        when (state) {
            "live" -> sendFrame()
            "asking" -> main.postDelayed(tick, 4000)   // she is answering; the request waits
            else -> {
                val on = (svc.getSystemService(PowerManager::class.java)).isInteractive
                if (on) poll() else main.postDelayed(tick, 10_000)
            }
        }
    }

    private fun post(path: String, body: JSONObject): JSONObject? = runCatching {
        body.put("d", Prefs.familyId(svc)).put("k", Prefs.familyKey(svc))
        val c = URL(Prefs.brainUrl(svc).trimEnd('/') + path).openConnection() as HttpURLConnection
        c.connectTimeout = 4000; c.readTimeout = 8000; c.requestMethod = "POST"; c.doOutput = true
        c.setRequestProperty("content-type", "application/json; charset=utf-8")
        c.outputStream.use { it.write(body.toString().toByteArray()) }
        val text = (if (c.responseCode < 400) c.inputStream else c.errorStream).bufferedReader().readText()
        JSONObject(text).put("_code", c.responseCode)
    }.getOrNull()

    private fun poll() {
        run {
            val r = post("/family/poll", JSONObject())
            main.post {
                if (stopped) return@post
                if (r?.optString("state") == "asking" && state == "idle") ask(r.optString("name")) else main.postDelayed(tick, 4000)
            }
        }
    }

    /** Her yes, every time: a plain question and two big buttons. Never on a payment screen. */
    private fun ask(who: String) {
        if (ScreenReader.isPayment(ScreenReader.dump(svc))) { answer(false); return }
        state = "asking"; name = who; val asking = ++asks
        svc.clearShare()   // one set of big buttons at a time
        val q = "$who आपकी स्क्रीन देखकर मदद करना चाहते हैं। देखने दें?"
        overlay.showCaption(q, top = true)
        overlay.showButton("family_no", "नहीं", green = false, bottomDp = 40, onTap = { answer(false) })
        overlay.showButton("family_yes", "हाँ, मदद करो", green = true, bottomDp = 124, onTap = { answer(true) })
        voice.say(q)
        main.postDelayed(tick, 4000)
        main.postDelayed({ if (state == "asking" && asks == asking) answer(false) }, 55_000)   // no answer is a no
    }

    private fun answer(yes: Boolean) {
        overlay.clearButton("family_yes"); overlay.clearButton("family_no"); overlay.clearCaption()
        run {
            val r = post("/family/answer", JSONObject().put("yes", yes).put("by", "phone"))
            main.post {
                if (yes && r?.optString("state") == "live") goLive() else { state = "idle"; main.removeCallbacks(tick); main.postDelayed(tick, 4000) }
            }
        }
    }

    private fun goLive() {
        state = "live"
        overlay.showButton("family_banner", "$name आपकी स्क्रीन देख रहे हैं · बंद करें", green = false, bottomDp = 36,
            onTap = { end(sayIt = true) }, top = true, widthFrac = 0.94f)
        voice.say("ठीक है। $name अब आपकी स्क्रीन देख रहे हैं। बंद करना हो तो ऊपर की पट्टी दबाइए।")
        main.removeCallbacks(tick); main.postDelayed(tick, 600)
    }

    /** One tap on the banner (or the son, or the Brain) ends it. */
    fun end(sayIt: Boolean) {
        val was = state
        state = "idle"; overlay.clearButton("family_banner"); clearPoint()
        if (was == "live") run { post("/family/end", JSONObject().put("by", "phone")) }
        if (sayIt && was == "live") voice.say("स्क्रीन दिखाना बंद हो गया।")
        main.removeCallbacks(tick); if (!stopped) main.postDelayed(tick, 4000)
    }

    val live get() = state == "live"

    private fun paused(): String? {
        // Screen off or locked: the lock screen can show message text (an OTP), so no picture of it.
        if (!svc.getSystemService(PowerManager::class.java).isInteractive ||
            svc.getSystemService(android.app.KeyguardManager::class.java).isKeyguardLocked) return "locked"
        val dump = ScreenReader.dump(svc)
        if (ScreenReader.isPayment(dump)) return "payment"
        val focus = runCatching { svc.rootInActiveWindow?.findFocus(AccessibilityNodeInfo.FOCUS_INPUT) }.getOrNull()
        if (focus?.isPassword == true) return "password"
        return null
    }

    private fun sendFrame() {
        val p = paused()
        if (p != null || Build.VERSION.SDK_INT < 30) {
            clearPoint()
            run { val r = post("/family/frame", JSONObject().put("paused", p ?: "payment")); main.post { after(r) } }
            return
        }
        svc.takeScreenshot(Display.DEFAULT_DISPLAY, svc.mainExecutor, object : AccessibilityService.TakeScreenshotCallback {
            override fun onSuccess(s: AccessibilityService.ScreenshotResult) {
                val hw = Bitmap.wrapHardwareBuffer(s.hardwareBuffer, s.colorSpace)
                val full = hw?.copy(Bitmap.Config.ARGB_8888, false); hw?.recycle(); s.hardwareBuffer.close()
                if (full == null) { main.postDelayed(tick, 1000); return }
                val w = full.width; val h = full.height
                run {
                    val small = Bitmap.createScaledBitmap(full, 540, (540f * h / w).toInt(), true); full.recycle()
                    val out = ByteArrayOutputStream(); small.compress(Bitmap.CompressFormat.JPEG, 60, out); small.recycle()
                    val r = post("/family/frame", JSONObject().put("jpg", Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP)).put("w", w).put("h", h))
                    main.post { after(r) }
                }
            }
            override fun onFailure(code: Int) { Log.w(HelperService.TAG, "family screenshot failed $code"); main.postDelayed(tick, 1000) }
        })
    }

    private fun after(r: JSONObject?) {
        if (stopped || state != "live") return
        if (r != null && r.optInt("_code") == 409) { end(sayIt = true); return }   // he stopped it, or it timed out
        r?.optJSONArray("point")?.let { pt -> if (paused() == null) showPoint(pt.getInt(0), pt.getInt(1)) }
        main.postDelayed(tick, 1000)
    }

    // ---------------------------------------------------------------- his click becomes the Circle

    private var pointShown = false
    private val clearLater = Runnable { clearPoint() }

    private fun showPoint(x: Int, y: Int) {
        // The smallest tappable thing under his click; if none, a finger-sized area around it.
        var best: Rect? = null
        val nodes = ScreenReader.dump(svc).optJSONArray("nodes")
        for (i in 0 until (nodes?.length() ?: 0)) {
            val n = nodes!!.getJSONObject(i); if (!n.optBoolean("click")) continue
            val b = n.getJSONArray("bounds"); val r = Rect(b.getInt(0), b.getInt(1), b.getInt(2), b.getInt(3))
            if (r.contains(x, y) && (best == null || r.width() * r.height() < best.width() * best.height())) best = r
        }
        val d = (36 * svc.resources.displayMetrics.density).toInt()
        val rect = best ?: Rect(x - d, y - d, x + d, y + d)
        Log.i(HelperService.TAG, "family point ($x,$y) -> $rect")
        overlay.showCircle(rect); pointShown = true
        main.removeCallbacks(clearLater); main.postDelayed(clearLater, 15_000)
    }

    /** Her tap, a new screen, or 15 seconds take the Circle away. */
    fun clearPoint() { if (pointShown) { overlay.clearCircle(); pointShown = false } }
}
