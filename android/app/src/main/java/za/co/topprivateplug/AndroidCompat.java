package za.co.topprivateplug;

import android.app.*;
import android.content.Context;
import android.os.Build;

/** Platform APIs introduced after Android 5 must remain behind version gates. */
final class AndroidCompat {
    static int pendingFlags() {
        return PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0);
    }
    static Notification.Builder notification(Context context, String channel, String name, int importance) {
        if(Build.VERSION.SDK_INT >= 26) {
            NotificationManager manager=(NotificationManager)context.getSystemService(Context.NOTIFICATION_SERVICE);
            manager.createNotificationChannel(new NotificationChannel(channel,name,importance));
            return new Notification.Builder(context,channel);
        }
        return new Notification.Builder(context);
    }
}
