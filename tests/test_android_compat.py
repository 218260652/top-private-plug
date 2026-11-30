"""Exercise version-gated notification and PendingIntent behavior on old APIs."""
from pathlib import Path
import shutil, subprocess, tempfile, unittest
ROOT=Path(__file__).resolve().parents[1]

@unittest.skipUnless(shutil.which('javac'), 'JDK required')
class AndroidCompatibilityTests(unittest.TestCase):
    def test_api21_23_and_26_notification_paths(self):
        files={
          'android/os/Build.java':'package android.os;public class Build {public static class VERSION {public static int SDK_INT;}}',
          'android/content/Context.java':'package android.content;public class Context {public static final String NOTIFICATION_SERVICE="notification";public Object getSystemService(String service){return new android.app.NotificationManager();}}',
          'android/app/PendingIntent.java':'package android.app;public class PendingIntent {public static final int FLAG_UPDATE_CURRENT=1,FLAG_IMMUTABLE=2;}',
          'android/app/NotificationChannel.java':'package android.app;public class NotificationChannel {public NotificationChannel(String a,String b,int c){if(android.os.Build.VERSION.SDK_INT<26)throw new AssertionError();}}',
          'android/app/NotificationManager.java':'package android.app;public class NotificationManager {public static int channels;public void createNotificationChannel(NotificationChannel c){channels++;}}',
          'android/app/Notification.java':'package android.app;public class Notification {public static class Builder {public boolean modern;public Builder(android.content.Context c){}public Builder(android.content.Context c,String channel){if(android.os.Build.VERSION.SDK_INT<26)throw new AssertionError();modern=true;}}}',
          'za/co/topprivateplug/CompatibilityHarness.java':'''package za.co.topprivateplug;
public class CompatibilityHarness {
 public static void main(String[] args) {
  for(int api:new int[]{21,22,23,24,25,26,28,35}) {
   android.os.Build.VERSION.SDK_INT=api;
   int flags=AndroidCompat.pendingFlags();
   if(flags!=(api<23?1:3))throw new AssertionError("flags "+api);
   android.app.Notification.Builder builder=AndroidCompat.notification(new android.content.Context(),"vpn","VPN",2);
   if(builder.modern!=(api>=26))throw new AssertionError("builder "+api);
  }
  if(android.app.NotificationManager.channels!=3)throw new AssertionError();
 }
}'''
        }
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for name,content in files.items():
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(content)
            p=root/'za/co/topprivateplug/AndroidCompat.java';shutil.copy(ROOT/'android/app/src/main/java/za/co/topprivateplug/AndroidCompat.java',p)
            subprocess.run(['javac','-d',temp]+[str(p) for p in root.rglob('*.java')],check=True,capture_output=True,text=True,timeout=30)
            subprocess.run(['java','-cp',temp,'za.co.topprivateplug.CompatibilityHarness'],check=True,capture_output=True,text=True,timeout=10)
