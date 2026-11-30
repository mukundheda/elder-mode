package app.eldermode

import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.net.HttpURLConnection
import java.net.URL
import kotlin.concurrent.thread

/** One-time setup screen: microphone, then the screen-reading permission. */
class MainActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var chosen: TextView

    private fun showListener() {
        chosen.text = when (Prefs.listener(this)) { "maa" -> "चुना: माँ ✓"; "papa" -> "चुना: पापा ✓"; else -> "अभी चुना नहीं" }
    }

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        val pad = (20 * resources.displayMetrics.density).toInt()
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(pad, pad * 2, pad, pad) }
        fun text(t: String, size: Float, bold: Boolean = false) = TextView(this).apply {
            text = t; textSize = size; setTextColor(Color.parseColor("#1A1A1A")); setPadding(0, pad / 2, 0, pad / 2)
            if (bold) setTypeface(typeface, android.graphics.Typeface.BOLD)
        }
        fun button(t: String, on: () -> Unit) = Button(this).apply { text = t; textSize = 20f; isAllCaps = false; setOnClickListener { on() } }
        col.addView(text("Sahyogi", 34f, true))
        col.addView(text("फ़ोन में कुछ भी करना हो, \"मदद\" बटन दबाइए और बोलिए। Sahyogi सही बटन के चारों ओर गोला बनाएगा और आपके दबाने का इंतज़ार करेगा।", 20f))
        // Who the Helper speaks to (maa / papa): asked once in a plain native dialog (round 4), never guessed from the voice.
        chosen = text("", 18f); col.addView(chosen)
        col.addView(button("माँ या पापा बदलें") { askListener() })
        val perms = mutableListOf(android.Manifest.permission.RECORD_AUDIO)
        if (android.os.Build.VERSION.SDK_INT >= 33) perms.add(android.Manifest.permission.POST_NOTIFICATIONS)
        col.addView(button("1. माइक और सूचना की अनुमति दें") { requestPermissions(perms.toTypedArray(), 1) })
        col.addView(button("2. Sahyogi चालू करें") { startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)) })
        col.addView(text("Settings में \"Sahyogi\" चुनें और चालू करें। अगर बटन धुंधला हो: App info, ऊपर ⋮, \"Allow restricted settings\"।", 16f))
        status = text("", 18f, true); col.addView(status)
        // EM-04: the Helper's own voice, or the phone's voice. The phone's voice is always the fallback.
        val voiceBtn = Button(this).apply { textSize = 18f; isAllCaps = false }
        fun showVoice() { voiceBtn.text = if (Prefs.helperVoice(this)) "आवाज़: Sahyogi की आवाज़ ✓ (बदलें)" else "आवाज़: फ़ोन की आवाज़ ✓ (बदलें)" }
        voiceBtn.setOnClickListener { Prefs.setHelperVoice(this, !Prefs.helperVoice(this)); showVoice() }
        showVoice(); col.addView(voiceBtn)
        // D3b/D12: asked once at setup; this button changes the answer later.
        consentBtn = Button(this).apply { textSize = 18f; isAllCaps = false; setOnClickListener { askConsent(force = true) } }
        showConsent(); col.addView(consentBtn)
        // D13: the link her son opens to see her screen (she still says yes every time).
        col.addView(text("परिवार की मदद: यह लिंक बेटे या बेटी को भेजें। वे स्क्रीन देखना चाहें, तो हर बार आपसे पूछा जाएगा।", 16f))
        col.addView(button("लिंक भेजें") {
            startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain")
                .putExtra(Intent.EXTRA_TEXT, "मेरे फ़ोन की स्क्रीन पर मदद के लिए: " + Prefs.familyLink(this)), "किसे भेजें?"))
        })
        col.addView(text("Brain का पता", 16f))
        val url = EditText(this).apply { setText(Prefs.brainUrl(this@MainActivity)); textSize = 16f; isSingleLine = true }
        col.addView(url)
        col.addView(button("Brain जाँचें") {
            Prefs.setBrainUrl(this, url.text.toString())
            thread {
                val r = runCatching { (URL(Prefs.brainUrl(this).trimEnd('/') + "/health").openConnection() as HttpURLConnection).run { connectTimeout = 4000; inputStream.bufferedReader().readText() } }
                runOnUiThread { status.text = r.fold({ "Brain जुड़ा है ✓  $it" }, { "Brain नहीं मिला: ${it.message}" }) }
            }
        })
        setContentView(ScrollView(this).apply { addView(col) })
    }

    private var listenerDialog: android.app.AlertDialog? = null
    private var consentDialog: android.app.AlertDialog? = null
    private lateinit var consentBtn: Button

    private fun showConsent() {
        consentBtn.text = when (Prefs.logConsent(this)) {
            true -> "न हो पाए काम लिखना: हाँ ✓ (बदलें)"; false -> "न हो पाए काम लिखना: नहीं ✓ (बदलें)"; null -> "न हो पाए काम लिखना: अभी पूछा नहीं"
        }
    }

    /** D12 (Mukund, 28 Nov): consent once at setup, off if she says no. Text only, never a photo, a number or a name. */
    private fun askConsent(force: Boolean = false) {
        if (consentDialog?.isShowing == true || listenerDialog?.isShowing == true) return
        if (!force && Prefs.logConsent(this) != null) return
        fun pick(on: Boolean) { Prefs.setLogConsent(this, on); showConsent() }
        consentDialog = android.app.AlertDialog.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert)
            .setTitle("एक सवाल")
            .setMessage("जब कोई काम मुझसे न हो पाए, क्या मैं सिर्फ़ आपका सवाल लिख लूँ, ताकि अगली बार सिखा सकूँ? कोई फ़ोटो, नंबर या नाम नहीं रखा जाएगा।")
            .setPositiveButton("हाँ") { _, _ -> pick(true) }
            .setNegativeButton("नहीं") { _, _ -> pick(false) }
            .setCancelable(Prefs.logConsent(this) != null)
            .show().also { d ->
                for (b in listOf(android.content.DialogInterface.BUTTON_POSITIVE, android.content.DialogInterface.BUTTON_NEGATIVE))
                    d.getButton(b)?.apply { textSize = 26f; minWidth = (96 * resources.displayMetrics.density).toInt(); minHeight = (64 * resources.displayMetrics.density).toInt() }
            }
    }

    /** Round 4 "First run": a plain native dialog, two choices, nothing else. */
    private fun askListener() {
        if (listenerDialog?.isShowing == true) return
        fun pick(who: String) { Prefs.setListener(this, who); showListener(); main.post { askConsent() } }
        listenerDialog = android.app.AlertDialog.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert)
            .setTitle("माँ या पापा?")
            .setMessage("मैं आपसे कैसे बात करूँ?")
            .setPositiveButton("माँ") { _, _ -> pick("maa") }
            .setNegativeButton("पापा") { _, _ -> pick("papa") }
            .setCancelable(Prefs.listener(this) != null)   // the first time, it must be answered
            .show().also { d ->
                // Native look, but her size: the two choices are large and easy to press.
                for (b in listOf(android.content.DialogInterface.BUTTON_POSITIVE, android.content.DialogInterface.BUTTON_NEGATIVE))
                    d.getButton(b)?.apply { textSize = 26f; minWidth = (96 * resources.displayMetrics.density).toInt(); minHeight = (64 * resources.displayMetrics.density).toInt() }
            }
    }

    private val main = android.os.Handler(android.os.Looper.getMainLooper())
    override fun onDestroy() { listenerDialog?.dismiss(); listenerDialog = null; consentDialog?.dismiss(); consentDialog = null; super.onDestroy() }   // no leaked window on rotation

    override fun onResume() {
        super.onResume()
        val mic = checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
        val on = HelperService.instance != null
        showListener()
        if (Prefs.listener(this) == null) askListener() else askConsent()
        if (Prefs.buttonHidden(this)) HelperService.unhide(this)  // opening Helper also brings the Help button back
        status.text = (if (mic) "माइक: ✓" else "माइक: बाकी") + "     " + (if (on) "Sahyogi: चालू ✓" else "Sahyogi: बंद")
    }
}
