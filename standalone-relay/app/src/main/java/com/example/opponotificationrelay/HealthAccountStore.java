package com.example.opponotificationrelay;
import android.content.Context;
import android.util.AtomicFile;
import java.io.*;
import java.nio.charset.StandardCharsets;
import org.json.JSONObject;

/** Authenticated encrypted session, excluded from backup. */
final class HealthAccountStore {
    private static volatile long generation;private static long operation;
    static long generation(){return generation;}
    static long begin(){synchronized(SyncCommit.LOCK){return ++operation;}}
    static void cancel(long expected){synchronized(SyncCommit.LOCK){if(expected==operation)operation++;}}
    static boolean valid(long expected){synchronized(SyncCommit.LOCK){return expected==operation&&!Thread.currentThread().isInterrupted();}}
    private static android.content.SharedPreferences state(Context c){return c.getSharedPreferences("health_account_state_v1",0);}
    private static final String ALIAS="health_account_session_v1";
    private static final byte[] AAD="oppo-relay/health-account/v1".getBytes(StandardCharsets.UTF_8);
    private static AtomicFile file(Context c){return new AtomicFile(new File(c.getNoBackupFilesDir(),"health-account-session.bin"));}
    static boolean exists(Context c){synchronized(SyncCommit.LOCK){return !state(c).getBoolean("revoked",false)&&file(c).getBaseFile().exists();}}
    static JSONObject load(Context c)throws Exception {synchronized(SyncCommit.LOCK){return state(c).getBoolean("revoked",false)?null:decrypt(file(c),true);}}
    static JSONObject configuration(Context c)throws Exception {synchronized(SyncCommit.LOCK){
        AtomicFile config=new AtomicFile(new File(c.getNoBackupFilesDir(),"health-account-configuration.bin"));
        JSONObject value=decrypt(config,false);
        if(value!=null)return value;
        JSONObject saved=load(c);if(saved==null)return null;
        value=configurationOnly(saved);encrypt(config,value);return value;
    }}
    private static JSONObject decrypt(AtomicFile storage,boolean session)throws Exception {
        JSONObject value=PrivateJsonFile.read(storage,ALIAS,AAD);return value==null?null:session?validate(value):value;
    }
    static JSONObject validate(JSONObject value)throws Exception {
        if(value.getInt("schema")!=1)throw new IOException("SESSION_FORMAT");
        for(String field:new String[]{"account","token","deviceId","wirePackage","appId","httpSecret","appVersion","versionName"}){
            String text=value.getString(field);
            if(text.isEmpty()||text.length()>8192||text.codePoints().anyMatch(Character::isISOControl))throw new IOException("SESSION_FORMAT");
        }
        if(!"com.heytap.health".equals(value.getString("wirePackage")))throw new IOException("SESSION_AUDIENCE");
        return value;
    }
    static void requireAccount(Context c,String account)throws Exception {
        JSONObject session=load(c);if(session!=null&&!account.equals(session.getString("account")))throw new IOException("ACCOUNT_HISTORY_MISMATCH");
    }
    static void save(Context c,JSONObject value,long expected)throws Exception {
        validate(value);Runnable stop;
        synchronized(OfficialHistoryStore.LOCK){synchronized(SyncCommit.LOCK){
            if(!valid(expected))throw new IOException("ACCOUNT_OPERATION_CANCELLED");
            File history=OfficialHistoryStore.current(c);
            if(history!=null&&new File(history,"manifest.json").isFile()&&!value.getString("account").equals(OfficialHistoryStore.json(new File(history,"manifest.json")).getString("account")))throw new IOException("ACCOUNT_HISTORY_MISMATCH");
            encrypt(new AtomicFile(new File(c.getNoBackupFilesDir(),"health-account-configuration.bin")),configurationOnly(value));
            encrypt(file(c),value);
            if(state(c).getBoolean("revoked",false)&&!state(c).edit().putBoolean("revoked",false).commit())throw new IOException("SESSION_SAVE");
            generation++;stop=CloudSyncEngine.revoke();
        }}
        stop.run();CloudSyncScheduler.schedule(c,true);
    }
    private static JSONObject configurationOnly(JSONObject value)throws Exception {
        JSONObject result=new JSONObject(value.toString());
        for(String field:new String[]{"account","token","deviceId","source","verifiedAt","verification","lastError"})result.remove(field);
        return result;
    }
    private static void encrypt(AtomicFile storage,JSONObject value)throws Exception {
        PrivateJsonFile.write(storage,ALIAS,AAD,value);
    }
    static void clear(Context c,long expected)throws Exception {
        Runnable stop;
        synchronized(SyncCommit.LOCK){
            if(!valid(expected))throw new IOException("ACCOUNT_OPERATION_CANCELLED");
            // Configuration recovery is optional; a damaged config must never block logout.
            try{configuration(c);}catch(Exception ignored){}
            if(!state(c).edit().putBoolean("revoked",true).commit())throw new IOException("SESSION_LOGOUT_SAVE");
            generation++;file(c).delete();stop=CloudSyncEngine.revoke();
        }
        stop.run();CloudSyncScheduler.cancelManual(c);CloudSyncScheduler.schedule(c,true);
    }
}
