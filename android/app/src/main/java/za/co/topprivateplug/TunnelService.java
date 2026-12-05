package za.co.topprivateplug;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Intent;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.VpnService;
import android.os.Build;
import android.os.ParcelFileDescriptor;
import android.os.Handler;
import android.os.Looper;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.JSONObject;

public final class TunnelService extends VpnService {
    public static volatile String state = "Disconnected";
    public static volatile String detail = "";
    public static volatile long uploaded, downloaded, latency = -1;
    public static volatile long connectedAt;
    private final AtomicBoolean running = new AtomicBoolean(false);
    private volatile ParcelFileDescriptor tun;
    private Thread worker, pinger;
    private volatile boolean foreground;
    private final AtomicBoolean stopping = new AtomicBoolean(false);
    private final Handler main = new Handler(Looper.getMainLooper());
    private volatile XrayEngine xray;
    private volatile Api activeApi;
    private final AtomicBoolean releasingLease=new AtomicBoolean(false);
    private final Object xrayLock = new Object();
    private volatile long leaseDeadline;
    private String xrayLease;
    private int controlPort,sharingPort;
    private volatile SharingProxy sharing;
    static volatile String sharingStatus="Sharing is off.",sharingPassword="";
    static volatile int sharingConnections;
    private static volatile TunnelService instance;
    static void sharing(boolean enable,String address,int prefix) throws Exception {
        TunnelService service=instance;if(service==null)throw new Exception("Connect the VPN first.");service.setSharing(enable,address,prefix);
    }
    private synchronized void setSharing(boolean enable,String address,int prefix) throws Exception {
        if(sharing!=null){sharing.close();sharing=null;}sharingStatus="Sharing is off.";sharingPassword="";sharingConnections=0;
        if(!enable)return;
        if(!running.get()||!"Connected".equals(state)||android.os.SystemClock.elapsedRealtime()>=leaseDeadline)throw new Exception("Connect and authorise the VPN first.");
        byte[] secret=new byte[18];new java.security.SecureRandom().nextBytes(secret);String password=UpdateController.hex(secret);
        sharing=new SharingProxy(address,prefix,sharingPort,password,()->running.get()&&"Connected".equals(state)&&android.os.SystemClock.elapsedRealtime()<leaseDeadline);
        sharingPassword=password;sharingStatus="HTTPS proxy: "+address+":"+sharing.port()+"\nUsername: salvation";
    }
    private volatile String phase = "Starting VPN service";
    private volatile boolean reconnectAllowed, retryFailure, proxyFailure, retryPending, hadLease;
    private int retryAttempt;
    private String activeProfile, accessToken, accountOrigin;
    private Runnable retryTask;
    private ConnectivityManager.NetworkCallback networkCallback;
    private volatile long connectedAtMs;

    private void requestStop() {
        reconnectAllowed = false;
        retryPending = false;
        if (retryTask != null) main.removeCallbacks(retryTask);
        releaseLeaseAsync();
        stopTunnel();
    }

    private void beginAttempt() {
        if (!reconnectAllowed || VpnService.prepare(this) != null) { requestStop(); return; }
        running.set(true);
        releasingLease.set(false);
        retryFailure = proxyFailure = hadLease = false;
        state = retryAttempt == 0 ? "Connecting" : "Reconnecting";
        detail = retryAttempt == 0 ? "Starting VPN service…" : "Reconnecting (attempt " + retryAttempt + "/5)…";
        ConnectionReport.stage(ConnectionReport.Stage.START);
        showNotification(detail);
        worker = new Thread(() -> runTunnel(activeProfile), "tpp-tunnel");
        worker.start();
    }

