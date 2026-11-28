package app.eldermode

import android.accessibilityservice.AccessibilityService
import android.content.Context
import android.graphics.Rect
import android.net.ConnectivityManager
import android.net.Network
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.accessibility.AccessibilityEvent
import org.json.JSONObject
import java.util.concurrent.Executors

/** The Helper. Reads her screen, asks the Brain for the next Step, draws the Circle and waits.
 *  It never performs a tap or any other action on her phone: it has no code path that does. */
class HelperService : AccessibilityService() {
    companion object {
        var instance: HelperService? = null; const val TAG = "Helper"
        const val FILLER = "एक सेकंड, देख रही हूँ…"
        const val DONE_Q = "काम हो गया? हाँ या नहीं बोलिए।"   // the Brain's lines.DONE_Q (D12)
        const val PAYMENT_LINE = "यह पैसे भरने वाली स्क्रीन है। यहाँ मैं मदद नहीं करूँगी। किसी अपने से पूछ कर ही आगे बढ़िए।"
        /** Brings the Help button back (the notice, or opening the Helper app). */
        fun unhide(ctx: Context) {
            Prefs.setButtonHidden(ctx, false); HelpNotice.cancel(ctx)
            instance?.let { s -> s.main.post { s.overlay.showHelpButton() } }
        }
    }

    internal val main = Handler(Looper.getMainLooper())
    private val io = Executors.newSingleThreadExecutor()
    internal lateinit var overlay: Overlay
    private lateinit var voice: Voice
    private var family: Family? = null
    private val brain = BrainClient { Prefs.brainUrl(this) }
    private var session: String? = null
    private var circle: Rect? = null
    private var lastTap: JSONObject? = null   // the Circle to put back after a question (D4)
    private var paused = false                // she is talking to the Helper mid-Task: no Steps meanwhile
    // Every Brain request carries the generation it was sent in. Help, a screen change, a new Ask or the end of a Task
    // moves the generation on, so a late reply about an old screen is dropped instead of drawn.
    private var gen = 0
    private var busy = false
    private var lastSay = ""
    private val restep = Runnable { step() }
    private var netCb: ConnectivityManager.NetworkCallback? = null
    private var lastTapped: Rect? = null       // where her last tap landed; the Brain tells a wrong tap from a right one
    private var settingsObs: android.database.ContentObserver? = null
    private var volRx: android.content.BroadcastReceiver? = null
    /** EM-02: a slider drag fires no tap, so a change of volume or brightness is news for the Brain. */
    private fun onLevelChanged() { main.post { if (session != null && !paused) schedule(1200) } }

