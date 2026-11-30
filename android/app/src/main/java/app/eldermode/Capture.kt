package app.eldermode

import android.accessibilityservice.AccessibilityService
import android.graphics.Bitmap
import android.util.Log
import android.view.Display

/** Build 11 (Codex round 4 finding 2, decision 101): the only place a picture of her screen is taken.
 *  Checking the screen and THEN taking the picture left a gap: DigiLocker (or a pay screen) could open in between, and
 *  its picture went to WhatsApp or to her son. Now the check runs again once the picture is in hand and Android has had
 *  time to report any window change (SETTLE_MS); the picture is used only if the screen is still not private and no
 *  window changed since the first check (HelperService.screenGen). Otherwise it is thrown away, never saved or sent. */
object Capture {
    enum class Verdict { SEND, PRIVATE, MOVED, FAILED }

    /** Longer than helper_service.xml's notificationTimeout (200 ms), so a change during the picture has arrived. */
    const val SETTLE_MS = 400L

    fun verdict(genBefore: Int, genAfter: Int, privateBefore: Boolean, privateAfter: Boolean): Verdict = when {
        privateBefore || privateAfter -> Verdict.PRIVATE
        genBefore != genAfter -> Verdict.MOVED
        else -> Verdict.SEND
    }

    /** Round 5b (reviewer B F2): what take() needs from Android, so the whole decision below runs in a JVM test with a
     *  fake (CaptureTest.kt). B is the picture (a Bitmap on the phone). */
    internal interface Camera<B> {
        /** HelperService.screenGen: moves on every window added or removed and every new screen of another app. */
        val screenGen: Int
        /** Take one picture: `ok` with it (null if it could not be read), or `failed`. */
        fun shoot(ok: (B?) -> Unit, failed: () -> Unit)
        /** Run `f` on the main thread after `ms`. */
        fun later(ms: Long, f: () -> Unit)
        /** Throw the picture away (never saved or sent). */
        fun drop(b: B, v: Verdict)
    }

    /** `blocked`: may this screen NOT leave the phone (checked before and after). `got` runs on the main thread with
     *  the picture only for SEND; the caller recycles it. Android 11+ only (callers handle older phones). */
    fun take(svc: HelperService, blocked: () -> Boolean, got: (Bitmap?, Verdict) -> Unit) = take(object : Camera<Bitmap> {
        override val screenGen get() = svc.screenGen
        override fun shoot(ok: (Bitmap?) -> Unit, failed: () -> Unit) {
            svc.takeScreenshot(Display.DEFAULT_DISPLAY, svc.mainExecutor, object : AccessibilityService.TakeScreenshotCallback {
                override fun onSuccess(r: AccessibilityService.ScreenshotResult) {
                    val bmp = runCatching {
                        val hw = Bitmap.wrapHardwareBuffer(r.hardwareBuffer, r.colorSpace)
                        val soft = hw?.copy(Bitmap.Config.ARGB_8888, false); hw?.recycle(); soft
                    }.getOrNull()
                    runCatching { r.hardwareBuffer.close() }
                    ok(bmp)
                }
                override fun onFailure(code: Int) { Log.w(HelperService.TAG, "screenshot failed $code"); failed() }
            })
        }
        override fun later(ms: Long, f: () -> Unit) { svc.main.postDelayed({ f() }, ms) }
        override fun drop(b: Bitmap, v: Verdict) { b.recycle(); Log.i(HelperService.TAG, "picture dropped: $v") }
    }, blocked, got)

    /** The decision of take(), with no Android in it. */
    internal fun <B> take(svc: Camera<B>, blocked: () -> Boolean, got: (B?, Verdict) -> Unit) {
        val g0 = svc.screenGen
        if (blocked()) { got(null, verdict(g0, g0, true, true)); return }
        svc.shoot({ bmp ->
            if (bmp == null) { got(null, Verdict.FAILED); return@shoot }
            svc.later(SETTLE_MS) {
                val v = verdict(g0, svc.screenGen, false, blocked())
                if (v == Verdict.SEND) got(bmp, v) else { svc.drop(bmp, v); got(null, v) }
            }
        }, { got(null, Verdict.FAILED) })
    }
}
