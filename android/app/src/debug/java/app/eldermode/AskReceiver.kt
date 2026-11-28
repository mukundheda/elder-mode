package app.eldermode

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** A typed Ask, for tests and emulators without a microphone. Same path as a spoken Ask. */
class AskReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, i: Intent) {
        i.getStringExtra("answer")?.let { HelperService.instance?.typedAnswer(it); return }   // D12: "काम हो गया?"
        val ask = i.getStringExtra("ask") ?: return
        HelperService.instance?.ask(ask)
    }
}
