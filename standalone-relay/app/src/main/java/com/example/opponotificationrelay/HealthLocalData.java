package com.example.opponotificationrelay;

import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import java.io.*;
import java.util.*;
import org.json.*;

/** Local maintenance runs at the next process start, before health workers or DB helpers. */
final class HealthLocalData {
    private static final String PREFS="health_local_maintenance";
    private static volatile boolean restoring;
    private static SharedPreferences state(Context c){return c.getSharedPreferences(PREFS,0);}
    static boolean pending(Context c){return !state(c).getString("pending","").isEmpty();}
    static boolean paused(Context c){return pending(c)||state(c).getBoolean("paused",false);}
    static boolean localRestore(Context c){return state(c).getBoolean("restore_local_only",false);}
    static void requireReady(Context c)throws IOException {if(pending(c))throw new IOException("HEALTH_MAINTENANCE_PENDING");}
    static void requireSync(Context c)throws IOException {if(pending(c)||localRestore(c))throw new IOException("HEALTH_LOCAL_RESTORE_ONLY");}
    static String status(Context c){String text=state(c).getString("last_result","恢复仅写入独立版历史库。删除仅处理独立版的本地健康数据。");return pending(c)?text+"\n本地维护尚未完成，请等待或重试。":text;}
    static boolean restoring(){return restoring;}
    static boolean prepared(Context c){return !state(c).getString("ready","").isEmpty();}
    static void resume(Context c)throws IOException {if(pending(c))throw new IOException("HEALTH_MAINTENANCE_PENDING");if(!state(c).edit().putBoolean("paused",false).commit())throw new IOException("HISTORY_SAVE");}
    private static File stage(Context c,String name)throws IOException {
        if(!name.matches("stage-[0-9a-f-]{36}"))throw new IOException("RESTORE_STAGE");return new File(OfficialHistoryStore.root(c),name);
    }
    private static void idle(Context c)throws IOException {
        if(HistoryImportUi.running()||OfficialHealthExport.get(c).state().running||SnoreRecordingService.isRunning()||restoring||maintenanceRunning)throw new IOException("HEALTH_MAINTENANCE_BUSY");
    }
    static synchronized void prepare(Context c,Uri tree)throws Exception {
        idle(c);if(pending(c))throw new IOException("HEALTH_MAINTENANCE_PENDING");if(prepared(c))throw new IOException("RESTORE_ALREADY_PREPARED");
        Context app=c.getApplicationContext();File root=OfficialHistoryStore.root(app);if(!root.exists()&&!root.mkdirs())throw new IOException("HISTORY_DIRECTORY");
        File stage=new File(root,"stage-"+UUID.randomUUID());if(!stage.mkdir())throw new IOException("HISTORY_DIRECTORY");
        if(!state(app).edit().putString("preparing",stage.getName()).putString("last_result","正在核对备份文件及身份…").commit()){OfficialHistoryStore.remove(stage);throw new IOException("HISTORY_SAVE");}
        restoring=true;
        new Thread(()->{boolean ready=false;String message;
            try{
                Map<String,Uri> documents=new HashMap<>();Uri children=DocumentsContract.buildChildDocumentsUriUsingTree(tree,DocumentsContract.getTreeDocumentId(tree));
                try(Cursor rows=app.getContentResolver().query(children,new String[]{DocumentsContract.Document.COLUMN_DOCUMENT_ID,DocumentsContract.Document.COLUMN_DISPLAY_NAME},null,null,null)){
                    if(rows==null)throw new IOException("RESTORE_DIRECTORY");while(rows.moveToNext()){String name=rows.getString(1);if(!Arrays.asList("manifest.json","database.db","bak_database.db").contains(name))continue;if(documents.put(name,DocumentsContract.buildDocumentUriUsingTree(tree,rows.getString(0)))!=null)throw new IOException("RESTORE_DUPLICATE_FILE");}
                }
                JSONObject meta=HealthBackup.prepare(name->{Uri file=documents.get(name);if(file==null)throw new IOException("RESTORE_FILE_MISSING");InputStream in=app.getContentResolver().openInputStream(file);if(in==null)throw new IOException("RESTORE_FILE_MISSING");return in;},stage,()->true);
                HealthAccountStore.requireAccount(app,meta.getString("account"));File old=OfficialHistoryStore.current(app);
                if(old!=null&&!meta.getString("account").equals(OfficialHistoryStore.json(new File(old,"manifest.json")).getString("account")))throw new IOException("HISTORY_ACCOUNT_CHANGED");
                if(!state(app).edit().putString("ready",stage.getName()).remove("preparing").commit())throw new IOException("HISTORY_SAVE");ready=true;message="备份核对通过。点击“应用已核对的恢复”后应用退出；重新打开完成切换。";
            }catch(Exception failure){message="备份未通过核对，未改变现有健康数据。请检查完整清单、数据库及账号归属。";}
            finally{if(!ready)try{OfficialHistoryStore.remove(stage);}catch(Exception failure){/* preparing remains durable for startup cleanup. */}restoring=false;}
            state(app).edit().putString("last_result",message).commit();
        },"local-health-restore").start();
    }
    static synchronized void queue(Context c,boolean delete)throws Exception {
        idle(c);if(pending(c))throw new IOException("HEALTH_MAINTENANCE_PENDING");
        String ready=state(c).getString("ready","");if(!delete&&ready.isEmpty())throw new IOException("RESTORE_NOT_PREPARED");
        // Existing destination owner revokes outstanding HTTP / Root write permits first.
        CloudSyncState.change(c,"enabled",false);OfficialHistoryStore.setAllowed(c,false);
        if(!state(c).edit().putString("pending",delete?"delete":"restore").putBoolean("paused",true).commit())throw new IOException("HISTORY_SAVE");
    }
    static synchronized void discard(Context c)throws Exception {
        idle(c);requireReady(c);String ready=state(c).getString("ready","");if(ready.isEmpty())return;
        File file=stage(c,ready),current=OfficialHistoryStore.current(c);if(file.equals(current))throw new IOException("RESTORE_STAGE");
        OfficialHistoryStore.remove(file);if(!state(c).edit().remove("ready").putString("last_result","已丢弃本次私有恢复暂存，外部备份及现有健康数据保留。").commit())throw new IOException("HISTORY_SAVE");
    }
    static synchronized boolean canCancelRestore(Context c){
        if(maintenanceRunning||!"restore".equals(state(c).getString("pending","")))return false;
        File current=OfficialHistoryStore.current(c);return current==null||!current.getName().equals(state(c).getString("ready",""));
    }
    static synchronized void cancelRestore(Context c)throws Exception {
        if(!canCancelRestore(c))throw new IOException("RESTORE_ALREADY_PUBLISHED");
        if(!state(c).edit().remove("pending").putString("last_result","已取消尚未应用的恢复，现有健康数据保留。可丢弃暂存后重新选择备份。").commit())throw new IOException("HISTORY_SAVE");
    }
    private static boolean maintenanceRunning;
    static synchronized void startup(Context c){
        if(maintenanceRunning)return;
        if(!pending(c)&&state(c).getString("preparing","").isEmpty())return;
        maintenanceRunning=true;Context app=c.getApplicationContext();
        new Thread(()->{try{synchronized(OfficialHistoryStore.LOCK){synchronized(SyncCommit.LOCK){recover(app);}}}finally{synchronized(HealthLocalData.class){maintenanceRunning=false;}}},"local-health-maintenance").start();
    }
    static synchronized boolean maintenanceRunning(){return maintenanceRunning;}
    static void recover(Context c){
        SharedPreferences p=state(c);String operation=p.getString("pending","");
        try{
            String preparing=p.getString("preparing","");if(!preparing.isEmpty()&&!preparing.equals(p.getString("ready",""))){OfficialHistoryStore.remove(stage(c,preparing));if(!p.edit().remove("preparing").commit())throw new IOException("HISTORY_SAVE");}
            if(operation.isEmpty())return;
            if(operation.equals("delete"))delete(c);
            else if(operation.equals("restore")){
                File stage=stage(c,p.getString("ready",""));JSONObject meta=OfficialHistoryStore.json(new File(stage,"manifest.json"));
                if(!meta.getBoolean("localRestore")||!HealthBackup.hash(new File(stage,"databases/database.db")).equals(meta.getString("databaseSha256"))||!HealthBackup.hash(new File(stage,"databases/bak_database.db")).equals(meta.getString("backupSha256")))throw new IOException("RESTORE_CHECKSUM");
                HealthAccountStore.requireAccount(c,meta.getString("account"));
                File old=OfficialHistoryStore.current(c);if(old!=null&&!meta.getString("account").equals(OfficialHistoryStore.json(new File(old,"manifest.json")).getString("account")))throw new IOException("HISTORY_ACCOUNT_CHANGED");
                if(!c.getSharedPreferences("official_history",0).edit().putString("current",stage.getName()).putString("last_result","已恢复本地备份；重新导入官方历史将替换此恢复副本。").commit())throw new IOException("HISTORY_SAVE");
                // Derived rows from the previous history must never survive a pointer change.
                deleteDatabase(c,"health-details.db");
                clearOfficialActivity(c);
            }else throw new IOException("HEALTH_MAINTENANCE_OPERATION");
            String result=operation.equals("delete")?"独立版本地健康数据已删除，自动采集已暂停。配对、账号登录、通知设置及外部备份保留。":"已恢复到独立版历史库。恢复副本仅供本地查看，不上传官方应用或云端。原始手表档案保留，自动采集已暂停。";
            if(!p.edit().putBoolean("restore_local_only",operation.equals("restore")).remove("pending").remove("ready").putString("last_result",result).commit())throw new IOException("HISTORY_SAVE");
        }catch(Exception failure){p.edit().putString("last_result","本地维护尚未完成，自动采集与同步保持暂停。重新打开应用可重试；请勿删除唯一备份。").commit();}
    }
    private static void deleteDatabase(Context c,String name)throws Exception {
        File path=c.getDatabasePath(name);for(String suffix:new String[]{"","-wal","-shm","-journal"})OfficialHistoryStore.remove(new File(path.getPath()+suffix));
    }
    private static void clearOfficialActivity(Context c)throws Exception {
        File file=c.getDatabasePath("health-archive.db");if(!file.exists())return;
        try(android.database.sqlite.SQLiteDatabase db=android.database.sqlite.SQLiteDatabase.openDatabase(file.getPath(),null,android.database.sqlite.SQLiteDatabase.OPEN_READWRITE,null)){
            db.beginTransaction();try{for(String name:new String[]{"official_activity","official_activity_scope"}){
                try(Cursor rows=db.rawQuery("SELECT name FROM sqlite_master WHERE type='table' AND name=?",new String[]{name})){if(rows.moveToFirst())db.execSQL("DELETE FROM "+OfficialHistoryStore.q(name));}
            }db.setTransactionSuccessful();}finally{db.endTransaction();}
        }
    }
    private static void delete(Context c)throws Exception {
        for(String name:new String[]{"health-archive.db","health-details.db","cloud-journal-v1.db","official-sync.db","snore-sessions.db","osa-inputs.db"})deleteDatabase(c,name);
        for(String name:new String[]{"official-history","snore-recordings","health-sync-probe"})OfficialHistoryStore.remove(new File(c.getFilesDir(),name));
        for(String name:new String[]{"health_ui","health_sync","cloud_sync_v1","official_sync_v1","health_sync_v1","sleep_habits_v1","osa_local_results","health_export"})if(!c.getSharedPreferences(name,0).edit().clear().commit())throw new IOException("HISTORY_SAVE");
        if(!c.getSharedPreferences("official_history",0).edit().clear().putBoolean("allow_official",false).commit())throw new IOException("HISTORY_SAVE");
    }
    static boolean officialImported(Context c){return state(c).edit().putBoolean("restore_local_only",false).commit();}
}
