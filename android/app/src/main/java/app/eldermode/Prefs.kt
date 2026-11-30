package app.eldermode

import android.content.Context

object Prefs {
    private fun p(c: Context) = c.getSharedPreferences("helper", Context.MODE_PRIVATE)
    fun brainUrl(c: Context): String = p(c).getString("brain", null) ?: BuildConfig.BRAIN_URL
    fun setBrainUrl(c: Context, url: String) = p(c).edit().putString("brain", url.trim()).apply()
    /** BRAIN_KEY: sent as X-Brain-Key when set. Built into the app for a family; empty for an open Brain. */
    fun brainKey(c: Context): String = p(c).getString("brainKey", null) ?: BuildConfig.BRAIN_KEY
    fun keyHeader(c: Context, conn: java.net.HttpURLConnection) { brainKey(c).takeIf { it.isNotEmpty() && BrainClient.keyAllowed(brainUrl(c)) }?.let { conn.setRequestProperty("X-Brain-Key", it) } }

    /** Who the Helper speaks to: "maa" or "papa". Asked once at setup, never guessed. Null until chosen. */
    fun listener(c: Context): String? = p(c).getString("listener", null)?.takeIf { it == "maa" || it == "papa" }
    fun setListener(c: Context, who: String) = p(c).edit().putString("listener", who).apply()

    /** She dragged the Help button to the X; the notice brings it back. */
    fun buttonHidden(c: Context) = p(c).getBoolean("hidden", false)
    fun setButtonHidden(c: Context, on: Boolean) = p(c).edit().putBoolean("hidden", on).apply()

    /** EM-04: speak with the Helper's voice from the Brain (on) or always the phone's own voice (off). */
    fun helperVoice(c: Context) = p(c).getBoolean("helperVoice", true)
    fun setHelperVoice(c: Context, on: Boolean) = p(c).edit().putBoolean("helperVoice", on).apply()

    /** Build 8: the glide guide (on) or only the ring (off, "सिर्फ़ गोला"). */
    fun guideOn(c: Context) = p(c).getBoolean("guide", true)
    fun setGuideOn(c: Context, on: Boolean) = p(c).edit().putBoolean("guide", on).apply()

    /** D3b/D12: may the Helper keep, as text, what it could not do? Asked once at setup. Null until she answers. */
    fun logConsent(c: Context): Boolean? = if (p(c).contains("logConsent")) p(c).getBoolean("logConsent", false) else null
    fun setLogConsent(c: Context, on: Boolean) = p(c).edit().putBoolean("logConsent", on).apply()

    /** D13: this phone's own id and key for the family share. Made once; the son's link carries both. */
    fun familyId(c: Context): String = p(c).getString("familyId", null) ?: java.security.SecureRandom().let { r ->
        ByteArray(8).also { r.nextBytes(it) }.joinToString("") { "%02x".format(it) }.also { p(c).edit().putString("familyId", it).apply() } }
    fun familyKey(c: Context): String = p(c).getString("familyKey", null) ?: java.security.SecureRandom().let { r ->
        android.util.Base64.encodeToString(ByteArray(24).also { r.nextBytes(it) }, android.util.Base64.URL_SAFE or android.util.Base64.NO_WRAP or android.util.Base64.NO_PADDING)
            .also { p(c).edit().putString("familyKey", it).apply() } }
    /** Build 9: the Task she paused Helper in (Google Pay blocks payments while Helper is on). Kept for 20 minutes so
     *  that switching Helper on again carries on the same Task. Read once: taking it clears it. */
    fun setPausedTask(c: Context, session: String, task: String?) =
        p(c).edit().putString("pausedSession", session).putString("pausedTask", task).putLong("pausedAt", System.currentTimeMillis()).apply()
    fun clearPausedTask(c: Context) = p(c).edit().remove("pausedSession").remove("pausedTask").remove("pausedAt").apply()
    fun takePausedTask(c: Context): Pair<String, String?>? {
        val sid = p(c).getString("pausedSession", null); val task = p(c).getString("pausedTask", null)
        val fresh = System.currentTimeMillis() - p(c).getLong("pausedAt", 0) < 20 * 60_000
        clearPausedTask(c)
        return if (sid != null && fresh) sid to task else null
    }
    fun familyLink(c: Context) = brainUrl(c).trimEnd('/') + "/family?d=" + familyId(c) + "&k=" + familyKey(c)
}
