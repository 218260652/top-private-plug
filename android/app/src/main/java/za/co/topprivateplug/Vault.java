package za.co.topprivateplug;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import org.json.JSONObject;
import org.json.JSONArray;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class Vault {
    static final String DEFAULT_SERVICE_ORIGIN = "https://top-private-plug-admin.onrender.com";
    private final SharedPreferences prefs;
    private final Context context;
    Vault(Context context) { this.context=context.getApplicationContext();DeviceKey.initialize(context);prefs = context.getSharedPreferences("tpp", Context.MODE_PRIVATE); }
    String endpoint() { return prefs.getString("endpoint", DEFAULT_SERVICE_ORIGIN); }
    void endpoint(String value) { synchronized(Vault.class) { prefs.edit().putString("endpoint", value).remove("token").remove("catalog").remove("bootstrap").remove("history").remove("account_snapshot").remove("selection").remove("reauth_scope").commit();
    } }
    private SecretKey legacyKey() throws Exception {
        KeyStore store=KeyStore.getInstance("AndroidKeyStore");store.load(null);
        String wrapped=prefs.getString("legacy_wrapped_storage","");
        if(!store.containsAlias("tpp_storage_rsa")) {
            if(!wrapped.isEmpty()) throw new Exception("Saved storage key is unavailable.");
            LegacyKeys.generate(context,"tpp_storage_rsa","RSA",2048);
        }
        Cipher rsa=Cipher.getInstance("RSA/ECB/PKCS1Padding");
        byte[] bytes;
        if(wrapped.isEmpty()) {
            bytes=new byte[32];new java.security.SecureRandom().nextBytes(bytes);
            rsa.init(Cipher.ENCRYPT_MODE,store.getCertificate("tpp_storage_rsa").getPublicKey());
            if(!prefs.edit().putString("legacy_wrapped_storage",Base64.encodeToString(rsa.doFinal(bytes),Base64.NO_WRAP)).commit())
                throw new Exception("Could not save encrypted storage key.");
        } else {
            rsa.init(Cipher.DECRYPT_MODE,store.getKey("tpp_storage_rsa",null));
            bytes=rsa.doFinal(Base64.decode(wrapped,Base64.NO_WRAP));
        }
        try { return new javax.crypto.spec.SecretKeySpec(bytes,"AES"); }
        finally { java.util.Arrays.fill(bytes,(byte)0); }
    }
    private SecretKey key() throws Exception {
        if(android.os.Build.VERSION.SDK_INT<23 || prefs.contains("legacy_wrapped_storage")) return legacyKey();
        KeyStore store = KeyStore.getInstance("AndroidKeyStore"); store.load(null);
        if (!store.containsAlias("tpp_storage")) {
            KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
            generator.init(new KeyGenParameterSpec.Builder("tpp_storage", KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
            generator.generateKey();
        }
        return (SecretKey)store.getKey("tpp_storage", null);
    }
    private String encrypt(String value) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        SecretKey storageKey=key();
        if(android.os.Build.VERSION.SDK_INT<23 || prefs.contains("legacy_wrapped_storage")) {
            byte[] iv=new byte[12];new java.security.SecureRandom().nextBytes(iv);
            cipher.init(Cipher.ENCRYPT_MODE,storageKey,new GCMParameterSpec(128,iv));
        } else cipher.init(Cipher.ENCRYPT_MODE,storageKey);
        return Base64.encodeToString(cipher.getIV(), Base64.NO_WRAP) + ":" + Base64.encodeToString(cipher.doFinal(value.getBytes("UTF-8")), Base64.NO_WRAP);
    }
    private String decrypt(String value) throws Exception {
        if (value.isEmpty()) return "";
        String[] parts = value.split(":",2);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, Base64.decode(parts[0], Base64.NO_WRAP)));
        return new String(cipher.doFinal(Base64.decode(parts[1], Base64.NO_WRAP)), "UTF-8");
    }
    void token(String value) throws Exception { synchronized(Vault.class) {
        SharedPreferences.Editor edit=prefs.edit().remove("catalog").remove("bootstrap").remove("history").remove("account_snapshot").remove("selection").remove("reauth_scope");
        if(value.isEmpty()) edit.remove("token"); else edit.putString("token",encrypt(value));
        if(!edit.commit()) throw new Exception("Could not save access on this phone.");

    } }
    String token() { synchronized(Vault.class) {
        try { return decrypt(prefs.getString("token", "")); } catch(Exception error) { return ""; }

    } }
    void requireReactivation() throws Exception { synchronized(Vault.class) {
        if(!token().isEmpty()&&!prefs.edit().putString("reauth_scope",scope()).commit())throw new Exception("Could not save access state.");
    } }
    boolean needsReactivation() { synchronized(Vault.class) {
        try{return !token().isEmpty()&&scope().equals(prefs.getString("reauth_scope",""));}catch(Exception e){return false;}
    } }
    private static final String[] ACCESS_KEYS={"token","catalog","bootstrap","history","account_snapshot","selection","reauth_scope"};
    String[] activationBackup() { synchronized(Vault.class) {
        String[] values=new String[ACCESS_KEYS.length];for(int i=0;i<values.length;i++)values[i]=prefs.getString(ACCESS_KEYS[i],null);return values;
    } }
    void restoreActivation(String[] values,String expectedToken,String expectedOrigin) throws Exception { synchronized(Vault.class) {
        if(!expectedToken.equals(token())||!expectedOrigin.equals(endpoint()))return;
        SharedPreferences.Editor edit=prefs.edit();for(int i=0;i<ACCESS_KEYS.length;i++){if(values[i]==null)edit.remove(ACCESS_KEYS[i]);else edit.putString(ACCESS_KEYS[i],values[i]);}
        if(!edit.commit())throw new Exception("Could not restore saved access. Retry activation.");
    } }
    private String scope() throws Exception {
        byte[] value=java.security.MessageDigest.getInstance("SHA-256").digest((endpoint()+"\n"+token()).getBytes("UTF-8"));
        return Base64.encodeToString(value,Base64.NO_WRAP);
    }
    void catalog(JSONArray profiles) throws Exception { synchronized(Vault.class) {
        if(token().isEmpty()) return;
        String value=new JSONObject().put("scope",scope()).put("profiles",profiles).toString();
        if(!prefs.edit().putString("catalog",encrypt(value)).commit()) throw new Exception("Could not save connection list.");

    } }
    JSONArray catalog() { synchronized(Vault.class) {
        try {
            if(token().isEmpty()) return new JSONArray();
            JSONObject value=new JSONObject(decrypt(prefs.getString("catalog","")));
            return scope().equals(value.optString("scope"))?value.getJSONArray("profiles"):new JSONArray();
        } catch(Exception ignored) { return new JSONArray(); }

    } }
    void accountSnapshot(JSONObject account,String expectedToken,String expectedOrigin) throws Exception { synchronized(Vault.class) {
        if(token().isEmpty() || !expectedToken.equals(token()) || !expectedOrigin.equals(endpoint()))
            throw new Exception("Saved access changed during account update.");
        JSONObject data=new JSONObject().put("scope",scope()).put("account",account);
        if(!prefs.edit().putString("account_snapshot",encrypt(data.toString())).commit())
            throw new Exception("Could not save account details.");
    } }
    JSONObject accountSnapshot() { synchronized(Vault.class) {
        try {
            if(token().isEmpty())return null;
            JSONObject data=new JSONObject(decrypt(prefs.getString("account_snapshot","")));
            return scope().equals(data.optString("scope"))?data.getJSONObject("account"):null;
        } catch(Exception ignored){return null;}
    } }
    void selection(String profile,String carrier) throws Exception { synchronized(Vault.class) {
        if(token().isEmpty())return;
        JSONObject data=new JSONObject().put("scope",scope()).put("profile",profile).put("carrier",carrier);
        if(!prefs.edit().putString("selection",encrypt(data.toString())).commit())throw new Exception("Could not save selected connection.");
    } }
    JSONObject selection() { synchronized(Vault.class) {
        try {
            if(token().isEmpty())return null;
            JSONObject data=new JSONObject(decrypt(prefs.getString("selection","")));
            return scope().equals(data.optString("scope"))?data:null;
        }catch(Exception ignored){return null;}
    } }
    JSONArray history(int hours) { synchronized(Vault.class) {
        JSONArray result=new JSONArray();
        try {
            JSONObject data=new JSONObject(decrypt(prefs.getString("history","")));
            if(!scope().equals(data.optString("scope")))return result;
            JSONArray values=data.getJSONArray("points");long cutoff=System.currentTimeMillis()/1000-hours*3600L;
            for(int i=0;i<values.length();i++){JSONObject value=values.getJSONObject(i);if(value.getLong("at")>=cutoff)result.put(value);}
        }catch(Exception ignored){}
        return result;
    } }
    void bootstrap(String profileId, JSONObject result, String expectedToken, String expectedOrigin) throws Exception { synchronized(Vault.class) {
        if(!expectedToken.equals(token()) || !expectedOrigin.equals(endpoint())) throw new Exception("Saved access changed during connection. Retry.");
        if(token().isEmpty()) throw new Exception("Activate your access first.");
        JSONObject records;
        try { records=new JSONObject(decrypt(prefs.getString("bootstrap",""))); } catch(Exception ignored) { records=new JSONObject(); }
        if(!scope().equals(records.optString("scope"))) records=new JSONObject().put("scope",scope()).put("profiles",new JSONObject());
        // Leases are single-session credentials and are never cached or reused.
        JSONObject value=new JSONObject().put("config",result.getJSONObject("config"))
            .put("profile",result.getJSONObject("profile"));
        records.getJSONObject("profiles").put(profileId,value);
        if(!prefs.edit().putString("bootstrap",encrypt(records.toString())).commit()) throw new Exception("Could not save the connection profile.");

    } }
    JSONObject bootstrap(String profileId) { synchronized(Vault.class) {
        try {
            if(token().isEmpty()) return null;
            JSONObject value=new JSONObject(decrypt(prefs.getString("bootstrap","")));
            return scope().equals(value.optString("scope"))?value.getJSONObject("profiles").optJSONObject(profileId):null;
        } catch(Exception ignored) { return null; }

    } }
    JSONArray mergeHistory(JSONArray fresh,int hours,String expectedToken,String expectedOrigin) throws Exception { synchronized(Vault.class) {
        if(!expectedToken.equals(token())||!expectedOrigin.equals(endpoint()))throw new Exception("Account changed during history refresh.");
        if(token().isEmpty())return new JSONArray();
        java.util.TreeMap<Long,JSONObject> records=new java.util.TreeMap<>();
        try {JSONObject stored=new JSONObject(decrypt(prefs.getString("history","")));if(scope().equals(stored.optString("scope"))){JSONArray items=stored.getJSONArray("points");for(int i=0;i<items.length();i++){JSONObject v=items.getJSONObject(i);records.put(v.getLong("at"),v);}}}catch(Exception ignored){}
        for(int i=0;i<fresh.length();i++){JSONObject v=fresh.getJSONObject(i);records.put(v.getLong("at"),v);}
        long now=System.currentTimeMillis()/1000;records.headMap(now-7*86400L).clear();
        while(records.size()>10080)records.pollFirstEntry();
        JSONArray all=new JSONArray(),selected=new JSONArray();for(java.util.Map.Entry<Long,JSONObject> entry:records.entrySet()){all.put(entry.getValue());if(entry.getKey()>=now-hours*3600L)selected.put(entry.getValue());}
        prefs.edit().putString("history",encrypt(new JSONObject().put("scope",scope()).put("points",all).toString())).apply();return selected;
    } }
}


