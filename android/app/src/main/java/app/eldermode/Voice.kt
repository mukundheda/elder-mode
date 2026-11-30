package app.eldermode

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import java.util.Locale

/** Hindi in and out. Speaking: the Helper's voice from the Brain (EM-04, ElevenLabs) when the setting is on and the
 *  Brain has it; otherwise, or on any failure, the phone's own voice says the same line. Listening: the phone. */
class Voice(private val ctx: Context, private val brainUrl: () -> String = { "" }) {
    private var tts: TextToSpeech? = null
    private var ttsReady = false
    private var rec: SpeechRecognizer? = null

    init {
        tts = TextToSpeech(ctx) { status ->
            if (status == TextToSpeech.SUCCESS) {
                tts?.language = Locale("hi", "IN"); tts?.setSpeechRate(0.9f); ttsReady = true
                tts?.setOnUtteranceProgressListener(object : android.speech.tts.UtteranceProgressListener() {
                    override fun onStart(id: String?) {}
                    override fun onDone(id: String?) { id?.let { afterSay.remove(it) }?.let { main.post(it) } }
                    @Deprecated("") override fun onError(id: String?) { id?.let { afterSay.remove(it) } }
                    override fun onStop(id: String?, interrupted: Boolean) { id?.let { afterSay.remove(it) } }
                })
            }
        }
    }

    // What to do once a line has been spoken, keyed by that line's utterance id, so a cut-off earlier line
    // (the "एक सेकंड" filler) can never fire or clear the callback of a newer one.
    private val afterSay = java.util.concurrent.ConcurrentHashMap<String, () -> Unit>()
    private val main = android.os.Handler(android.os.Looper.getMainLooper())

    /** Speaks `text`; `then` runs on the main thread once it has been spoken (used to listen for her answer). */
    /** Runs on the main thread each time a line has been said to the end (the caption fades after it). */
    var onLineEnd: (() -> Unit)? = null

    fun say(text: String, after: (() -> Unit)? = null) {
        val then: () -> Unit = { onLineEnd?.invoke(); after?.invoke() }
        afterSay.clear()  // QUEUE_FLUSH drops any earlier line, and with it whatever was to follow it
        val token = ++spoken
        stopPlayer(); tts?.stop()
        if (!Prefs.helperVoice(ctx) || brainUrl().isBlank()) { phoneSay(text, then); return }
        net.execute {
            if (token != spoken) return@execute   // a newer line is waiting behind this one: never fetch (or pay for) it
            val file = runCatching { fetch(text) }.getOrNull()
            main.post {
                if (token != spoken) return@post   // a newer line came while this one was fetched: drop it
                if (file == null || !play(file, token, then)) phoneSay(text, then)
            }
        }
    }

    private fun phoneSay(text: String, then: (() -> Unit)?) {
        if (!ttsReady) { then?.let { main.post(it) }; return }
        val id = "helper-" + System.nanoTime()
        then?.let { afterSay[id] = it }
        tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, id)
    }

    // EM-04: the Helper's voice. Each line is one small mp3 from the Brain's /speak (cached there).
    @Volatile private var spoken = 0   // written on the main thread, read on the fetch thread
    private var player: android.media.MediaPlayer? = null
    private val net = java.util.concurrent.Executors.newSingleThreadExecutor()

    private fun fetch(text: String): java.io.File? {
        val c = java.net.URL(brainUrl().trimEnd('/') + "/speak").openConnection() as java.net.HttpURLConnection
        c.connectTimeout = 3000; c.readTimeout = 9000; c.requestMethod = "POST"; c.doOutput = true
        c.setRequestProperty("content-type", "application/json; charset=utf-8")
        Prefs.keyHeader(ctx, c)   // BRAIN_KEY
        c.outputStream.use { it.write(org.json.JSONObject().put("text", text).toString().toByteArray()) }
        if (c.responseCode != 200) return null   // 204: the Brain has no Helper voice for it, the phone speaks
        val f = java.io.File(ctx.cacheDir, "say-${System.nanoTime()}.mp3")
        c.inputStream.use { i -> f.outputStream().use { i.copyTo(it) } }
        return f.takeIf { it.length() > 0 }
    }

    private fun play(f: java.io.File, token: Int, then: (() -> Unit)?): Boolean = runCatching {
        val mp = android.media.MediaPlayer()
        mp.setAudioAttributes(android.media.AudioAttributes.Builder()
            .setUsage(android.media.AudioAttributes.USAGE_ASSISTANT)
            .setContentType(android.media.AudioAttributes.CONTENT_TYPE_SPEECH).build())
        mp.setDataSource(f.absolutePath); mp.prepare()
        mp.setOnCompletionListener { it.release(); f.delete(); if (player === it) player = null; if (token == spoken) then?.invoke() }
        player = mp; mp.start(); true
    }.getOrElse { f.delete(); false }

    private fun stopPlayer() { player?.let { runCatching { it.stop(); it.release() } }; player = null }

    fun stopSpeaking() { afterSay.clear(); spoken++; stopPlayer(); tts?.stop() }

    /** Listens once in Hindi (English also understood). Main thread only. */
    fun listen(onText: (String) -> Unit, onFail: (Int) -> Unit, retry: Boolean = true) {
        stopSpeaking()
        if (!SpeechRecognizer.isRecognitionAvailable(ctx)) { onFail(-1); return }
        rec?.destroy()
        val r = SpeechRecognizer.createSpeechRecognizer(ctx); rec = r
        var partial = ""   // a very short question ("यह क्या है") can end with an empty final result but a partial one
        r.setRecognitionListener(object : RecognitionListener {
            override fun onResults(b: Bundle?) {
                val t = b?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull().orEmpty().ifBlank { partial }
                if (t.isBlank()) onFail(SpeechRecognizer.ERROR_NO_MATCH) else onText(t)
            }
            override fun onError(error: Int) {
                // 11 (server disconnected) on a quick second press: the old listen was still closing. Try once more.
                if (error == 11 && retry) { main.postDelayed({ listen(onText, onFail, false) }, 450); return }
                if (partial.isNotBlank() && (error == SpeechRecognizer.ERROR_NO_MATCH || error == SpeechRecognizer.ERROR_SPEECH_TIMEOUT)) onText(partial)
                else onFail(error)
            }
            override fun onReadyForSpeech(p: Bundle?) {}
            override fun onBeginningOfSpeech() {}
            override fun onRmsChanged(v: Float) {}
            override fun onBufferReceived(b: ByteArray?) {}
            override fun onEndOfSpeech() {}
            override fun onPartialResults(b: Bundle?) {
                b?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull()?.takeIf { it.isNotBlank() }?.let { partial = it }
            }
            override fun onEvent(t: Int, b: Bundle?) {}
        })
        r.startListening(Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "hi-IN")
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
        })
    }

    fun stopListening() { rec?.destroy(); rec = null }

    fun release() { rec?.destroy(); stopPlayer(); net.shutdownNow(); tts?.shutdown() }
}
