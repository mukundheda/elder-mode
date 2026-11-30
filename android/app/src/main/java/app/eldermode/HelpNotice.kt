package app.eldermode

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build

/** The notice that brings the Help button back after she drags it to the X (D1). */
object HelpNotice {
    // Round 4: a native heads-up, quiet. A channel's importance cannot be raised after it exists, so this is a new
    // channel; the old LOW one ("help") is deleted.
    private const val CHANNEL = "help_headsup"
    private const val ID = 1
    const val SHOW = "app.eldermode.SHOW_HELP"

    fun allowed(ctx: Context): Boolean {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        val granted = Build.VERSION.SDK_INT < 33 ||
            ctx.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
        return granted && nm.areNotificationsEnabled()
    }

    fun post(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        if (nm.getNotificationChannel("help") != null) nm.deleteNotificationChannel("help")
        nm.createNotificationChannel(NotificationChannel(CHANNEL, "मदद button", NotificationManager.IMPORTANCE_HIGH).apply {
            setSound(null, null); enableVibration(false)
        })
        val show = Intent(ctx, ShowHelpReceiver::class.java).setAction(SHOW)
        val flags = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        val n = Notification.Builder(ctx, CHANNEL)
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentTitle("मदद चाहिए? टैप करें")
            .setContentText("यहाँ दबाइए, मदद button वापस आ जाएगा।")
            .setContentIntent(PendingIntent.getBroadcast(ctx, 0, show, flags))
            // If she swipes the notice away it comes back: otherwise the Help button would be lost.
            .setDeleteIntent(PendingIntent.getBroadcast(ctx, 1, Intent(ctx, ShowHelpReceiver::class.java).setAction(REPOST), flags))
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .build()
        nm.notify(ID, n)
    }

    const val REPOST = "app.eldermode.REPOST_HELP"

    fun cancel(ctx: Context) = ctx.getSystemService(NotificationManager::class.java).cancel(ID)
}

class ShowHelpReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, i: Intent) {
        when (i.action) {
            HelpNotice.SHOW -> HelperService.unhide(ctx)
            HelpNotice.REPOST -> if (Prefs.buttonHidden(ctx)) HelpNotice.post(ctx)
        }
    }
}
