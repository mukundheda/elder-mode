package app.eldermode

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/** Talks to the Brain. Runs on a background thread; never on the main thread. */
class BrainClient(private val base: () -> String, private val key: () -> String = { "" }) {
    /** `consent`: she agreed at setup that what the Helper could not do may be kept as text (D3b, D12). */
    fun ask(ask: String, listener: String, screen: JSONObject, session: String?, consent: Boolean = false) =
        post("/ask", JSONObject().put("ask", ask).put("listener", listener).put("screen", screen).put("consent", consent)
            .apply { session?.let { put("session", it) } })
    fun step(session: String, screen: JSONObject, tapped: android.graphics.Rect? = null) = post("/step",
        JSONObject().put("session", session).put("screen", screen).apply {
            tapped?.let { put("tapped", org.json.JSONArray(listOf(it.left, it.top, it.right, it.bottom))) } })

    /** D12: her answer to "काम हो गया?" for a Task that just ended. */
    fun feedback(session: String, answer: String, consent: Boolean) =
        post("/feedback", JSONObject().put("session", session).put("answer", answer).put("consent", consent))

    private fun post(path: String, body: JSONObject): JSONObject {
        val c = URL(base().trimEnd('/') + path).openConnection() as HttpURLConnection
        c.connectTimeout = 5000; c.readTimeout = 40000
        c.requestMethod = "POST"; c.doOutput = true
        c.setRequestProperty("content-type", "application/json; charset=utf-8")
        key().takeIf { it.isNotEmpty() && keyAllowed(base()) }?.let { c.setRequestProperty("X-Brain-Key", it) }   // BRAIN_KEY
        c.outputStream.use { it.write(body.toString().toByteArray()) }
        val text = (if (c.responseCode < 400) c.inputStream else c.errorStream).bufferedReader().readText()
        return JSONObject(text).put("_code", c.responseCode)
    }

    companion object {
        /** Codex round 1: the key goes only over https, or to this phone or computer itself (adb reverse). */
        fun keyAllowed(url: String): Boolean {
            val u = runCatching { java.net.URI(url.trim()) }.getOrNull() ?: return false
            val scheme = u.scheme?.lowercase() ?: return false
            return scheme == "https" || (scheme == "http" && u.host in setOf("127.0.0.1", "localhost"))
        }
    }
}