    override fun onServiceConnected() {
        instance = this
        overlay = Overlay(this, { onHelp() }, { tryHide() })
        voice = Voice(this) { Prefs.brainUrl(this) }
        if (Prefs.buttonHidden(this)) HelpNotice.post(this) else overlay.showHelpButton()
        family = Family(this, overlay, voice).also { it.start() }   // D13: waits for her son's request
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        netCb = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(n: Network) { main.post { if (session != null) schedule(1500) } }
            // D5: Android finishing its internet check is news for the Brain too
            override fun onCapabilitiesChanged(n: Network, c: android.net.NetworkCapabilities) { main.post { if (session != null && !paused) schedule(1500) } }
        }.also { cm.registerDefaultNetworkCallback(it) }
        settingsObs = object : android.database.ContentObserver(main) {
            override fun onChange(selfChange: Boolean) { onLevelChanged() }
        }.also { contentResolver.registerContentObserver(android.provider.Settings.System.CONTENT_URI, true, it) }
        volRx = object : android.content.BroadcastReceiver() {
            override fun onReceive(c: Context, i: android.content.Intent) { onLevelChanged() }
        }.also {
            val f = android.content.IntentFilter("android.media.VOLUME_CHANGED_ACTION")
            if (android.os.Build.VERSION.SDK_INT >= 33) registerReceiver(it, f, Context.RECEIVER_EXPORTED) else registerReceiver(it, f)
        }
    }

    override fun onDestroy() {
        instance = null
        family?.stop()
        netCb?.let { runCatching { (getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager).unregisterNetworkCallback(it) } }
        settingsObs?.let { runCatching { contentResolver.unregisterContentObserver(it) } }
        volRx?.let { runCatching { unregisterReceiver(it) } }
        runCatching { overlay.clearAll(); voice.release() }
        super.onDestroy()
    }

    override fun onInterrupt() {}

    override fun onAccessibilityEvent(e: AccessibilityEvent) {
        // D3b: the share button never stays over a payment screen she opens after it was offered
        if (e.eventType == AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED && overlay.hasButton("share") &&
            e.packageName?.toString() != packageName && ScreenReader.isPayment(ScreenReader.dump(this))) clearShare()
        // D13: her tap, or a new screen, takes her son's Circle away (it pointed at the old screen)
        if (family?.live == true && e.packageName?.toString() != packageName &&
            (e.eventType == AccessibilityEvent.TYPE_VIEW_CLICKED || e.eventType == AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED)) family?.clearPoint()
        if (session == null || paused || e.packageName?.toString() == packageName) return
        when (e.eventType) {
            AccessibilityEvent.TYPE_VIEW_CLICKED -> {
                if (e.packageName?.toString() == keyboardPackage()) return  // typing a password is not a Step
                val r = e.source?.let { src -> Rect().also { src.getBoundsInScreen(it) } }
                Log.i(TAG, "her tap: ${e.text} ${e.className} at $r")
                if (r != null && !r.isEmpty) lastTapped = r
                gen++; overlay.clearCircle(); overlay.clearArrow(); schedule(900)
            }
            AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED -> { gen++; overlay.clearCircle(); schedule(900) }  // the screen moved: an old Circle would point at nothing
        }
    }

    /** D1: she dropped the Help button on the X. Hidden only if the notice can bring it back. */
    private fun tryHide(): Boolean {
        if (!HelpNotice.allowed(this)) {
            overlay.showCaption("बटन छुपाने के लिए पहले Helper ऐप में सूचना (notification) की अनुमति दें।")
            return false
        }
        Prefs.setButtonHidden(this, true); HelpNotice.post(this)
        if (session == null) overlay.clearCaption()   // an old line (e.g. the refusal above) must not stay on her screen
        return true
    }

    /** D2: the glow stays up and the handle breathes while the Brain thinks; past 2 s the voice says FILLER, once per Task. */
    private var fillerSaid = false
    private val filler = Runnable { if (busy && !fillerSaid) { fillerSaid = true; voice.say(FILLER) } }
    private fun thinking(on: Boolean) {
        busy = on; overlay.setThinking(on); main.removeCallbacks(filler)
        if (on) main.postDelayed(filler, 2000)
    }

    private fun keyboardPackage(): String? = runCatching {
        android.provider.Settings.Secure.getString(contentResolver, android.provider.Settings.Secure.DEFAULT_INPUT_METHOD)?.substringBefore('/')
    }.getOrNull()

    private fun schedule(ms: Long) { main.removeCallbacks(restep); main.postDelayed(restep, ms) }

    private fun onHelp() {
        if (needsListener()) return
        clearShare(); doneFor = null
        overlay.clearArrow(); gen++
        main.removeCallbacks(restep)
        // D4: mid-Task the Task is paused, not ended: the Circle comes back after her question.
        if (session != null) paused = true else { lastSay = ""; circle = null; lastTap = null; fillerSaid = false }
        overlay.clearCircle()
        listenNow(if (session != null) "बोलिए, क्या पूछना है?" else "बोलिए, क्या करना है?")
    }

    private fun listenNow(prompt: String) {
        overlay.setListening(true)
        overlay.showCaption(prompt)
        voice.listen({ text -> overlay.setListening(false); ask(text) }, { err ->
            overlay.setListening(false)
            overlay.showCaption("मैं सुन नहीं पाई। फिर से \"मदद\" दबाकर बोलिए।")
            Log.w(TAG, "listen failed $err")
            // No answer to give: look at the screen again through the Brain (which stops on a payment screen)
            // rather than putting a stored Circle back on a screen that may have changed.
            if (paused) { paused = false; schedule(300) }
        })
    }

    /** D4: after an answer, the Circle goes back where it was (or the Helper looks again). */
    private fun putCircleBack() {
        val t = lastTap
        if (t != null) showStep(t) else schedule(500)
    }

    /** Also used by AskReceiver so a typed Ask follows exactly the same path. */
    fun ask(text: String) {
        main.post {
            if (needsListener()) return@post
            clearShare(); doneFor = null
            val who = Prefs.listener(this)!!
            val g = ++gen
            lastTapped = null
            overlay.showCaption(FILLER)   // round 4: one line while thinking
            val scr = ScreenReader.dump(this)
            thinking(true)
            io.execute {
                val r = runCatching { brain.ask(text, who, scr, session, Prefs.logConsent(this) == true) }
                main.post { thinking(false); if (g == gen) r.fold({ onReply(it, true) }, { offline(it) }) }
            }
        }
    }

    private fun step() {
        val s = session ?: return
        if (paused) return
        if (busy) { schedule(700); return }
        val scr = ScreenReader.dump(this)
        thinking(true)
        val g = gen
        val tapped = lastTapped; lastTapped = null
        io.execute {
            val r = runCatching { brain.step(s, scr, tapped) }
            main.post { thinking(false); if (g == gen && !paused) r.fold({ onReply(it, false) }, { offline(it) }) }
        }
    }

    /** Who the Helper speaks to is asked once at setup and never guessed: until it is set, open setup. */
    private fun needsListener(): Boolean {
        if (Prefs.listener(this) != null) return false
        overlay.showCaption("पहले Helper ऐप में बताइए: मैं आपसे कैसे बात करूँ, माँ या पापा?")
        startActivity(android.content.Intent(this, MainActivity::class.java).addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK))
        return true
    }

    private fun onReply(r: JSONObject, first: Boolean) {
        if (r.optInt("_code") == 404) { session = null; paused = false; overlay.clearAll(); return }
        if (first) session = r.optString("session").takeIf { it.isNotEmpty() && it != "null" }
        paused = false
        overlay.setActive(session != null)
        val say = r.optString("say")
        val st = r.optJSONObject("step")
        Log.i(TAG, "step ${st?.optString("kind")} node=${st?.opt("node")} src=${st?.optString("source")} b=${st?.optJSONArray("bounds")} secs=${r.optDouble("seconds")}")
        // The same line is never spoken twice in a row: she hears it once and the Helper waits quietly.
        val sb = st?.optJSONArray("bounds")
        // The caption pill sits above the gesture bar, or at the top when the target (or the home arrow) is down there.
        val targetLow = sb != null && sb.length() == 4 && sb.getInt(3) > resources.displayMetrics.heightPixels * 0.74
        val kind = st?.optString("kind")
        val fresh = say != lastSay || first
        // D5: a question the Helper asks out loud; for some she answers right away, so the mic opens after it.
        val listenAfter = kind == "question" && st.optBoolean("listen") && fresh
        // D3b: the Helper could not help. The share button is offered (never on a payment screen; the phone checks too).
        val share = r.optBoolean("share") && !ScreenReader.isPayment(ScreenReader.dump(this))
        // D12: the Task ended done; once the done line is said, the Helper asks "काम हो गया?"
        val fb = r.optJSONObject("feedback")?.optString("session")?.takeIf { it.isNotEmpty() }
        // Only when the done line is really spoken now: else nothing would ever ask, and the caption would never clear.
        if (fb != null && say.isNotEmpty() && (say != lastSay || first)) doneFor = fb
        if (say.isNotEmpty()) {
            // Only a Step that shows her where to press may be cut to its last sentence; a question never is.
            overlay.showCaption(say, targetLow || kind == "home" || share, trim = kind in setOf("tap", "swipe_down", "home", "back", "scroll"))
            val then: (() -> Unit)? = when {
                listenAfter -> ({ if (session != null) listenNow(st.optString("hint").ifEmpty { "बोलिए: हाँ या नहीं?" }) })
                share -> ({ if (overlay.hasButton("share")) voice.say(Share.OFFER) })
                fb != null -> ({ askDone(fb) })
                else -> null
            }
            if (fresh) voice.say(say, then)
            lastSay = say
        }
        if (share) offerShare()
        if (st == null) { session = null; return }
        if (kind == "resume") { main.postDelayed({ if (session != null && !paused) putCircleBack() }, 300); return }
        showStep(st)
    }

    private fun showStep(st: JSONObject) {
        val kind = st.optString("kind")
        if (kind != "done" && kind != "stop" && ScreenReader.isPayment(ScreenReader.dump(this))) {
            // The phone checks too: whatever the Brain said, nothing is drawn over a payment screen.
            gen++; session = null; circle = null; lastTap = null; overlay.clearCircle(); overlay.clearArrow()
            overlay.showCaption(PAYMENT_LINE); voice.say(PAYMENT_LINE); overlay.setActive(false)
            return
        }
        when (kind) {
            "tap" -> {
                lastTap = st
                overlay.clearArrow()
                val b = st.optJSONArray("bounds")
                if (b != null && b.length() == 4) {
                    val rect = Rect(b.getInt(0), b.getInt(1), b.getInt(2), b.getInt(3))
                    circle = rect; overlay.keepButtonClear(rect); overlay.showCircle(rect)
                }
            }
            "question" -> { overlay.clearCircle(); overlay.clearArrow() }  // she answers by voice; the phone stays still
            "wait" -> { overlay.clearCircle(); overlay.clearArrow(); schedule(3000) }  // look again quietly, no arrow
            "done", "stop" -> { gen++; session = null; circle = null; lastTap = null; overlay.clearCircle(); overlay.clearArrow(); overlay.setActive(false); main.postDelayed({ if (session == null && doneFor == null) overlay.clearCaption() }, 8000) }
            else -> { overlay.clearCircle(); overlay.showArrow(st.optString("kind")); schedule(6000) }  // look again quietly
        }
    }

    // ---------------------------------------------------------------- D12: "काम हो गया?"

    private var doneFor: String? = null   // the Task whose "काम हो गया?" is open; Help or a new Ask closes it

    private fun askDone(sid: String) {
        if (doneFor != sid || session != null) return
        overlay.showCaption(DONE_Q)
        voice.say(DONE_Q) { if (doneFor == sid) listenDone(sid) }
    }

    private fun listenDone(sid: String) {
        overlay.setListening(true)
        voice.listen({ text -> overlay.setListening(false); sendDone(sid, text) }, { err ->
            overlay.setListening(false); Log.w(TAG, "done answer not heard $err")
            // No answer: nothing is logged. The question stays open (silently) until Help or a new Ask.
            if (doneFor == sid) overlay.clearCaption()
        })
    }

    /** Debug builds (AskReceiver): a typed answer to "काम हो गया?", on emulators with no microphone. */
    fun typedAnswer(text: String) { main.post { doneFor?.let { voice.stopListening(); overlay.setListening(false); sendDone(it, text) } } }

    private fun sendDone(sid: String, text: String) {
        if (doneFor != sid) return
        io.execute {
            val r = runCatching { brain.feedback(sid, text, Prefs.logConsent(this) == true) }
            main.post {
                if (doneFor != sid) return@post
                val j = r.getOrNull()
                if (j == null || j.optInt("_code") != 200) { doneFor = null; overlay.clearCaption(); return@post }
                val say = j.optString("say")
                val again = j.optBoolean("listen")
                if (!again) doneFor = null
                val share = j.optBoolean("share") && !ScreenReader.isPayment(ScreenReader.dump(this))
                overlay.showCaption(say, top = share)
                voice.say(say, when { again -> ({ if (doneFor == sid) listenDone(sid) }); share -> ({ if (overlay.hasButton("share")) voice.say(Share.OFFER) }); else -> null })
                if (share) offerShare()
                if (!again && !share) main.postDelayed({ if (session == null && doneFor == null) overlay.clearCaption() }, 6000)
            }
        }
    }

    // ---------------------------------------------------------------- D3b: WhatsApp with her screenshot

    private val clearShareLater = Runnable { overlay.clearButton("share") }
    internal fun clearShare() { main.removeCallbacks(clearShareLater); overlay.clearButton("share") }

    private fun offerShare() {
        overlay.showButton("share", "WhatsApp पर मदद माँगें", green = true, bottomDp = 40, onTap = { shareNow() })
        main.removeCallbacks(clearShareLater); main.postDelayed(clearShareLater, 60_000)
    }

    /** Her tap on the green button. The Helper's own drawings are taken off first, so the screenshot shows only her screen. */
    private fun shareNow() {
        clearShare(); voice.stopSpeaking(); gen++
        overlay.clearCircle(); overlay.clearArrow(); overlay.clearCaption()
        main.postDelayed({
            Share.open(this) { ok -> if (!ok) { overlay.showCaption(PAYMENT_LINE); voice.say(PAYMENT_LINE) } }
        }, 350)
    }

    private fun offline(t: Throwable) {
        Log.w(TAG, "brain unreachable", t)
        paused = false
        overlay.showCaption("Helper अभी जुड़ नहीं पा रहा। थोड़ी देर में फिर से \"मदद\" दबाइए।")
        if (session != null) schedule(4000)
    }
}