    private void onCleanupComplete() {
        stopping.set(false);
        ConnectionReport.stage(ConnectionReport.Stage.CLEANUP_COMPLETE);
        Vault vault = new Vault(this);
        boolean sameAccess = accessToken != null && !accessToken.isEmpty()
            && accessToken.equals(vault.token()) && accountOrigin.equals(vault.endpoint());
        if (reconnectAllowed && retryFailure && sameAccess && retryAttempt < RetryPolicy.MAX_RETRIES) {
            retryAttempt++;
            long delay = RetryPolicy.delayMillis(retryAttempt, proxyFailure, hadLease);
            state = "Reconnecting";
            detail = "Connection interrupted. Reconnecting automatically (attempt " + retryAttempt + "/5). Tap Cancel to stop.";
            retryPending = true;
            ConnectionReport.stage(ConnectionReport.Stage.RECONNECT_SCHEDULED);
            showNotification(detail);
            retryTask = () -> {
                retryPending = false;
                Vault current = new Vault(this);
                if (!reconnectAllowed || !accessToken.equals(current.token()) || !accountOrigin.equals(current.endpoint())) {
                    requestStop(); return;
                }
                beginAttempt();
            };
            main.postDelayed(retryTask, delay);
            return;
        }
        if (reconnectAllowed && retryFailure && retryAttempt >= RetryPolicy.MAX_RETRIES) {
            detail = "Could not restore the connection after five automatic retries. Tap Connect to try again or open Connection report.";
            ConnectionReport.stage(ConnectionReport.Stage.RECONNECT_EXHAUSTED);
        }
        reconnectAllowed = false;
        stopping.set(true);
        if (foreground) { if(Build.VERSION.SDK_INT>=24)stopForeground(STOP_FOREGROUND_REMOVE);else stopForeground(true); foreground = false; }
        state = "Disconnected";
        stopSelf();
    }

