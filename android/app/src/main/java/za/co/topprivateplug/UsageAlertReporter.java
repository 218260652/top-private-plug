package za.co.topprivateplug;

import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import org.json.JSONObject;

/** Final balance check while the control route is still open after a denied heartbeat. */
final class UsageAlertReporter {
    static void afterDenied(TunnelService service, Api api, Exception error) {
        if (!(error instanceof Api.HttpError) || ((Api.HttpError)error).status != 403) return;
        try {
            SharedPreferences prefs=service.getSharedPreferences("appearance",Context.MODE_PRIVATE);
            if(!prefs.getBoolean("notify_account",true)) return;
            JSONObject account=api.request("/v1/status",null,true);
            String id=account.optString("id",""); long quota=account.optLong("quota",0),remaining=account.optLong("remaining_bytes",-1),expiry=account.optLong("expires",0);
            if(id.isEmpty()||quota<=0||remaining<0)return;
            String scope=id+":"+quota+":"+expiry;
            int prior=scope.equals(prefs.getString("usage_alert_scope",""))?prefs.getInt("usage_alert_mask",0):0;
            int pending=UsageThresholds.newlyReached(quota,remaining,prior),latest=0;
            for(int i=0;i<UsageThresholds.LEVELS.length;i++)if((pending&(1<<i))!=0){
                latest=UsageThresholds.LEVELS[i];
                try{
                    Intent intent=new Intent(service,MainActivity.class);
                    PendingIntent tap=PendingIntent.getActivity(service,50+i,intent,AndroidCompat.pendingFlags());
                    NotificationManager nm=(NotificationManager)service.getSystemService(Context.NOTIFICATION_SERVICE);
                    nm.notify(50+i,AndroidCompat.notification(service,"account","Account alerts",3).setSmallIcon(R.drawable.ic_launcher).setContentTitle("Data usage: "+latest+"%").setContentText(latest==100?"Your data allowance is used up.":"You have used "+latest+"% of your data allowance.").setContentIntent(tap).setAutoCancel(true).build());
                }catch(SecurityException ignored){}
            }
            if(pending!=0){String text="You have used "+latest+"% of your data allowance.";prefs.edit().putString("usage_alert_scope",scope).putInt("usage_alert_mask",prior|pending).putString("usage_alert_message",text).apply();}
        }catch(Exception ignored){} // An inaccessible backend must not change the denial decision.
    }
    static void showBanner(MainActivity a){
        String text=a.prefs.getString("usage_alert_message","");
        if(!text.isEmpty())a.add(a.content,a.text(text,13,a.CYAN,true),10);
    }
}
