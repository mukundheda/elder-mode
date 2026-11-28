package app.eldermode

import android.accessibilityservice.AccessibilityService
import android.content.Context
import android.graphics.Rect
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.wifi.WifiManager
import android.os.Build
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityWindowInfo
import org.json.JSONArray
import org.json.JSONObject

/** Live reading, phone side: turns whatever is on her screen into the dump the Brain reads.
 *  A tappable element carries the words of everything inside it, so a Wi-Fi row reads "Sharma Home Saved". */
object ScreenReader {
    private const val MAX_NODES = 180

    fun dump(svc: AccessibilityService): JSONObject {
        val nodes = JSONArray()
        var pkg = ""
        var id = 1
        // Top window first. A button hidden under a higher window (the Internet panel over the quick panel)
        // is left out: she cannot tap what she cannot see, so the Helper must never circle it.
        val covers = mutableListOf<Rect>()
        val wins = runCatching { svc.windows.sortedByDescending { it.layer } }.getOrDefault(emptyList())
        val roots = wins.filter { it.type != AccessibilityWindowInfo.TYPE_ACCESSIBILITY_OVERLAY }
            .mapNotNull { w -> w.root?.let { r -> Pair(w, r) } }
            .ifEmpty { listOfNotNull(svc.rootInActiveWindow?.let { Pair(null, it) }) }
        for ((w, root) in roots) {
            if (root.packageName?.toString() == svc.packageName) continue
            val before = id
            walk(root) { n ->
                if (id > MAX_NODES || !n.isVisibleToUser) return@walk
                val own = (n.text ?: "").toString().trim()
                val desc = (n.contentDescription ?: "").toString().trim()
                val cls = (n.className ?: "").toString()
                val isToggle = n.isCheckable
                val range = n.rangeInfo   // a slider she drags (volume, brightness)
                val label = if (n.isClickable && own.isEmpty() && desc.isEmpty()) childText(n) else own
                if (label.isEmpty() && desc.isEmpty() && !n.isClickable && range == null) return@walk
                if (label.isEmpty() && desc.isEmpty() && !isToggle && range == null && childText(n).isEmpty()) return@walk
                val r = Rect(); n.getBoundsInScreen(r)
                if (r.width() <= 0 || r.height() <= 0) return@walk
                if (covers.any { it.contains(r.centerX(), r.centerY()) }) return@walk
                val o = JSONObject()
                o.put("id", id++)
                o.put("text", label.take(120)); o.put("desc", desc.take(80))
                o.put("cls", cls.substringAfterLast('.')); o.put("viewId", n.viewIdResourceName ?: "")
                o.put("click", n.isClickable || isToggle)
                if (isToggle) o.put("checked", n.isChecked)
                if (range != null) o.put("range", JSONArray(listOf(range.min.toDouble(), range.max.toDouble(), range.current.toDouble())))
                o.put("bounds", JSONArray(listOf(r.left, r.top, r.right, r.bottom)))
                nodes.put(o)
            }
            if (id > before) {
                val wr = Rect(); w?.getBoundsInScreen(wr)
                // The app is the first BIG window: the thin status bar sits above every app and is not where she is.
                if (pkg.isEmpty() && (w == null || wr.height() > svc.resources.displayMetrics.heightPixels / 5)) pkg = root.packageName?.toString() ?: ""
                if (w != null) covers.add(wr)
            }
        }
        android.util.Log.i("Helper", "dump: windows=${wins.size} nodes=${nodes.length()} pkg=$pkg")
        return JSONObject().put("package", pkg).put("nodes", nodes).put("device", device(svc))
    }

    // Same words as the Brain's screen.PAYMENT_MARKS: the phone checks too, right before it draws anything.
    private val PAYMENT_MARKS = listOf("upi pin", "enter upi", "pay ₹", "pay rs", "payment", "भुगतान", "पेमेंट", "net banking", "card number", "cvv")

    // Same rule as the Brain's screen.MENU_ENTRY: a tappable entry that only names payments (WhatsApp's attach sheet)
    // is not a payment screen. The Brain never circles it.
    private val MENU_ENTRY = setOf("payment", "payments", "भुगतान", "पेमेंट")

    fun isPayment(scr: JSONObject): Boolean {
        val nodes = scr.optJSONArray("nodes") ?: return false
        for (i in 0 until nodes.length()) {
            val n = nodes.optJSONObject(i) ?: continue
            val label = n.optString("text").ifEmpty { n.optString("desc") }.lowercase().replace(Regex("\\s+"), " ").trim().trimEnd('.')
            if (n.optBoolean("click") && label in MENU_ENTRY) continue
            val text = (n.optString("text") + " " + n.optString("desc")).lowercase().replace(Regex("\\s+"), " ")
            if (PAYMENT_MARKS.any { text.contains(it) }) return true
        }
        return false
    }

    fun device(ctx: Context): JSONObject {
        val wm = ctx.applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
        val cm = ctx.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val caps = cm.getNetworkCapabilities(cm.activeNetwork)
        val wifiConnected = caps?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true
        // D5: Android's own check that this network really reaches the internet
        val internet = caps?.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED) == true
        val airplane = android.provider.Settings.Global.getInt(ctx.contentResolver, android.provider.Settings.Global.AIRPLANE_MODE_ON, 0) == 1
        // EM-02: the numbers that decide done for volume, brightness and storage (read, never changed)
        val am = ctx.getSystemService(Context.AUDIO_SERVICE) as android.media.AudioManager
        fun vol(stream: Int) = JSONArray(listOf(am.getStreamVolume(stream), am.getStreamMaxVolume(stream)))
        val volume = JSONObject().put("ring", vol(android.media.AudioManager.STREAM_RING))
            .put("music", vol(android.media.AudioManager.STREAM_MUSIC)).put("call", vol(android.media.AudioManager.STREAM_VOICE_CALL))
        val bright = runCatching { android.provider.Settings.System.getInt(ctx.contentResolver, android.provider.Settings.System.SCREEN_BRIGHTNESS) }.getOrNull()
        val freeMb = runCatching { android.os.StatFs(android.os.Environment.getDataDirectory().path).availableBytes / (1024 * 1024) }.getOrNull()
        return JSONObject().put("wifiOn", wm.isWifiEnabled).put("wifiConnected", wifiConnected)
            .put("internet", internet).put("airplane", airplane).put("volume", volume)
            .apply { bright?.let { put("brightness", JSONArray(listOf(it, 255))) }; freeMb?.let { put("freeMb", it) } }
            .put("brand", Build.BRAND.lowercase()).put("sdk", Build.VERSION.SDK_INT)
    }

    private fun childText(n: AccessibilityNodeInfo): String {
        val parts = mutableListOf<String>()
        walk(n) { c -> if (c !== n) { val t = (c.text ?: c.contentDescription ?: "").toString().trim(); if (t.isNotEmpty() && parts.size < 4) parts.add(t) } }
        return parts.joinToString(" ")
    }

    private fun walk(n: AccessibilityNodeInfo, fn: (AccessibilityNodeInfo) -> Unit) {
        fn(n)
        for (i in 0 until n.childCount) n.getChild(i)?.let { walk(it, fn) }
    }
}
