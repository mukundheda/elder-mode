package app.eldermode

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** A typed Ask, for tests and emulators without a microphone. Same path as a spoken Ask. */
class AskReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, i: Intent) {
        // Debug only: write what Helper reads on this screen to the app's own files (adb pulls it). For reading app labels.
        if (i.getBooleanExtra("dump", false)) { HelperService.instance?.let { svc ->
            svc.main.post {
                val wins = runCatching { svc.windows.joinToString("\n") { w -> "type=${w.type} layer=${w.layer} title=${w.title} root=${w.root?.let { r -> r.packageName.toString() + " kids=" + r.childCount }}" } }.getOrDefault("?")
                fun count(n: android.view.accessibility.AccessibilityNodeInfo?, d: Int, out: StringBuilder): Int {
                    if (n == null) return 0
                    val rr = android.graphics.Rect(); n.getBoundsInScreen(rr)
                    if (d < 7) out.append(" ".repeat(d) + n.className + " vis=" + n.isVisibleToUser + " click=" + n.isClickable + " t=" + (n.text ?: "") + " d=" + (n.contentDescription ?: "") + " " + rr + "\n")
                    var c = 1; for (k in 0 until n.childCount) c += count(n.getChild(k), d + 1, out); return c }
                val tree = StringBuilder()
                val act = svc.rootInActiveWindow?.let { r -> "active=" + r.packageName + " kids=" + r.childCount + " total=" + count(r, 0, tree) + "\n" + tree } ?: "active=null"
                java.io.File(ctx.getExternalFilesDir(null), "windows.txt").writeText(wins + "\n" + act)
                java.io.File(ctx.getExternalFilesDir(null), "dump.json").writeText(ScreenReader.dump(svc).toString(1)) } }; return }
        // Debug only: point this phone at another Brain (a test Brain on the Mac over adb reverse), and read it back.
        i.getStringExtra("brain")?.let { Prefs.setBrainUrl(ctx, it); android.util.Log.i("Helper", "brain url set"); return }
        if (i.getBooleanExtra("demo", false)) { HelperService.instance?.let { svc -> svc.main.post { guideDemo(svc) } }; return }
        i.getStringExtra("answer")?.let { HelperService.instance?.typedAnswer(it); return }   // D12: "काम हो गया?"
        val ask = i.getStringExtra("ask") ?: return
        HelperService.instance?.ask(ask)
    }
}

/** Debug only: the glide guide's whole range on whatever screen is open, for a recording Mukund can watch.
 *  It flies between three real buttons it reads on the screen; nothing is tapped. */
fun guideDemo(svc: HelperService) {
    val o = svc.overlay
    val scr = ScreenReader.dump(svc)
    val ns = scr.optJSONArray("nodes") ?: return
    val rects = mutableListOf<android.graphics.Rect>()
    for (k in 0 until ns.length()) {
        val n = ns.getJSONObject(k)
        if (!n.optBoolean("click")) continue
        val b = n.getJSONArray("bounds"); val r = android.graphics.Rect(b.getInt(0), b.getInt(1), b.getInt(2), b.getInt(3))
        if (r.top < 150 || r.width() > svc.resources.displayMetrics.widthPixels * 0.8) continue
        if (rects.none { kotlin.math.abs(it.centerY() - r.centerY()) < 350 }) rects.add(r)
    }
    val picks = listOf(rects.getOrNull(rects.size / 2), rects.lastOrNull(), rects.firstOrNull()).filterNotNull().ifEmpty { return }
    val h = svc.main
    var t = 0L
    fun at(ms: Long, f: () -> Unit) { t += ms; h.postDelayed(f, t) }
    o.clearAll()
    at(200) { o.guideRest(); o.guideThink(); o.showCaption("नमस्ते! मैं आपकी मदद के लिए यहाँ हूँ।") }
    at(2600) { o.showCaption("एक सेकंड, देख रही हूँ…") }
    picks.forEachIndexed { k, r ->
        at(if (k == 0) 2200 else 4200) {
            o.showCircle(r); o.guideTalking(true)
            o.showCaption(listOf("यह बटन दबाइए।", "बहुत बढ़िया! अब यह दबाइए।", "अब यहाँ दबाइए।")[k % 3], top = r.centerY() > svc.resources.displayMetrics.heightPixels * 0.7)
        }
        at(1800) { o.guideTalking(false) }
    }
    at(4200) { o.clearCircle(); o.guideShy(); o.showCaption("अब अपना UPI PIN डालिए। मैं यह स्क्रीन नहीं देखती।") }
    at(3800) { o.guideTo(picks.first()); o.guideReplay() }
    at(2200) { o.guideCelebrate(); o.showCaption("हो गया! शाबाश!") }
    at(3200) { o.clearAll() }
}
