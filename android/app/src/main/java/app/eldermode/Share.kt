package app.eldermode

import android.accessibilityservice.AccessibilityService
import android.content.ContentProvider
import android.content.ContentValues
import android.content.Intent
import android.database.Cursor
import android.database.MatrixCursor
import android.graphics.Bitmap
import android.net.Uri
import android.os.Build
import android.os.ParcelFileDescriptor
import android.provider.OpenableColumns
import android.util.Log
import java.io.File

/** D3b (Mukund, 28 Nov): when the Helper cannot help, WhatsApp opens with her screenshot and "मुझे यहाँ मदद चाहिए".
 *  She picks the person and taps send herself: the Helper only opens the share, it never sends. Never on a payment
 *  screen (checked again right before the screenshot). Without WhatsApp, Android's own share sheet opens. */
object Share {
    const val TEXT = "मुझे यहाँ मदद चाहिए"
    const val OFFER = "चाहें तो नीचे का हरा button दबाइए। WhatsApp खुलेगा, इस screen की photo के साथ। भेजना आप खुद दबाइए।"
    private val APPS = listOf("com.whatsapp", "com.whatsapp.w4b")

    fun file(svc: android.content.Context) = File(svc.cacheDir, "share/screen.jpg")

    /** Takes the screenshot (Android 11+) and opens the share. `done(false)` when it was refused (a private screen).
     *  Build 11: through Capture, which checks the screen again after the picture; a screen that moved meanwhile is
     *  tried once more from the start. */
    fun open(svc: HelperService, again: Boolean = true, done: (Boolean) -> Unit) {
        if (Build.VERSION.SDK_INT < 30) {   // older phones: the words only
            if (ScreenReader.isPrivate(ScreenReader.dump(svc))) { done(false); return }
            send(svc, null); done(true); return
        }
        Capture.take(svc, { ScreenReader.isPrivate(ScreenReader.dump(svc)) }) { bmp, v ->
            when (v) {
                Capture.Verdict.PRIVATE -> done(false)
                Capture.Verdict.MOVED -> if (again) open(svc, false, done) else done(false)
                Capture.Verdict.FAILED -> { send(svc, null); done(true) }
                Capture.Verdict.SEND -> {
                    val ok = runCatching {
                        val f = file(svc); f.parentFile?.mkdirs()
                        f.outputStream().use { bmp!!.compress(Bitmap.CompressFormat.JPEG, 85, it) }
                    }.onFailure { Log.w(HelperService.TAG, "screenshot save failed", it) }.isSuccess
                    bmp?.recycle()
                    send(svc, if (ok) ShotProvider.URI else null); done(true)
                }
            }
        }
    }

    private fun send(svc: android.content.Context, shot: Uri?) {
        val base = Intent(Intent.ACTION_SEND).apply {
            putExtra(Intent.EXTRA_TEXT, TEXT)
            if (shot != null) {
                type = "image/jpeg"; putExtra(Intent.EXTRA_STREAM, shot)
                clipData = android.content.ClipData.newRawUri("", shot)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            } else type = "text/plain"
        }
        val pm = svc.packageManager
        val app = APPS.firstOrNull { p -> runCatching { pm.getPackageInfo(p, 0) }.isSuccess }
        val i = if (app != null) Intent(base).setPackage(app) else Intent.createChooser(base, "किसे भेजें?")
        Log.i(HelperService.TAG, "share: app=${app ?: "chooser"} shot=${shot != null}")
        svc.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }
}

/** Serves the one screenshot to the app she shares it with, read only, for as long as the share grant lasts. */
class ShotProvider : ContentProvider() {
    companion object { val URI: Uri = Uri.parse("content://app.eldermode.shot/screen.jpg") }
    override fun onCreate() = true
    override fun getType(uri: Uri) = "image/jpeg"
    override fun openFile(uri: Uri, mode: String): ParcelFileDescriptor {
        if (mode != "r" || uri.path != "/screen.jpg") throw SecurityException("read only")
        return ParcelFileDescriptor.open(Share.file(context!!), ParcelFileDescriptor.MODE_READ_ONLY)
    }
    override fun query(uri: Uri, p: Array<out String>?, s: String?, a: Array<out String>?, o: String?): Cursor {
        val f = Share.file(context!!)
        return MatrixCursor(arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE)).apply { addRow(arrayOf("screen.jpg", f.length())) }
    }
    override fun insert(uri: Uri, v: ContentValues?): Uri? = null
    override fun delete(uri: Uri, s: String?, a: Array<out String>?) = 0
    override fun update(uri: Uri, v: ContentValues?, s: String?, a: Array<out String>?) = 0
}
