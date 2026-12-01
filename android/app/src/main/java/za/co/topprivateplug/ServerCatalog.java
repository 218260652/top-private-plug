package za.co.topprivateplug;
import org.json.*;

/** Country labels require evidence; carrier labels never imply an exit location. */
final class ServerCatalog {
    static String name(JSONObject profile){if(profile==null)return "Choose a server";JSONObject location=profile.optJSONObject("location");String name=location==null?"":location.optString("display_name");return name.isEmpty()?profile.optString("name","Assigned server"):name;}
    static String country(JSONObject profile){JSONObject l=profile==null?null:profile.optJSONObject("location");if(l==null||!l.optBoolean("verified")||l.optBoolean("conflict"))return "Location unverified";String code=l.optString("country");return "ZA".equals(code)?"South Africa":new java.util.Locale("",code).getDisplayCountry(java.util.Locale.ENGLISH);}
    static String label(JSONObject profile){JSONObject l=profile==null?null:profile.optJSONObject("location");return name(profile)+" · "+country(profile)+(l!=null&&l.optBoolean("conflict")?" (sources conflict)":"");}
    static JSONObject health(JSONObject records,JSONObject profile,long now){JSONObject r=records.optJSONObject(profile.optString("id"));return r!=null&&r.optInt("version")==profile.optInt("version")&&now>=r.optLong("at")&&now-r.optLong("at")<=15*60*1000?r:null;}
    static String best(JSONArray assigned,JSONObject records,String country,long now){if("Location unverified".equals(country))return "";String selected="";long best=Long.MAX_VALUE;for(int i=0;i<assigned.length();i++){JSONObject p=assigned.optJSONObject(i);if(p==null||!p.optBoolean("enabled",true)||!country(p).equals(country))continue;JSONObject h=health(records,p,now);if(h!=null&&h.optBoolean("ok")&&h.optLong("latency",-1)>=0&&h.optLong("latency")<best){best=h.optLong("latency");selected=p.optString("id");}}return selected;}
}