    private synchronized void progress(String message) throws Exception {
        if (!running.get()) throw new Exception("Connection cancelled.");
        phase = message;
        detail = "Preparing your secure connection…";
        showNotification(detail);
    }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && "STOP".equals(intent.getAction())) { requestStop(); return START_NOT_STICKY; }
        if (intent == null) { stopSelf(startId); return START_NOT_STICKY; }
        if (stopping.get() || retryPending || (worker != null && worker.isAlive()) || running.get()) return START_NOT_STICKY;
        if (VpnService.prepare(this) != null) { stopSelf(); return START_NOT_STICKY; }
        if(AccountActivation.isRunning()){stopSelf(startId);return START_NOT_STICKY;}
        Vault vault = new Vault(this);
        if(vault.needsReactivation()){detail="Saved login rejected. Open the app and tap REACTIVATE.";stopSelf(startId);return START_NOT_STICKY;}
        instance=this;
        activeProfile = intent.getStringExtra("profile_id");
        accessToken = vault.token(); accountOrigin = vault.endpoint();
        retryAttempt = 0; reconnectAllowed = true;
        watchNetwork();
        beginAttempt();
        return START_NOT_STICKY;
    }
    private void showNotification(String text) {
        NotificationManager manager = (NotificationManager)getSystemService(NOTIFICATION_SERVICE);

        PendingIntent activity = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class), AndroidCompat.pendingFlags());
        PendingIntent stop = PendingIntent.getService(this, 1, new Intent(this, TunnelService.class).setAction("STOP"), AndroidCompat.pendingFlags());
        Notification notification = AndroidCompat.notification(this,"vpn","VPN connection",2).setSmallIcon(za.co.topprivateplug.R.drawable.ic_launcher)
            .setContentTitle("Salvation Mahumane VPN").setContentText(text).setContentIntent(activity).setOngoing(true)
            .addAction(za.co.topprivateplug.R.drawable.ic_launcher, "Disconnect", stop).build();
        if (Build.VERSION.SDK_INT >= 34) startForeground(10, notification, android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_SYSTEM_EXEMPTED);
        else startForeground(10, notification);
        foreground = true;
    }
    private void runTunnel(String profileId) {
        synchronized (this) {
            if (!running.get()) return;
            state = retryAttempt == 0 ? "Connecting" : "Reconnecting"; detail = "Starting VPN service…"; uploaded = downloaded = 0; latency = -1;
        }
        phase = "Starting VPN service";
        xrayLease = null;
        leaseDeadline = android.os.SystemClock.elapsedRealtime() + 75000;
        pinger = new Thread(() -> {
            while (running.get()) {
                if (android.os.SystemClock.elapsedRealtime() >= leaseDeadline) {
                    ConnectionReport.stage(ConnectionReport.Stage.WATCHDOG_TIMEOUT);
                    detail = !"Connected".equals(state)
                        ? "The connection took too long. Please try again."
                        : "Account check timed out. Reconnect when the service is reachable.";
                    // Publish failure before cleanup, including if native startup is blocked.
                    retryFailure = true;
                    stopTunnel(); return;
                }
                try { Thread.sleep(500); } catch (InterruptedException ignored) { return; }
            }
        }, "tpp-xray-watchdog"); pinger.start();
        try {
            if (profileId == null) throw new Exception("Choose a connection profile.");
            Vault vault=new Vault(this);
            Api api = new Api(vault);
            api.tunnelOnly();
            activeApi=api;
            try(java.net.ServerSocket reservation=new java.net.ServerSocket(0,1,java.net.InetAddress.getByName("127.0.0.1"))) {
                controlPort=reservation.getLocalPort();
            }
            JSONObject saved=vault.bootstrap(profileId);
            if(saved!=null) {
                progress("Starting saved VLESS or Trojan connection before account verification");
                ConnectionReport.stage(ConnectionReport.Stage.SAVED_PROFILE_START);
                synchronized(xrayLock) {
                    if(!running.get()) return;
                    xray=new XrayEngine(getFilesDir());
                    // No TUN inbound or Android VPN interface exists at this stage.
                    // Only the loopback account proxy is exposed; all other targets are blocked.
                    xray.start(TunnelConfig.control(saved.getJSONObject("config"),vault.endpoint(),controlPort,true).toString(),0);
                    Api.throughTunnel(vault.endpoint(),controlPort,xray::clearUpstreamStatus);
                }
                ConnectionReport.stage(ConnectionReport.Stage.ACCOUNT_VIA_TUNNEL);
            } else {
                ConnectionReport.stage(ConnectionReport.Stage.NO_SAVED_PROFILE);
                throw new Exception("No saved connection profile. Activate or save connection settings once using Wi-Fi or available mobile data, then retry.");
            }
            progress("Checking connectivity through the saved tunnel");
            api.verifyTunnel();
            if(!running.get()) return;
            progress("Tunnel ready. Verifying account through the tunnel");
            JSONObject result = api.connect(profileId, this::progress);
            if (!"xray".equals(result.optString("engine"))) throw new Exception("Only imported connection profiles are supported. Ask your admin to replace this profile.");
            xrayLease=result.getString("lease"); hadLease=true;
            leaseDeadline=android.os.SystemClock.elapsedRealtime()+30000;
            synchronized(xrayLock) {
                if(!running.get()) return;
                if(xray!=null) { xray.stop(); xray=null; }
            }
            runXray(api, result);
        } catch (LinkageError error) {
            ConnectionReport.stage(ConnectionReport.Stage.ENGINE_LOAD_FAILED);
            if (running.get()) detail = "The Xray engine could not load on this phone. Install the complete current APK.";
        } catch (Exception error) {
            if(error instanceof Api.HttpError && ((Api.HttpError)error).status==401 && ((Api.HttpError)error).authenticated) {
                try{new Vault(this).requireReactivation();}catch(Exception ignored){}
            }
            if (running.get()) {
                try{JSONObject health=new JSONObject(getSharedPreferences("appearance",MODE_PRIVATE).getString("server_health","{}"));JSONObject savedProfile=new Vault(this).bootstrap(profileId);health.put(profileId,new JSONObject().put("version",savedProfile==null?-1:savedProfile.getJSONObject("profile").optInt("version")).put("ok",false).put("at",System.currentTimeMillis()));getSharedPreferences("appearance",MODE_PRIVATE).edit().putString("server_health",health.toString()).apply();}catch(Exception ignored){}
                // A 409 means the previous lease is still closing on the server.
                // That is recoverable on mobile networks, unlike an auth failure.
                boolean leaseConflict = error instanceof Api.HttpError && ((Api.HttpError)error).status == 409;
                XrayEngine engine = xray;
                int proxyStatus=engine==null?0:engine.upstreamStatus();
                if(proxyStatus!=0){error=new ProxyFailure(proxyStatus);proxyFailure=true;}
                retryFailure=RetryPolicy.transientFailure(error);
                if (leaseConflict) {
                    retryFailure = true; hadLease = true;
                    ConnectionReport.stage(ConnectionReport.Stage.LEASE_CONFLICT);
                }
                ConnectionReport.failure(null, error);
                detail = leaseConflict ? "The previous session is still closing on the server. Reconnecting automatically."
                    : error instanceof Api.HttpError && ((Api.HttpError)error).status==401 ? "Saved login rejected. Tap REACTIVATE and enter your valid code once." : error instanceof Api.HttpError ? CustomerMessage.forStatus(((Api.HttpError)error).status) : CustomerMessage.connection();
            }
        } finally {
            // Lease notification must not delay local cancellation or fall back
            // to a direct account connection after the tunnel route is removed.
            releaseLeaseAsync();
            stopTunnel();
        }
    }
    private void runXray(Api api, JSONObject result) throws Exception {
        JSONObject profile = result.getJSONObject("profile");
        String lease = result.getString("lease"); xrayLease = lease;
        if (!running.get()) return;
        leaseDeadline = android.os.SystemClock.elapsedRealtime() + 30000;
        progress("Creating the Android VPN interface");
        ConnectionReport.stage(ConnectionReport.Stage.VPN_INTERFACE);
        // Native sockets bypass the TUN; API calls explicitly use its loopback control proxy.
        // IPv6 stays routed into the tunnel so nothing leaks to the carrier, and
        // TunnelConfig fails it fast because supplier servers have no IPv6 egress.
        Builder builder = new Builder().setSession("Salvation Mahumane VPN")
            .setMtu(1400).addAddress("10.99.0.2", 30).addAddress("fd00:99::2", 126)
            .addRoute("0.0.0.0", 0).addRoute("::", 0)
            .addDnsServer("1.1.1.1").addDnsServer("8.8.8.8").setBlocking(false);
        builder.addDisallowedApplication(getPackageName());
        XrayEngine engine;
        synchronized (xrayLock) {
            if (!running.get()) return;
            tun = builder.establish();
            if (tun == null) throw new Exception("Android could not create the VPN interface.");
            engine = new XrayEngine(getFilesDir()); xray = engine;
            try(java.net.ServerSocket reservation=new java.net.ServerSocket(0,1,java.net.InetAddress.getByName("127.0.0.1"))){sharingPort=reservation.getLocalPort();}
            JSONObject config = TunnelConfig.control(result.getJSONObject("config"),new Vault(this).endpoint(),controlPort,false);
            config=TunnelConfig.sharing(config,sharingPort);
            // Android owns the TUN. Avoid desktop name discovery (net.Interfaces).
            config.getJSONArray("inbounds").getJSONObject(0).getJSONObject("settings").put("name", "tpp0");
            progress("Starting Xray with the imported VLESS or Trojan profile");
            ConnectionReport.stage(ConnectionReport.Stage.NATIVE_START);
            engine.start(config.toString(), tun.getFd());
            Api.throughTunnel(new Vault(this).endpoint(),controlPort,engine::clearUpstreamStatus);
        }
        // Start the 30-second budget once the core runs, not while Android is
        // still creating the interface on a slow mobile network.
        leaseDeadline = android.os.SystemClock.elapsedRealtime() + 30000;
        progress("Checking HTTPS traffic through the Xray tunnel");
        ConnectionReport.stage(ConnectionReport.Stage.TUNNEL_HTTPS);
        // Use the pinned core's HTTPS connectivity target. Admin-host reachability
        // is checked independently by authenticated API calls and heartbeats.
        latency = engine.probe("");
        if (latency < 0) latency = engine.probe("https://www.gstatic.com/generate_204");
        if (latency < 0) throw new RetryPolicy.TransportFailure("The tunnel HTTPS check failed.");
        synchronized (this) {
            if (!running.get()) return;
            connectedAt=android.os.SystemClock.elapsedRealtime();
            connectedAtMs=connectedAt;
            JSONObject health=new JSONObject(getSharedPreferences("appearance",MODE_PRIVATE).getString("server_health","{}"));
            health.put(activeProfile,new JSONObject().put("version",profile.optInt("version")).put("ok",true).put("latency",latency).put("at",System.currentTimeMillis()));
            getSharedPreferences("appearance",MODE_PRIVATE).edit().putString("server_health",health.toString()).apply();
            state = "Connected";
            ConnectionReport.stage(ConnectionReport.Stage.CONNECTED);
            detail = profile.optBoolean("insecure_tls") ? "Test profile: server certificate verification is disabled." : "Your connection is active.";
            showNotification(detail);
        }
        TrafficTotals totals = new TrafficTotals();
        long nextHeartbeat = 0;
        while (running.get() && engine.running()) {
            synchronized (xrayLock) {
                if (!running.get()) break;
                totals.add(engine.traffic(), "trojan");
                sharingConnections=sharing==null?0:sharing.connections();
                uploaded = totals.up; downloaded = totals.down;
            }
            if (android.os.SystemClock.elapsedRealtime() < nextHeartbeat) {
                try { Thread.sleep(1000); } catch (InterruptedException cancelled) { break; }
                continue;
            }
            try {
                JSONObject check = api.request("/v1/xray/heartbeat", new JSONObject().put("lease", lease)
                    .put("up", uploaded).put("down", downloaded), true);
                if (!check.optBoolean("ok")) throw new Exception("Account check failed.");
                // Failed heartbeats never extend the account authorization deadline.
                leaseDeadline = android.os.SystemClock.elapsedRealtime() + 30000;
                nextHeartbeat = android.os.SystemClock.elapsedRealtime() + 5000;
            } catch (Exception error) {
                if (!running.get()) break;
                if (!RetryPolicy.transientFailure(error)) { UsageAlertReporter.afterDenied(this, api, error); throw error; }
                ConnectionReport.stage(ConnectionReport.Stage.HEARTBEAT_RETRY);
                // Keep an authorized tunnel alive only within its existing lease.
                try { Thread.sleep(1500); } catch (InterruptedException cancelled) { break; }
                continue;
            }
            try { Thread.sleep(1000); } catch (InterruptedException ignored) { break; }
        }
        if (running.get()) throw new RetryPolicy.TransportFailure("The Xray engine stopped unexpectedly.");
    }
    private void releaseLeaseAsync() {
        final String lease=xrayLease;
        final Api current=activeApi;
        if(lease==null||current==null||!releasingLease.compareAndSet(false,true))return;
        final Api release=current.leaseReleaseClient();
        new Thread(()->{
            try {release.request("/v1/xray/disconnect",new JSONObject().put("lease",lease),true);}
            catch(Exception ignored){} // An unreachable backend expires the old lease.
        },"vpn-release-lease").start();
    }
    private void closeTransport() {
        Api.clearTunnel();
        try { if (tun != null) { tun.close(); tun = null; } } catch (Exception ignored) {}
        synchronized (xrayLock) {
            if (xray != null) { xray.stop(); xray = null; }
            try { if (tun != null) { tun.close(); tun = null; } } catch (Exception ignored) {}
        }
    }
    private synchronized void stopTunnel() {
        running.set(false);
        try{setSharing(false,"",24);}catch(Exception ignored){}
        if (!stopping.compareAndSet(false, true)) return;
        state = "Disconnecting";
        Api current=activeApi;if(current!=null)current.cancel();
        ConnectionReport.stage(ConnectionReport.Stage.CANCEL_OR_CLEANUP);
        if (pinger != null) pinger.interrupt();
        if (worker != null) worker.interrupt();
        // Native startup holds xrayLock and stopLoop can wait on native I/O.
        // Lifecycle callbacks must never acquire that lock or call native shutdown.
        new Thread(() -> {
            try {
                closeTransport();
                Thread previous = worker;
                if (previous != null && previous != Thread.currentThread()) {
                    try { previous.join(); } catch (InterruptedException cancelled) { Thread.currentThread().interrupt(); }
                }
            }
            finally {
                main.post(() -> {
                    onCleanupComplete();
                });
            }
        }, "tpp-tunnel-cleanup").start();
    }
    /** Reconnect when Android moves the default network, instead of waiting for the lease watchdog. */
    private void watchNetwork() {
        if (networkCallback != null) return;
        try {
            ConnectivityManager manager = (ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);
            if (manager == null) return;
            networkCallback = new ConnectivityManager.NetworkCallback() {
                @Override public void onLost(Network network) { networkChanged(); }
            };
            if(Build.VERSION.SDK_INT>=24) manager.registerDefaultNetworkCallback(networkCallback);
            else manager.registerNetworkCallback(new android.net.NetworkRequest.Builder()
                .addCapability(android.net.NetworkCapabilities.NET_CAPABILITY_INTERNET)
                .addCapability(android.net.NetworkCapabilities.NET_CAPABILITY_NOT_VPN).build(),networkCallback);
        } catch (Exception ignored) { networkCallback = null; }
    }
    private void networkChanged() {
        if (!running.get() || retryPending || !"Connected".equals(state)) return;
        // Ignore the handover Android performs while the interface is being built.
        if (android.os.SystemClock.elapsedRealtime() - connectedAtMs < 8000) return;
        ConnectionReport.stage(ConnectionReport.Stage.NETWORK_CHANGED);
        retryFailure = true; hadLease = false;
        detail = "Mobile network changed. Reconnecting…";
        stopTunnel();
    }
    private void unwatchNetwork() {
        if (networkCallback == null) return;
        try {
            ConnectivityManager manager = (ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);
            if (manager != null) manager.unregisterNetworkCallback(networkCallback);
        } catch (Exception ignored) {}
        networkCallback = null;
    }
    @Override public void onRevoke() { requestStop(); }
    @Override public void onDestroy() { unwatchNetwork(); requestStop(); if(instance==this)instance=null; super.onDestroy(); }
}




