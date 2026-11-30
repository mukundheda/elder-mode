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
        var nodes = JSONArray()
        var pkg = ""
        var id = 1
        // Top window first. A button hidden under a higher window (the Internet panel over the quick panel)
        // is left out: she cannot tap what she cannot see, so the Helper must never circle it.
        val covers = mutableListOf<Rect>()
        val wins = runCatching { svc.windows.sortedByDescending { it.layer } }.getOrDefault(emptyList())
        val roots = wins.filter { it.type != AccessibilityWindowInfo.TYPE_ACCESSIBILITY_OVERLAY }
            .mapNotNull { w -> w.root?.let { r -> Pair(w, r) } }
            .ifEmpty { listOfNotNull(svc.rootInActiveWindow?.let { Pair(null, it) }) }
        var keyboardTop = -1
        var truncated = false
        val visible = mutableSetOf<String>()
        for ((w, root) in roots) {
            val wpkg = root.packageName?.toString() ?: ""
            if (wpkg == svc.packageName) continue
            // Build 8: the keyboard's window is the whole screen (seen on his Pixel, Google Pay search), so treating it
            // as a cover hid every app button and the Brain thought she was "in" the keyboard. Its keys are never a
            // Step (she types herself), so they are left out; the app above them is read as usual.
            if (w?.type == AccessibilityWindowInfo.TYPE_INPUT_METHOD) {
                val kr = Rect(); root.getBoundsInScreen(kr); keyboardTop = kr.top
                continue
            }
            visible.add(wpkg)
            val before = id
            val wr = Rect(); w?.getBoundsInScreen(wr)
            // The first BIG window is the app: the thin status bar sits above every app and is not where she is.
            // Review round 5 (decision 105): a big systemui window is the open shade or the lock screen; every line
            // from it carries BIG, so seal() can tell it from the status bar.
            val big = w == null || wr.height() > svc.resources.displayMetrics.heightPixels / 5
            walk(root) { n ->
                if (!n.isVisibleToUser) return@walk
                if (id > MAX_NODES) { truncated = true; return@walk }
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
                // Decision 107: the whole line goes to seal(), which masks it and only THEN cuts it to 120 and 80.
                o.put("text", clip(label)); o.put("desc", clip(desc))
                o.put("cls", cls.substringAfterLast('.')); o.put("viewId", n.viewIdResourceName ?: "")
                o.put("click", n.isClickable || isToggle)
                if (isToggle) o.put("checked", n.isChecked)
                if (range != null) o.put("range", JSONArray(listOf(range.min.toDouble(), range.max.toDouble(), range.current.toDouble())))
                o.put("bounds", JSONArray(listOf(r.left, r.top, r.right, r.bottom)))
                o.put(WIN, wpkg)   // which window it came from; taken off in seal() before anything leaves the phone
                if (big) o.put(BIG, true)
                nodes.put(o)
            }
            if (id > before) {
                if (pkg.isEmpty() && big) pkg = root.packageName?.toString() ?: ""
                if (w != null) covers.add(wr)
            }
        }
        // Build 8: an app that hides its screen from accessibility (Google Pay's amount, bank and PIN screens) still
        // names itself, so the Brain knows WHERE she is even though it cannot see WHAT is there.
        var blind = false
        if (pkg.isEmpty()) {
            val big = wins.firstOrNull { w -> w.type == AccessibilityWindowInfo.TYPE_APPLICATION &&
                Rect().also { w.getBoundsInScreen(it) }.height() > svc.resources.displayMetrics.heightPixels / 2 }
            big?.root?.packageName?.toString()?.takeIf { it != svc.packageName }?.let { pkg = it; blind = true }
        }
        if (pkg.isNotEmpty()) visible.add(pkg)
        val out = seal(pkg, visible, nodes, truncated)
        android.util.Log.i("Helper", "dump: windows=${wins.size} nodes=${out.getJSONArray("nodes").length()} pkg=$pkg")
        val dev = device(svc).apply { if (keyboardTop >= 0) put("keyboardTop", keyboardTop) }
        return out.put("device", dev).apply { if (blind) put("blind", true) }
    }

    private const val WIN = "_win"
    private const val BIG = "_big"
    /** Decision 107: dump() keeps this much of a line; seal() masks it, then cuts it to TEXT_MAX and DESC_MAX. */
    private const val RAW_MAX = 400
    private const val TEXT_MAX = 120
    private const val DESC_MAX = 80
    private val TRAILING_RUN = Regex("[0-9०-९](?:[ \\-]?[0-9०-९])*[ \\-]?$")
    /** The first cut (in dump). A number the cut runs through loses its head too: once a long run before it is masked
     *  down to four dots, a head of 1-3 digits would be short enough for the 4+ rule to miss. */
    fun clip(t: String, n: Int = RAW_MAX): String = if (t.length <= n) t else t.take(n).replace(TRAILING_RUN, "")

    /** Everything that decides what of her screen may leave the phone, with no Android in it (unit tested on the Mac:
     *  app/src/test/.../PrivacyTest.kt). `visible`: the package of every window she can see; `nodes` carry WIN. */
    fun seal(pkg: String, visible: Set<String>, raw: JSONArray, truncated: Boolean): JSONObject {
        var nodes = raw
        // Build 8: inside a UPI app no run of 4+ digits leaves the phone (account and phone numbers). Build 9 (Codex
        // round 1): digits split by single spaces or hyphens count as one run ("98765 43210", "1234-5678"). The amount
        // she types stays readable up to 999, or written with commas (₹1,000).
        // Build 9: messages too (the scam check reads SMS and WhatsApp): an OTP or a phone number never leaves the phone.
        // Build 11 (Codex round 4, decision 101): DigiLocker masks EVERY digit, however few (an OTP or a PIN typed one
        // digit at a time), and the rule follows every window she can see, not only the app on top: DigiLocker in split
        // screen, or an OTP notification over it, is masked the same way.
        val id = visible.any { it in ID_APPS } || pkg in ID_APPS
        // Review round 5 (decision 105): a UPI app or an SMS app in any window marks the whole dump, as DigiLocker does
        // ("idApp"), so every gate that reads the dump follows split screen, not only the app on top.
        val money = visible.any { it in UPI_APPS } || pkg in UPI_APPS
        val sms = visible.any { it in SMS_APPS } || pkg in SMS_APPS
        val msg = visible.any { it in MESSAGE_APPS } || pkg in MESSAGE_APPS
        // Decision 105: a screen whose words name a secret (OTP, PIN, password, code...), read on every line of every
        // window before anything is masked or cut to 120 and 80 (dump() has already cut each line to RAW_MAX, 400
        // characters, so a word past the 400th character of one line is not read), gets the 4+ rule in any app.
        var secret = false
        var shade = false
        for (k in 0 until nodes.length()) nodes.getJSONObject(k).let { o ->
            if (Secrets.screenNamesSecret(o.optString("text")) || Secrets.screenNamesSecret(o.optString("desc"))) secret = true
            // the shade or the lock screen: a systemui window taller than a fifth of the screen (not the status bar)
            if (o.optString(WIN) in SYSTEM_UI && o.optBoolean(BIG)) shade = true
        }
        val numbers = id || money || secret || msg
        // A PIN pad is known by its digit keys and its words, so it is told BEFORE the digits are masked away: in
        // DigiLocker every digit goes, and (decision 110(a)) on a secret screen every digit in a box goes, which would
        // take "6-digit" out of a box's "Enter 6-digit PIN". Decision 111: PIN words on a line from a message app's
        // window are a message's text (a scam asking for the MPIN), not a PIN pad; there only the keys count.
        val pin = pinPad(nodes) { o -> o.optString(WIN).ifEmpty { pkg } !in MESSAGE_APPS }
        // Build 12 (decision 102): the lock screen and the notification shade (systemui) get the 4+ rule too, so an OTP
        // notification never leaves the phone. Per line, by the window it came from: the status bar is a systemui window
        // on every screen, so a rule on the windows she can see would mask every app's numbers.
        // Review round 6 (decision 110): (a) on a secret screen every digit inside a box she types in goes, however few
        // (an OTP typed one digit per box, or one digit at a time); text outside boxes keeps the 4+ rule. (b) Everywhere
        // else a run of 7+ digits goes (phone, account and Aadhaar numbers), as in her speech (Secrets.redactSpeech).
        for (k in 0 until nodes.length()) nodes.getJSONObject(k).let { o ->
            val mask: (String) -> String = when {
                id -> ::maskAllDigits
                secret && isBox(o) -> ::maskAllDigits
                numbers || o.optString(WIN) in SYSTEM_UI -> ::maskDigits
                else -> ::maskLongDigits
            }
            for (f in listOf("text", "desc")) o.put(f, mask(o.optString(f)))
            // Decision 107: cut only after the whole line was masked, so a cut never leaves the head of a number.
            o.put("text", o.optString("text").take(TEXT_MAX)); o.put("desc", o.optString("desc").take(DESC_MAX))
        }
        // Build 10 (read on his Pixel, 30 Nov): DigiLocker's open document shows her name, gender, address and a QR code,
        // with no title. None of it leaves the phone: only the tappable controls' names and what kind of document it is.
        // Build 11 (round 4's next attack): a DigiLocker screen cut off at MAX_NODES is never the document (the part left
        // out may be the box to type in, or the label that marks the document view) and sends controls only too.
        var doc: String? = null
        val docView = id && isDocView(nodes)
        if (docView && !truncated) doc = if (isAadhaarView(nodes)) "aadhaar" else "other"
        if (docView || (id && truncated)) {
            val keep = JSONArray()
            for (k in 0 until nodes.length()) nodes.getJSONObject(k).let { o ->
                if (o.optBoolean("click")) keep.put(JSONObject(o.toString()).put("text", "").put("desc", o.optString("desc").take(30)))
            }
            nodes = keep
        }
        for (k in 0 until nodes.length()) nodes.getJSONObject(k).let { it.remove(WIN); it.remove(BIG) }
        return JSONObject().put("package", pkg).put("nodes", nodes).apply {
            if (doc != null) put("doc", doc); if (pin) put("pin", true); if (truncated) put("truncated", true)
            if (id) put("idApp", true)   // DigiLocker is somewhere on her screen (split screen too): what she says is masked
            if (money) put("moneyApp", true); if (sms) put("smsApp", true); if (shade) put("shade", true); if (secret) put("secret", true)
            if (msg) put("msgApp", true) }   // decision 111: isPin on this dump reads keys only, its words were read here
    }

    /** Decision 110(a): a box she types in. dump() records no editable flag, so the class says it ("EditText", and a
     *  subclass the app reports by its own name, such as "TextInputEditText"). */
    private fun isBox(o: JSONObject) = o.optString("cls").endsWith("EditText")

    // Same words as the Brain's screen.PAYMENT_MARKS: the phone checks too, right before it draws anything.
    internal val PAYMENT_MARKS = listOf("upi pin", "enter upi", "pay ₹", "pay rs", "payment", "भुगतान", "पेमेंट", "net banking", "card number", "cvv")

    // Same rule as the Brain's screen.MENU_ENTRY: a tappable entry that only names payments (WhatsApp's attach sheet)
    // is not a payment screen. The Brain never circles it.
    internal val MENU_ENTRY = setOf("payment", "payments", "भुगतान", "पेमेंट")

    val UPI_APPS = setOf("com.google.android.apps.nbu.paisa.user", "com.phonepe.app", "net.one97.paytm", "in.org.npci.upiapp")
    // Build 10: DigiLocker's "Security PIN" too: a PIN screen sends only that it is one.
    // Decision 108(a): the union of the phone's and the Brain's PIN words. These lists (UPI_APPS, ID_APPS, MESSAGE_APPS,
    // PAYMENT_MARKS, MENU_ENTRY, PIN_MARKS) live once in brain/tests/fixtures/shared-lists.json; SharedListsTest holds
    // them equal to it.
    internal val PIN_MARKS = listOf("upi pin", "enter upi", "enter pin", "पिन डालें", "यूपीआई पिन", "4-digit", "6-digit",
        "security pin", "6 digit pin", "6-digit pin", "set pin", "create pin", "confirm pin", "सुरक्षा पिन", "mpin")

    /** Decision 105: the app on top, or (the "moneyApp" mark) a UPI app in any window she can see. */
    fun isUpiApp(scr: JSONObject) = scr.optString("package") in UPI_APPS || scr.optBoolean("moneyApp")

    /** Build 10: identity-document apps. Digits masked; never shared (screenshot to family or WhatsApp). */
    val ID_APPS = setOf("com.digilocker.android", "app.eldermode.pretendlocker")
    fun isIdApp(scr: JSONObject) = scr.optString("package") in ID_APPS || scr.optBoolean("idApp")
    /** DigiLocker's open document: a "QR Code" image and an "Address:" label (seen on his Pixel, 30 Nov). */
    private fun isDocView(nodes: JSONArray): Boolean {
        var qr = false; var addr = false
        for (k in 0 until nodes.length()) nodes.getJSONObject(k).let { o ->
            if (o.optString("desc").equals("QR Code", true)) qr = true
            if (o.optString("text").trim().lowercase() in setOf("address:", "पता:")) addr = true
        }
        return qr && addr
    }
    /** The Aadhaar shows its number as "xxxxxxxx" and four digits (already masked to "••••" by then). */
    private val AADHAAR_MASKED = Regex("^[xX]{8}(\\d{4}|••••)$")
    private fun isAadhaarView(nodes: JSONArray): Boolean {
        for (k in 0 until nodes.length()) if (AADHAAR_MASKED.matches(nodes.getJSONObject(k).optString("text").trim())) return true
        return false
    }
    /** Never leaves the phone as a picture: payment screens, PIN pads, and identity-document apps (build 10); and
     *  (decision 105) an SMS app, the open shade or lock screen, and a screen that names a secret. Every window counts.
     *  The one check of every picture path (Share, Family, the share offer); Capture runs it before and after. */
    fun isPrivate(scr: JSONObject) = isPayment(scr) || isIdApp(scr) || isSmsApp(scr) || scr.optBoolean("shade") || namesSecret(scr)

    fun isSmsApp(scr: JSONObject) = scr.optString("package") in SMS_APPS || scr.optBoolean("smsApp")
    /** The mark seal() set from the whole lines, or (a dump not from seal) the words still on it. */
    fun namesSecret(scr: JSONObject): Boolean {
        if (scr.optBoolean("secret")) return true
        val nodes = scr.optJSONArray("nodes") ?: return false
        for (i in 0 until nodes.length()) nodes.optJSONObject(i)?.let { n ->
            if (Secrets.screenNamesSecret(n.optString("text")) || Secrets.screenNamesSecret(n.optString("desc"))) return true
        }
        return false
    }

    val MESSAGE_APPS = setOf("com.google.android.apps.messaging", "com.whatsapp", "com.samsung.android.messaging", "com.android.mms",
        "com.truecaller", "com.whatsapp.w4b")   // decision 105: Truecaller (an SMS app) and WhatsApp Business
    /** Decision 114: a message app on top, or (the "msgApp" mark) in any window she can see. */
    fun isMessageApp(scr: JSONObject) = scr.optString("package") in MESSAGE_APPS || scr.optBoolean("msgApp")
    /** Decision 105: the SMS apps (no picture of them leaves the phone). WhatsApp is still shared: her son helps there. */
    val SMS_APPS = MESSAGE_APPS - setOf("com.whatsapp", "com.whatsapp.w4b")
    /** Build 12 (decision 102): the lock screen, the notification shade and the quick panel. */
    val SYSTEM_UI = setOf("com.android.systemui")
    // Build 12: Hindi digits count too (Kotlin's \d is ASCII only; the Brain's Python copy of this pattern matched both).
    private val DIGIT_RUN = Regex("[0-9०-९](?:[ \\-]?[0-9०-९]){3,}")
    /** Tested from the Brain side: brain/tests/test_build9.py PhoneMask reads this regex and runs it on cases. */
    fun maskDigits(t: String) = t.replace(DIGIT_RUN, "••••")
    /** Review round 6 (decision 110(b)): every app, every screen: 7+ digits, the same joining as DIGIT_RUN, Hindi too. */
    private val SEVEN_RUN = Regex("[0-9०-९](?:[ \\-]?[0-9०-९]){6,}")
    fun maskLongDigits(t: String) = t.replace(SEVEN_RUN, "••••")
    /** Build 11: DigiLocker: every digit, one or many, Hindi digits too. */
    private val ANY_DIGITS = Regex("[0-9०-९](?:[ \\-]?[0-9०-९])*")
    fun maskAllDigits(t: String) = t.replace(ANY_DIGITS, "••••")

    /** A PIN pad: its words (matched after norm(), decision 112(a)), or a pad of at least nine single-digit buttons.
     *  Same rule as the Brain's upi.is_pin.
     *  Decision 111: in a message app (on top, or in any window: the "msgApp" mark) the words are a message's text, so
     *  only the keys count; seal() already read the words of every other window into the "pin" mark. */
    fun isPin(scr: JSONObject): Boolean {
        if (scr.optBoolean("pin")) return true
        val words = !(scr.optString("package") in MESSAGE_APPS || scr.optBoolean("msgApp"))
        return pinPad(scr.optJSONArray("nodes") ?: return false) { words }
    }

    /** `words`: whether this line's PIN words count (the digit keys always do). */
    private fun pinPad(nodes: JSONArray, words: (JSONObject) -> Boolean): Boolean {
        val digits = HashSet<String>()
        for (i in 0 until nodes.length()) {
            val n = nodes.optJSONObject(i) ?: continue
            val t = norm(n.optString("text") + " " + n.optString("desc"))   // decision 112(a): as the Brain reads it
            if (words(n) && PIN_MARKS.any { t.contains(it) }) return true
            val l = norm(n.optString("text").ifEmpty { n.optString("desc") })
            if (n.optBoolean("click") && l.length == 1 && l[0].isDigit()) digits.add(l)
        }
        return digits.size >= 9
    }

    /** What leaves the phone from a PIN pad: that it is one, and nothing else. */
    fun pinOnly(scr: JSONObject): JSONObject =
        JSONObject().put("package", scr.optString("package")).put("pin", true).put("nodes", JSONArray()).put("device", JSONObject())
            .apply { for (m in listOf("idApp", "moneyApp")) if (scr.optBoolean(m)) put(m, true) }   // round 5: the app marks only

    // ---------------------------------------------------------------- decision 112(b): HelperService's privacy calls
    // HelperService cannot run in a JVM test, so every privacy decision it makes is one of these and it only calls them.

    /** What leaves for the Brain (/ask and /step) from a dump: from a PIN pad only that it is one (pinOnly). */
    fun forBrain(scr: JSONObject): JSONObject = if (isPin(scr)) pinOnly(scr) else scr

    /** Where her last tap landed goes with /step, never from a PIN pad: the place would give the PIN away. */
    fun tapFor(scr: JSONObject, tap: Rect?): Rect? = if (isPin(scr)) null else tap

    /** Decision 101(c): every digit of what she says goes when DigiLocker is anywhere on her screen (its package on
     *  top, or the "idApp" mark: any window) or its Task is running. The flag for Secrets.redactSpeech. */
    fun idSpeech(taskId: String?, scr: JSONObject): Boolean = taskId == "digilocker" || isIdApp(scr)

    /** The last check before a Step is drawn: nothing over a payment screen, whatever the Brain said. Not for done or
     *  stop (nothing is drawn), not for the money Task inside a UPI app, and not for the DigiLocker Task on DigiLocker's
     *  own screens with no payment words (decision 98: its Security PIN is a PIN pad, not a payment). */
    fun stopsDrawing(kind: String, taskId: String?, scr: JSONObject): Boolean {
        if (kind == "done" || kind == "stop") return false
        if (taskId == "upi" && isUpiApp(scr)) return false
        if (taskId == "digilocker" && isIdApp(scr) && !isPaymentWords(scr)) return false
        return isPayment(scr)
    }

    /** Decision 93(c): an answer with no Step (the scam check, a question) on a payment screen is never spoken or
     *  pointed; the payment line is said instead. `scr` is read only when there is no Step.
     *  Round 7 (decision 114): inside a message app (on top, or the msgApp mark) payment words are the message she asks
     *  about, so there only a UPI app (package or the moneyApp mark) or a real PIN pad (its keys, decision 111) counts. */
    fun silencesAnswer(reply: JSONObject, scr: () -> JSONObject): Boolean {
        if (reply.optJSONObject("step") != null) return false
        val s = scr()
        return if (isMessageApp(s)) isUpiApp(s) || isPin(s) else isPayment(s)
    }

    /** D3b: the share offer only on a screen that is not private. `scr` is read only when the Brain offered one. */
    fun mayOfferShare(asked: Boolean, scr: () -> JSONObject): Boolean = asked && !isPrivate(scr())

    /** Decision 112(a): words are matched as the Brain's screen.norm() reads them: lowercase, the non-breaking hyphen
     *  (U+2011) and the hyphen (U+2010) as "-", and every run of what Python's \s matches (line breaks, tabs, the
     *  no-break space U+00A0 and the other Unicode spaces; Kotlin's \s is ASCII only) as one space, trimmed. */
    private val PY_SPACE = Regex("[\\t\\n\\u000B\\f\\r\\u001C-\\u001F \\u0085\\u00A0\\u1680\\u2000-\\u200A\\u2028\\u2029\\u202F\\u205F\\u3000]+")
    fun norm(s: String): String = s.lowercase().replace('\u2011', '-').replace('\u2010', '-').replace(PY_SPACE, " ").trim(' ')

    /** Payment, for the share button and the family share: also every screen of a UPI app and any PIN pad. */
    fun isPayment(scr: JSONObject): Boolean {
        if (isUpiApp(scr) || isPin(scr)) return true
        return isPaymentWords(scr)
    }

    /** Only the payment words (no app, no PIN pad): build 10 tells DigiLocker's PIN apart from a pay screen in it. */
    fun isPaymentWords(scr: JSONObject): Boolean {
        val nodes = scr.optJSONArray("nodes") ?: return false
        for (i in 0 until nodes.length()) {
            val n = nodes.optJSONObject(i) ?: continue
            // Decision 112(a): norm() as the Brain's screen.norm() (the no-break space and line breaks are one space).
            val label = norm(n.optString("text").ifEmpty { n.optString("desc") }).trimEnd('.')
            if (n.optBoolean("click") && label in MENU_ENTRY) continue
            val text = norm(n.optString("text") + " " + n.optString("desc"))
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

/** Decision 107: where her finger landed on a PIN pad would give the PIN away. A tap is kept (and logged) only when
 *  neither the screen read before it nor the screen after it is a PIN pad: the pad may close on her last digit, and a
 *  quick PIN is typed before any Step reads the pad, so each tap's own check counts as "the screen before" the next. */
class PinTaps {
    private var before = false
    /** The Helper read the screen (a Step or an Ask). */
    fun saw(pin: Boolean) { before = pin }
    fun keep(pinNow: Boolean): Boolean { val ok = !before && !pinNow; before = pinNow; return ok }
}
