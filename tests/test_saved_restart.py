"""Cold-reopen persistence with real AES-GCM; Android keystore access is adapted.

The fixture supplies a stable test key in place of AndroidKeyStore. The production
Vault cache, scope checks, encryption and mutation methods execute unchanged.
"""
from pathlib import Path
import re, shutil, subprocess, tempfile, unittest
ROOT=Path(__file__).resolve().parents[1]
JAVA=ROOT/'android/app/src/main/java/za/co/topprivateplug'

@unittest.skipUnless(shutil.which('javac'),'JDK required')
class SavedRestartTests(unittest.TestCase):
    def test_saved_connection_is_not_blocked_by_disconnected_refresh(self):
        source='''package za.co.topprivateplug;
public class StartupHarness {public static void main(String[] args){
 if(!StartupPolicy.canPressPower(true,"Connected")||!StartupPolicy.canPressPower(true,"Connecting")||StartupPolicy.canPressPower(true,"Disconnected")||StartupPolicy.canPressPower(false,"Disconnecting"))throw new AssertionError("power control busy-state gate");
 for(String state:new String[]{"Disconnected","Connecting","Reconnecting","Disconnecting"})
  if(StartupPolicy.autoRefresh(true,state))throw new AssertionError(state);
 if(!StartupPolicy.autoRefresh(true,"Connected")||StartupPolicy.autoRefresh(false,"Connected"))throw new AssertionError();
 if(StartupPolicy.blocksConnect(false,true,true))throw new AssertionError("saved profile blocked by stale refresh");
 if(!StartupPolicy.blocksConnect(false,true,false)||!StartupPolicy.blocksConnect(true,false,true))throw new AssertionError();
}}
'''
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'StartupHarness.java';p.write_text(source)
            subprocess.run(['javac','-d',temp,str(p),str(JAVA/'StartupPolicy.java')],check=True,capture_output=True,text=True)
            subprocess.run(['java','-cp',temp,'za.co.topprivateplug.StartupHarness'],check=True,capture_output=True,text=True)

    def test_encrypted_account_profiles_and_selection_survive_recreation(self):
        source=(JAVA/'Vault.java').read_text()
        start=source.index('    private SecretKey key() throws Exception {');brace=source.index('{',start);depth=1;end=brace+1
        while depth:
            depth+=(source[end]=='{')-(source[end]=='}');end+=1
        source=source[:start]+'''    private SecretKey key() throws Exception {
            return new javax.crypto.spec.SecretKeySpec(new byte[32],"AES");
        }'''+source[end:]
        files={
         'za/co/topprivateplug/Vault.java':source,
         'android/content/SharedPreferences.java':'''package android.content;public class SharedPreferences {
 public final java.util.Map<String,String> values=new java.util.HashMap<>();
 public String getString(String k,String d){return values.containsKey(k)?values.get(k):d;}
 public boolean contains(String k){return values.containsKey(k);}public Editor edit(){return new Editor();}
 public class Editor {java.util.Map<String,String> next=new java.util.HashMap<>(values);
 public Editor putString(String k,String v){next.put(k,v);return this;}public Editor remove(String k){next.remove(k);return this;}
 public boolean commit(){values.clear();values.putAll(next);return true;}public void apply(){commit();}}
}''',
         'android/content/Context.java':'''package android.content;public class Context {
 public static final int MODE_PRIVATE=0;public final SharedPreferences prefs=new SharedPreferences();
 public Context getApplicationContext(){return this;}public SharedPreferences getSharedPreferences(String n,int m){return prefs;}
}''',
         'android/os/Build.java':'package android.os;public class Build {public static class VERSION {public static final int SDK_INT=23;}}',
         'android/util/Base64.java':'''package android.util;public class Base64 {public static final int NO_WRAP=2;
 public static String encodeToString(byte[] b,int f){return java.util.Base64.getEncoder().encodeToString(b);}
 public static byte[] decode(String b,int f){return java.util.Base64.getDecoder().decode(b);}}''',
         'android/security/keystore/KeyProperties.java':'package android.security.keystore;public class KeyProperties {}',
         'android/security/keystore/KeyGenParameterSpec.java':'package android.security.keystore;public class KeyGenParameterSpec {}',
         'za/co/topprivateplug/DeviceKey.java':'package za.co.topprivateplug;class DeviceKey {static void initialize(android.content.Context c){}}',
         'za/co/topprivateplug/LegacyKeys.java':'package za.co.topprivateplug;class LegacyKeys {static void generate(android.content.Context c,String a,String t,int s){throw new AssertionError();}}',
         'org/json/JSONObject.java':'''package org.json;public class JSONObject implements java.io.Serializable {
 private java.util.Map<String,Object> values=new java.util.HashMap<>();public JSONObject(){}
 @SuppressWarnings("unchecked") public JSONObject(String s)throws Exception{
  java.io.ObjectInputStream in=new java.io.ObjectInputStream(new java.io.ByteArrayInputStream(java.util.Base64.getDecoder().decode(s)));values=(java.util.Map<String,Object>)in.readObject();}
 public JSONObject put(String k,Object v){values.put(k,v);return this;}
 public String optString(String k){return optString(k,"");}public String optString(String k,String d){return values.containsKey(k)?values.get(k).toString():d;}
 public JSONObject getJSONObject(String k){return (JSONObject)values.get(k);}public JSONObject optJSONObject(String k){return (JSONObject)values.get(k);}
 public JSONArray getJSONArray(String k){return (JSONArray)values.get(k);}public long getLong(String k){return ((Number)values.get(k)).longValue();}
 public String toString(){try{java.io.ByteArrayOutputStream b=new java.io.ByteArrayOutputStream();new java.io.ObjectOutputStream(b).writeObject(values);return java.util.Base64.getEncoder().encodeToString(b.toByteArray());}catch(Exception e){throw new RuntimeException(e);}}
}''',
         'org/json/JSONArray.java':'''package org.json;public class JSONArray implements java.io.Serializable {
 private java.util.List<Object> values=new java.util.ArrayList<>();public JSONArray put(Object o){values.add(o);return this;}
 public int length(){return values.size();}public JSONObject getJSONObject(int i){return (JSONObject)values.get(i);}
}''',
         'za/co/topprivateplug/VaultHarness.java':'''package za.co.topprivateplug;
import org.json.*;
public class VaultHarness {
 static void check(boolean value){if(!value)throw new AssertionError();}
 public static void main(String[] args)throws Exception {
  android.content.Context context=new android.content.Context();Vault first=new Vault(context);first.token("token-A");
  String origin=first.endpoint();JSONObject account=new JSONObject().put("id","account-A").put("label","Saved customer").put("status","active").put("expires",123456L);
  first.accountSnapshot(account,"token-A",origin);first.catalog(new JSONArray().put(new JSONObject().put("id","p1")));
  first.bootstrap("p1",new JSONObject().put("config",new JSONObject().put("server","private profile")).put("profile",new JSONObject().put("id","p1")).put("lease","never-cache-this-lease"),"token-A",origin);
  first.selection("p1","MTN");
  check(!context.prefs.values.get("account_snapshot").contains("Saved customer"));
  check(!context.prefs.values.get("bootstrap").contains("private profile"));
  Vault reopened=new Vault(context);check(reopened.token().equals("token-A"));
  check(reopened.accountSnapshot().getLong("expires")==123456L);check(reopened.catalog().length()==1);
  check(reopened.selection().optString("profile").equals("p1"));check(reopened.bootstrap("p1").getJSONObject("config").optString("server").equals("private profile"));
  check(reopened.bootstrap("p1").optString("lease").isEmpty());
  reopened.requireReactivation();check(new Vault(context).needsReactivation());
  String[] recovery=reopened.activationBackup();reopened.token("temporary");check(!reopened.needsReactivation());
  reopened.restoreActivation(recovery,"temporary",origin);check(reopened.token().equals("token-A")&&reopened.needsReactivation()&&reopened.bootstrap("p1")!=null);
  reopened.restoreActivation(recovery,"wrong",origin);check(reopened.token().equals("token-A"));
  context.prefs.edit().putString("account_snapshot","broken ciphertext").commit();
  check(reopened.accountSnapshot()==null && reopened.bootstrap("p1")!=null);
  reopened.accountSnapshot(account,"token-A",origin);reopened.token("token-B");
  check(reopened.accountSnapshot()==null&&reopened.catalog().length()==0&&reopened.bootstrap("p1")==null&&reopened.selection()==null);
  try{reopened.accountSnapshot(account,"token-A",origin);throw new AssertionError();}catch(Exception expected){}
  reopened.accountSnapshot(account,"token-B",origin);reopened.endpoint("https://different.example");
  check(reopened.accountSnapshot()==null&&reopened.token().isEmpty());
 }
}'''
        }
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for path,content in files.items():
                p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(content)
            subprocess.run(['javac','-d',temp]+[str(p) for p in root.rglob('*.java')],check=True,capture_output=True,text=True,timeout=30)
            subprocess.run(['java','-cp',temp,'za.co.topprivateplug.VaultHarness'],check=True,capture_output=True,text=True,timeout=15)

    def test_production_refresh_makes_no_disconnected_account_request(self):
        value=(JAVA/'MainActivity.java').read_text()
        start=value.index('    void refresh(boolean replaceSaved)')
        end=value.index('    void loadGraph()',start)
        method=value[start:end]
        harness=r'''package za.co.topprivateplug;
class JSONObject {JSONArray getJSONArray(String s){return new JSONArray();}}
class JSONArray {}
class TunnelService {static String state="Disconnected";}
class NetworkState {static boolean usable(Object context){return true;}}
class SystemClock {static long elapsedRealtime(){return 1234;}}
class Vault {int saved;String token(){return "token";}String endpoint(){return "https://account.example";}
 void accountSnapshot(JSONObject a,String t,String e){saved++;}void catalog(JSONArray p){}
}
class Api {static int requests,prepared,protectedRequests;boolean protectedRoute;
 Api(Vault v){}void tunnelOnly(){protectedRoute=true;}
 JSONObject request(String p,Object d,boolean auth){requests++;if(protectedRoute)protectedRequests++;return new JSONObject();}
 void prepareProfiles(JSONArray p,boolean replace){prepared++;}}
public class RefreshHarness {
 Vault vault=new Vault();String lastError="old error",tab="Home";JSONObject account;JSONArray profiles,points;
 long accountSyncedAt;int jobs,renders;boolean busy,refreshing,savingProfiles;
 class Handler {void post(Runnable r){r.run();}}Handler handler=new Handler();
 class Updates {void accountAlerts(JSONObject a){}}Updates updates=new Updates();
 interface Work {void run()throws Exception;}void runNetwork(Work w,boolean quiet){jobs++;try{w.run();}catch(Exception e){throw new RuntimeException(e);}}
 void render(){renders++;}void chooseCarrier(){}JSONArray fetchHistory(){return new JSONArray();}
 static void check(boolean b){if(!b)throw new AssertionError();}
 public static void main(String[] args){
  RefreshHarness h=new RefreshHarness();h.refresh(false);
  check(h.jobs==0&&Api.requests==0&&h.lastError.isEmpty());
  TunnelService.state="Reconnecting";h.refresh(false);check(h.jobs==0);
  TunnelService.state="Connected";h.refresh(false);
  check(h.jobs==1&&Api.requests==2&&Api.protectedRequests==2&&h.vault.saved==1);
  TunnelService.state="Disconnected";h.refresh(true);
  check(h.jobs==2&&Api.requests==4&&Api.protectedRequests==2&&Api.prepared==1);
 }
'''+method+'}\n'
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'RefreshHarness.java';p.write_text(harness)
            subprocess.run(['javac','-d',temp,str(p)],check=True,capture_output=True,text=True,timeout=30)
            subprocess.run(['java','-cp',temp,'za.co.topprivateplug.RefreshHarness'],check=True,capture_output=True,text=True,timeout=10)
