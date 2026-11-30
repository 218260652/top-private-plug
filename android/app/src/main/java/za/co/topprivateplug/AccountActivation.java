package za.co.topprivateplug;

import android.content.Context;
import org.json.JSONArray;
import org.json.JSONObject;

/** Re-registration uses only the saved backend-only tunnel when one exists. */
final class AccountActivation {
    private static final java.util.concurrent.atomic.AtomicBoolean running=new java.util.concurrent.atomic.AtomicBoolean();
    static boolean isRunning(){return running.get();}
    static JSONObject activate(Context context,Vault vault,String code,String preferred) throws Exception {
        if(!running.compareAndSet(false,true))throw new Exception("Activation is already running.");
        if(!"Disconnected".equals(TunnelService.state)){running.set(false);throw new Exception("Disconnect before activating your code.");}
        XrayEngine engine=null;boolean routed=false;String origin=vault.endpoint();
        String[] backup=vault.activationBackup();String ownedToken=vault.token();
        try {
            JSONObject saved=vault.bootstrap(preferred);JSONArray profiles=vault.catalog();
            for(int i=0;saved==null&&i<profiles.length();i++)saved=vault.bootstrap(profiles.getJSONObject(i).optString("id"));
            Api client=new Api(vault);
            if(saved!=null){
                int port;try(java.net.ServerSocket socket=new java.net.ServerSocket(0,0,java.net.InetAddress.getByName("127.0.0.1"))){port=socket.getLocalPort();}
                engine=new XrayEngine(context.getFilesDir());
                engine.start(TunnelConfig.control(saved.getJSONObject("config"),origin,port,true).toString(),0);
                Api.throughTunnel(origin,port);routed=true;client.tunnelOnly();client.verifyTunnel();
            }
            JSONObject account;
            try{account=client.activate(code);}finally{ownedToken=vault.token();}
            JSONArray available=client.request("/v1/profiles",null,true).getJSONArray("profiles");
            vault.catalog(available);client.prepareProfiles(available);
            return new JSONObject().put("account",account).put("profiles",available);
        } catch(Exception error){vault.restoreActivation(backup,ownedToken,origin);throw error;}
        finally{if(routed)Api.clearTunnel();if(engine!=null)engine.stop();running.set(false);}
    }
}
