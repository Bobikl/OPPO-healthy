package com.example.opponotificationrelay;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.AtomicFile;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.concurrent.*;
import org.json.JSONObject;

/** Sole owner of the app's pairing cache; it never creates watch pairing material. */
final class PairingCredentialStore {
    private static final String ALIAS="oaf_pairing_credentials_v1";
    private static final byte[] AAD="oppo-relay/pairing/v1".getBytes(StandardCharsets.UTF_8);
    private static final Object STATUS=new Object();
    private static String statusMac="",statusText="正在读取加密配对缓存…";private static boolean checking;
    private static final ExecutorService statusWorker=Executors.newSingleThreadExecutor(r->{Thread t=new Thread(r,"pairing-cache-status");t.setDaemon(true);return t;});
    private static AtomicFile file(Context c){return new AtomicFile(new File(c.getNoBackupFilesDir(),"oaf-pairing-credentials.bin"));}
    private static void validate(Context c,JSONObject value)throws Exception {
        RelayConfig.validate(value);
        if(!value.getString("mac").equalsIgnoreCase(RelayConfig.getTargetMac(c)))throw new IOException("PAIRING_TARGET_MISMATCH");
    }
    private static boolean clearLegacy(Context c){
        SharedPreferences prefs=RelayConfig.getPrefs(c);
        if(!prefs.contains("oaf_credentials")&&!prefs.contains("aes_key")&&!prefs.contains("node_id"))return true;
        return prefs.edit().remove("oaf_credentials").remove("aes_key").remove("node_id").commit();
    }
    private static void same(JSONObject first,JSONObject second)throws Exception {
        if(!first.getString("mac").equalsIgnoreCase(second.getString("mac")))throw new IOException("PAIRING_CACHE_VERIFY");
        for(String field:new String[]{"ksc","localDeviceId","kscAlias"})
            if(!MessageDigest.isEqual(RelayConfig.field(first,field),RelayConfig.field(second,field)))throw new IOException("PAIRING_CACHE_VERIFY");
    }
    static synchronized JSONObject load(Context c)throws Exception {
        JSONObject value=PrivateJsonFile.read(file(c),ALIAS,AAD);
        if(value==null){
            String legacy=RelayConfig.getPrefs(c).getString("oaf_credentials",null);
            if(legacy==null)throw new IOException("PAIRING_CACHE_MISSING");
            JSONObject original=new JSONObject(legacy);validate(c,original);
            PrivateJsonFile.write(file(c),ALIAS,AAD,original);value=PrivateJsonFile.read(file(c),ALIAS,AAD);
            validate(c,value);same(original,value);
        }
        validate(c,value);clearLegacy(c);return value;
    }
    static synchronized boolean save(Context c,JSONObject value)throws Exception {
        validate(c,value);SharedPreferences prefs=RelayConfig.getPrefs(c);long verified=prefs.getLong("credentials_verified_at",0);
        if(!prefs.edit().remove("credentials_verified_at").commit())throw new IOException("PAIRING_CACHE_SAVE");
        try{PrivateJsonFile.write(file(c),ALIAS,AAD,value);}
        catch(Exception failure){if(verified>0&&!prefs.edit().putLong("credentials_verified_at",verified).commit())FileLogger.w("OAF","旧配对验证标记未能恢复，等待重新鉴权");throw failure;}
        JSONObject stored=PrivateJsonFile.read(file(c),ALIAS,AAD);validate(c,stored);same(value,stored);
        return clearLegacy(c);
    }
    static String status(Context c){
        Context app=c.getApplicationContext();String mac=RelayConfig.getTargetMac(app);
        synchronized(STATUS){
            if(!checking){checking=true;statusWorker.execute(()->{
                String text;
                try{load(app);text=RelayConfig.getPrefs(app).contains("oaf_credentials")?"加密副本已保存，旧明文缓存清理未完成，请检查存储后重试。":
                    RelayConfig.getPrefs(app).getLong("credentials_verified_at",0)>0?"配对缓存已加密保存，并曾通过独立通道鉴权；无需重复读取。":"配对缓存已加密保存，是否可用以独立通道鉴权结果为准。";}
                catch(Exception failure){String code=failure.getMessage();text="PAIRING_CACHE_MISSING".equals(code)?"尚未读取配对信息，请先由官方完成配对，再读取已有凭据。":
                    "PAIRING_TARGET_MISMATCH".equals(code)?"配对缓存与当前目标不匹配，请重新读取官方配对。":"配对缓存暂不可读取，请解锁后重试；仍失败时重新读取官方配对。原缓存未自动删除。";}
                synchronized(STATUS){if(mac.equalsIgnoreCase(RelayConfig.getTargetMac(app))){statusMac=mac;statusText=text;}checking=false;}
            });}
            return mac.equalsIgnoreCase(statusMac)?statusText:"正在读取加密配对缓存…";
        }
    }
}
