from pathlib import Path
import tempfile,subprocess,unittest,shutil
ROOT=Path(__file__).resolve().parents[1]
@unittest.skipUnless(shutil.which('javac'),'JDK required')
class RecoveryTests(unittest.TestCase):
 def test_saved_route_success_rejection_and_profile_failure(self):
  files={
   'android/content/Context.java':'package android.content;public class Context {public java.io.File getFilesDir(){return new java.io.File(".");}}',
   'org/json/JSONObject.java':'''package org.json;public class JSONObject {java.util.Map<String,Object> m=new java.util.HashMap<>();public JSONObject put(String k,Object v){m.put(k,v);return this;}public JSONObject getJSONObject(String k){return (JSONObject)m.get(k);}public JSONArray getJSONArray(String k){return (JSONArray)m.get(k);}public String optString(String k){return m.containsKey(k)?m.get(k).toString():"";}public String toString(){return "restricted-config";}}''',
   'org/json/JSONArray.java':'''package org.json;public class JSONArray {java.util.List<JSONObject> a=new java.util.ArrayList<>();public JSONArray put(JSONObject o){a.add(o);return this;}public int length(){return a.size();}public JSONObject getJSONObject(int i){return a.get(i);}}''',
   'za/co/topprivateplug/Harness.java':'''package za.co.topprivateplug;
import org.json.*;
class TunnelService {static String state="Disconnected";}
class Vault {String t="old",origin="https://admin.example";boolean saved=true,prepared=false,reauth=true;String endpoint(){return origin;}String token(){return t;}String[] activationBackup(){return new String[]{t,Boolean.toString(saved)};}void restoreActivation(String[] b,String expected,String e){if(t.equals(expected)&&origin.equals(e)){t=b[0];saved=Boolean.parseBoolean(b[1]);reauth=true;}}JSONObject bootstrap(String id){return saved?new JSONObject().put("config",new JSONObject()):null;}JSONArray catalog(){return new JSONArray().put(new JSONObject().put("id","p1"));}void catalog(JSONArray a){}}
class XrayEngine {static int started,stopped;XrayEngine(java.io.File f){}void start(String c,int fd){if(fd!=0)throw new AssertionError("must not open browsing TUN");started++;}void stop(){stopped++;}}
class TunnelConfig {static JSONObject control(JSONObject c,String o,int p,boolean saved){if(!saved||!o.equals("https://admin.example"))throw new AssertionError();return new JSONObject();}}
class Api {static boolean route;static int fail,activations;Vault v;boolean only;Api(Vault x){v=x;}static void throughTunnel(String e,int p){route=true;}static void clearTunnel(){route=false;}void tunnelOnly(){only=true;}void verifyTunnel()throws Exception{if(!route||!only)throw new AssertionError();if(fail==1)throw new Exception("transport failed");}JSONObject activate(String code)throws Exception{if(v.saved&&(!route||!only))throw new AssertionError("direct fallback");activations++;if(!code.equals("valid"))throw new Exception("invalid code");v.t="new";v.saved=false;v.reauth=false;return new JSONObject().put("id","account");}JSONObject request(String p,Object data,boolean auth){if(!auth||!v.t.equals("new"))throw new AssertionError();return new JSONObject().put("profiles",new JSONArray());}void prepareProfiles(JSONArray a)throws Exception{if(fail==2)throw new Exception("profile failed");v.saved=true;v.prepared=true;}}
public class Harness {static void check(boolean b){if(!b)throw new AssertionError();}public static void main(String[] a)throws Exception{
 android.content.Context c=new android.content.Context();Vault v=new Vault();
 Api.fail=1;try{AccountActivation.activate(c,v,"valid","p1");throw new AssertionError();}catch(Exception expected){}check(Api.activations==0&&v.saved&&v.t.equals("old")&&!Api.route&&!AccountActivation.isRunning());
 Api.fail=0;try{AccountActivation.activate(c,v,"wrong","p1");throw new AssertionError();}catch(Exception expected){}check(v.t.equals("old")&&v.saved&&v.reauth&&!Api.route);
 Api.fail=2;try{AccountActivation.activate(c,v,"valid","p1");throw new AssertionError();}catch(Exception expected){}check(v.t.equals("old")&&v.saved&&v.reauth&&!Api.route);
 Api.fail=0;AccountActivation.activate(c,v,"valid","p1");check(v.t.equals("new")&&v.prepared&&!v.reauth&&!Api.route&&XrayEngine.started==XrayEngine.stopped);
 v=new Vault();v.saved=false;AccountActivation.activate(c,v,"valid","");check(v.prepared&&!Api.route);
}}
'''}
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)
   files['za/co/topprivateplug/AccountActivation.java']=(ROOT/'android/app/src/main/java/za/co/topprivateplug/AccountActivation.java').read_text()
   for name,content in files.items():
    p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(content)
   subprocess.run(['javac','-d',d,*map(str,root.rglob('*.java'))],check=True,capture_output=True,text=True)
   subprocess.run(['java','-cp',d,'za.co.topprivateplug.Harness'],check=True,capture_output=True,text=True)
