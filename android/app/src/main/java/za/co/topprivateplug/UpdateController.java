package za.co.topprivateplug;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.Build;
import java.net.*;
import javax.net.ssl.HttpsURLConnection;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import org.json.JSONObject;

final class UpdateController {
    final MainActivity a;final ExecutorService worker=Executors.newSingleThreadExecutor();
    volatile String status="Check for the latest app update.",versionName="";volatile boolean checking,downloading;
    private JSONObject release;private volatile boolean closed,cancelled,installing;
    private volatile HttpsURLConnection activeConnection;
    private static final java.util.concurrent.Semaphore transfer=new java.util.concurrent.Semaphore(1);
    synchronized void cancel(){if(!downloading)return;cancelled=true;status="Cancelling update download…";disconnectActive();paint();}
    private void disconnectActive(){HttpsURLConnection c=activeConnection;if(c!=null)new Thread(c::disconnect,"vpn-update-cancel").start();}

    UpdateController(MainActivity a){this.a=a;try{release=new JSONObject(a.prefs.getString("update_release","{}"));versionName=release.optString("version_name","");}catch(Exception ignored){} }
    /** The installed package is authoritative, so a stale or shared feed cannot offer an older build. */
    int installedCode(){try{return a.getPackageManager().getPackageInfo(a.getPackageName(),0).versionCode;}catch(Exception ignored){return UpdatePolicy.VERSION_CODE;}}
    boolean available(){return release!=null&&release.optInt("version_code")>installedCode();}
    File apk(){return new File(a.getFilesDir(),"updates/pilot.apk");}
    boolean ready(){return available()&&apk().isFile()&&release.optString("sha256").equals(a.prefs.getString("downloaded_sha",""));}
    void paint(){a.handler.post(()->{if(!closed&&a.visible&&"Notifications".equals(a.tab))a.render();});}
    HttpsURLConnection open(String value)throws Exception{
        URL url=new URL(value);if(!UpdatePolicy.source(value))throw new Exception("Untrusted update source.");
        Proxy proxy="Connected".equals(TunnelService.state)?Api.updateProxy():null;
        if("Connected".equals(TunnelService.state)&&proxy==null)throw new Exception("The VPN is closing. Retry the update check.");
        HttpsURLConnection c=(HttpsURLConnection)(proxy==null?url.openConnection():url.openConnection(proxy));c.setConnectTimeout(12000);c.setReadTimeout(20000);c.setInstanceFollowRedirects(false);activeConnection=c;c.setRequestProperty("User-Agent","SalvationMahumaneVPN/"+UpdatePolicy.VERSION_NAME);c.setRequestProperty("Accept","application/json, application/vnd.android.package-archive");return c;
    }
    void check(boolean manual){if(closed||checking||downloading||installing)return;if(!"Connected".equals(TunnelService.state)&&!"Disconnected".equals(TunnelService.state))return;long now=System.currentTimeMillis();if(!manual&&now-a.prefs.getLong("update_checked",0)<6*3600000L)return;checking=true;status="Checking for updates…";paint();worker.execute(()->{HttpsURLConnection c=null;try{c=open(UpdatePolicy.manifestFor(android.os.Build.SUPPORTED_ABIS));if(c.getResponseCode()!=200)throw new IOException("Update service returned "+c.getResponseCode());ByteArrayOutputStream bytes=new ByteArrayOutputStream();try(InputStream in=c.getInputStream()){byte[] b=new byte[4096];int n;while((n=in.read(b))!=-1){bytes.write(b,0,n);if(bytes.size()>65536)throw new IOException("Update response too large.");}}
        JSONObject next=new JSONObject(bytes.toString("UTF-8"));validate(next);release=next;versionName=next.getString("version_name");a.prefs.edit().putString("update_release",next.toString()).putLong("update_checked",now).apply();status=available()?"New update available · "+versionName:"You're up to date · "+UpdatePolicy.VERSION_NAME;
        if(available()&&a.prefs.getBoolean("notify_updates",true))notifyUser("updates",41,"New update available",versionName+" · tap to download",true);
    }catch(Exception error){status="Update check unavailable. Try again when your connection is working.";}finally{if(c!=null)c.disconnect();checking=false;paint();}});}
    void validate(JSONObject r)throws Exception{if(!a.getPackageName().equals(r.optString("package_name"))||r.optInt("min_sdk",Integer.MAX_VALUE)>Build.VERSION.SDK_INT)throw new IOException("Incompatible update.");String abi=r.optString("abi");if(!"universal".equals(abi)&&!Arrays.asList(Build.SUPPORTED_ABIS).contains(abi))throw new IOException("Incompatible update architecture.");UpdatePolicy.validate(r.getInt("version_code"),r.getString("version_name"),r.getString("apk_url"),r.getString("sha256"),r.getLong("size"));}
    void download(){
        if(!available()||checking||downloading||installing||closed)return;
        if(ready()){install();return;}
        if(!transfer.tryAcquire()){status="A previous update operation is closing. Retry shortly.";paint();return;}
        final JSONObject selected=release;cancelled=false;downloading=true;status="Downloading update…";paint();
        try{worker.execute(()->{
            File partial=new File(a.getFilesDir(),"updates/download.part");HttpsURLConnection c=null;boolean complete=false;
            try{
                if(closed||cancelled)throw new InterruptedIOException();
                validate(selected);partial.getParentFile().mkdirs();c=open(selected.getString("apk_url"));
                if(c.getResponseCode()!=200)throw new IOException("Download unavailable.");
                long size=selected.getLong("size");
                try(InputStream in=c.getInputStream();OutputStream out=new FileOutputStream(partial)){
                    UpdateFile.copy(in,out,size,selected.getString("sha256"),()->closed||cancelled||Thread.currentThread().isInterrupted(),percent->{status="Downloading update… "+percent+"%";paint();});
                }
                verifyApk(partial,selected);
                synchronized(UpdateController.this){
                    if(closed||cancelled)throw new InterruptedIOException();
                    if(apk().exists()&&!apk().delete())throw new IOException("Cannot replace staged update.");
                    if(!partial.renameTo(apk()))throw new IOException("Cannot stage update.");
                    release=selected;a.prefs.edit().putString("downloaded_sha",selected.getString("sha256")).apply();
                    status="Update verified. Tap Install downloaded update.";complete=true;
                }
            }catch(Exception error){
                partial.delete();status=cancelled||closed?"Download cancelled. Tap Update to retry.":"The update could not be downloaded or verified. Please retry. Your installed app is unchanged.";
            }finally{
                if(c!=null)c.disconnect();activeConnection=null;synchronized(UpdateController.this){downloading=false;if(cancelled||closed)status="Download cancelled. Tap Update to retry.";}transfer.release();paint();
                if(complete)a.handler.post(()->{if(!closed&&!cancelled)install();});
            }
        });}catch(RejectedExecutionException error){downloading=false;transfer.release();}
    }
    void verifyApk(File file,JSONObject selected)throws Exception{
        PackageManager pm=a.getPackageManager();int flag=Build.VERSION.SDK_INT>=28?PackageManager.GET_SIGNING_CERTIFICATES:PackageManager.GET_SIGNATURES;
        PackageInfo archive=pm.getPackageArchiveInfo(file.getAbsolutePath(),flag),current=pm.getPackageInfo(a.getPackageName(),flag);
        if(archive==null||!a.getPackageName().equals(archive.packageName)||archive.versionCode!=selected.getInt("version_code")||archive.versionCode<=current.versionCode||Build.VERSION.SDK_INT>=24&&archive.applicationInfo.minSdkVersion>Build.VERSION.SDK_INT)throw new Exception("Wrong package/version.");
        boolean compatible=false;java.util.zip.ZipFile zip=new java.util.zip.ZipFile(file);
        try{for(String abi:Build.SUPPORTED_ABIS)if(zip.getEntry("lib/"+abi+"/libgojni.so")!=null||zip.getEntry("lib/"+abi+"/libv2ray.so")!=null)compatible=true;}finally{zip.close();}
        if(!compatible)throw new Exception("Update does not support this device architecture.");
        Signature[] expected=Build.VERSION.SDK_INT>=28?current.signingInfo.getApkContentsSigners():current.signatures,actual=Build.VERSION.SDK_INT>=28?archive.signingInfo.getApkContentsSigners():archive.signatures;
        if(expected==null||actual==null||expected.length!=actual.length)throw new Exception("Wrong signing identity.");for(int i=0;i<expected.length;i++)if(!Arrays.equals(expected[i].toByteArray(),actual[i].toByteArray()))throw new Exception("Wrong signing identity.");
    }
    void install(){
        if(closed||checking||downloading||installing)return;
        if(!ready()){a.message("Download and verify an available update first.");return;}
        cancelled=false;installing=true;
        try{worker.execute(()->{try{
            JSONObject selected=release;validate(selected);
            UpdateFile.verify(apk(),selected.getLong("size"),selected.getString("sha256"),()->closed||cancelled);
            verifyApk(apk(),selected);
            a.handler.post(()->{try{if(!closed&&!cancelled)handoff();}finally{installing=false;}});
        }catch(Exception error){
            a.handler.post(()->{installing=false;if(!closed&&!cancelled)a.message("The downloaded update failed verification. Download it again.");});
        }});}catch(RejectedExecutionException error){installing=false;}
    }
    private void handoff(){try{
        if(Build.VERSION.SDK_INT>=26&&!a.getPackageManager().canRequestPackageInstalls()){a.message("Android needs your permission to install this update. Enable updates from Salvation Mahumane VPN, return here, then tap Install downloaded update.");a.startActivity(new Intent(android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,Uri.parse("package:"+a.getPackageName())));return;}
        Uri uri=Uri.parse("content://"+a.getPackageName()+".updates/pilot.apk");Intent i=new Intent(Intent.ACTION_INSTALL_PACKAGE).setDataAndType(uri,"application/vnd.android.package-archive").setFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);i.setClipData(ClipData.newRawUri("Verified app update",uri));a.startActivity(i);
    }catch(Exception error){a.message("Android could not open the verified update. Contact WhatsApp support for help.");}}
    void notifyUser(String channel,int id,String title,String detail,boolean update){try{NotificationManager m=(NotificationManager)a.getSystemService(Context.NOTIFICATION_SERVICE);Intent intent=new Intent(a,MainActivity.class).putExtra("show_updates",update);PendingIntent tap=PendingIntent.getActivity(a,id,intent,AndroidCompat.pendingFlags());m.notify(id,AndroidCompat.notification(a,channel,update?"App updates":"Account alerts",3).setSmallIcon(R.drawable.ic_launcher).setContentTitle(title).setContentText(detail).setContentIntent(tap).setAutoCancel(true).build());}catch(SecurityException ignored){}}
    void accountAlerts(JSONObject account){
        if(!a.prefs.getBoolean("notify_account",true))return;
        String id=account.optString("id","");long quota=account.optLong("quota",0), remaining=account.optLong("remaining_bytes",-1), expiry=account.optLong("expires",0),now=account.optLong("server_time",System.currentTimeMillis()/1000);
        if(id.isEmpty()||quota<=0||remaining<0)return;
        String scope=id+":"+quota+":"+expiry;
        boolean sameScope=scope.equals(a.prefs.getString("usage_alert_scope",""));
        int previous=sameScope?a.prefs.getInt("usage_alert_mask",0):0;
        if(!sameScope)a.prefs.edit().putString("usage_alert_scope",scope).putInt("usage_alert_mask",0).remove("usage_alert_message").apply();
        int pending=UsageThresholds.newlyReached(quota,remaining,previous), newest=0;
        for(int i=0;i<UsageThresholds.LEVELS.length;i++)if((pending&(1<<i))!=0){
            newest=UsageThresholds.LEVELS[i];
            notifyUser("account",50+i,"Data usage: "+newest+"%",newest==100?"Your data allowance is used up.":"You have used "+newest+"% of your data allowance.",false);
        }
        if(pending!=0){
            String notice=newest==100?"You have used 100% of your data allowance.":"You have used "+newest+"% of your data allowance.";
            a.prefs.edit().putString("usage_alert_scope",scope).putInt("usage_alert_mask",previous|pending).putString("usage_alert_message",notice).apply();
            if(a.visible&&!a.isFinishing()&&!a.isDestroyed())a.message(notice);
        }
        if(expiry>now&&expiry-now<=86400){String key=id+":"+expiry;if(!a.prefs.getString("expiry_alert","").equals(key)){notifyUser("account",42,"Your access expires soon","Open your account to review the expiry.",false);a.prefs.edit().putString("expiry_alert",key).apply();}}
    }
    static String hex(byte[] bytes){StringBuilder s=new StringBuilder();for(byte b:bytes)s.append(String.format(Locale.ROOT,"%02x",b&255));return s.toString();}
    synchronized void close(){closed=true;cancelled=true;disconnectActive();worker.shutdown();}
}


