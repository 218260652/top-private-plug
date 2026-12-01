from pathlib import Path
import shutil,subprocess,tempfile,unittest
JAVA=Path(__file__).resolve().parents[1]/'android/app/src/main/java/za/co/topprivateplug'
@unittest.skipUnless(shutil.which('javac'),'Java compiler required')
class ServerCatalogTests(unittest.TestCase):
 def test_only_fresh_same_country_healthy_assigned_versions_are_ranked(self):
  files={'org/json/JSONObject.java':'''package org.json;public class JSONObject {
 java.util.Map<String,Object> map=new java.util.HashMap<>();public JSONObject put(String key,Object value){map.put(key,value);return this;}
 public JSONObject optJSONObject(String key){Object v=map.get(key);return v instanceof JSONObject?(JSONObject)v:null;}
 public String optString(String key){return optString(key,"");}public String optString(String key,String fallback){Object v=map.get(key);return v instanceof String?(String)v:fallback;}
 public boolean optBoolean(String key){return optBoolean(key,false);}public boolean optBoolean(String key,boolean fallback){Object v=map.get(key);return v instanceof Boolean?(Boolean)v:fallback;}
 public long optLong(String key){return optLong(key,0);}public long optLong(String key,long fallback){Object v=map.get(key);return v instanceof Number?((Number)v).longValue():fallback;}
 public int optInt(String key){return (int)optLong(key);}}
''','org/json/JSONArray.java':'''package org.json;public class JSONArray {java.util.List<JSONObject> values=new java.util.ArrayList<>();public JSONArray put(JSONObject p){values.add(p);return this;}public int length(){return values.size();}public JSONObject optJSONObject(int i){return values.get(i);}}''',
'za/co/topprivateplug/CatalogHarness.java':'''package za.co.topprivateplug;import org.json.*;
public class CatalogHarness {
 static JSONObject profile(String id,String country){return new JSONObject().put("id",id).put("version",2).put("enabled",true).put("name",id).put("location",new JSONObject().put("country",country).put("verified",true));}
 static JSONObject health(long at,long delay){return new JSONObject().put("at",at).put("latency",delay).put("version",2).put("ok",true);}
 static void check(boolean b){if(!b)throw new AssertionError();}
 public static void main(String[] args){long now=2000000;JSONObject a=profile("a","ZA"),b=profile("b","ZA"),c=profile("c","US"),records=new JSONObject().put("a",health(now,200)).put("b",health(now,50)).put("c",health(now,1));JSONArray assigned=new JSONArray().put(a).put(b).put(c);
 check(ServerCatalog.best(assigned,records,"South Africa",now).equals("b"));b.put("enabled",false);check(ServerCatalog.best(assigned,records,"South Africa",now).equals("a"));b.put("enabled",true);
 records.put("b",health(now,1).put("version",1));check(ServerCatalog.best(assigned,records,"South Africa",now).equals("a"));records.put("b",health(now,1).put("ok",false));check(ServerCatalog.best(assigned,records,"South Africa",now).equals("a"));
 records.put("a",health(now-900001,200));check(ServerCatalog.best(assigned,records,"South Africa",now).isEmpty());records.put("a",health(now+100,20));check(ServerCatalog.best(assigned,records,"South Africa",now).isEmpty());
 a.optJSONObject("location").put("conflict",true);check(ServerCatalog.country(a).equals("Location unverified"));check(ServerCatalog.country(new JSONObject().put("name","South Africa 1")).equals("Location unverified"));
 check(ServerCatalog.best(new JSONArray(),records,"South Africa",now).isEmpty());check(ServerCatalog.name(null).equals("Choose a server"));
 }}'''}
  with tempfile.TemporaryDirectory() as tmp:
   paths=[]
   for name,content in files.items():
    p=Path(tmp)/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(content);paths.append(str(p))
   subprocess.run(['javac','-d',tmp,str(JAVA/'ServerCatalog.java'),*paths],check=True,capture_output=True,text=True,timeout=30)
   subprocess.run(['java','-cp',tmp,'za.co.topprivateplug.CatalogHarness'],check=True,capture_output=True,text=True,timeout=10)
