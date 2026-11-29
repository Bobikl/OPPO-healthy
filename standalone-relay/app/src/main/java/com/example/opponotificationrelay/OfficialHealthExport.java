package com.example.opponotificationrelay;

import android.content.*;
import android.content.pm.PackageInfo;
import android.database.Cursor;
import android.net.Uri;
import android.os.*;
import android.provider.DocumentsContract;
import org.json.*;
import java.io.*;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;

/** One application-owned export. It never publishes or merges an imported history. */
final class OfficialHealthExport {
    static final String PRIVACY="导出文件是未加密的健康与身份数据，可能包含个人资料、设备标识和运动轨迹。请妥善保管，不要公开上传或分享给不信任的人。选择云盘目录时，该服务可能上传文件。\n\n仅导出官方应用在本机已有的健康数据，不补拉云端或手表历史；清除已识别的登录令牌和蓝牙秘密字段，不包含官方偏好文件或本应用配对凭据。此功能不提供向官方应用恢复数据。";
    static final class State {
        final boolean running,cancellable;final int percent;final String message;
        State(boolean r,boolean c,int p,String m){running=r;cancellable=c;percent=p;message=m;}
    }
    private static OfficialHealthExport instance;
    static synchronized OfficialHealthExport get(Context c){if(instance==null)instance=new OfficialHealthExport(c.getApplicationContext());return instance;}
    private final Context context;
    private final SharedPreferences prefs;
    private volatile State state;
    private Job job;
    private OfficialHealthExport(Context c){
        context=c;prefs=c.getSharedPreferences("health_export",0);
        state=new State(false,false,0,prefs.getString("last_result","尚未导出"));
        if(prefs.getBoolean("in_progress",false)){
            job=new Job(null);state=new State(true,false,0,"正在清理上次导出遗留的私有暂存与临时授权…");job.worker.start();
        }
    }
    State state(){return state;}
    synchronized boolean start(Uri tree){
        if(job!=null)return false;
        OfficialHistoryStore.requireAllowed(context);job=new Job(tree);state=new State(true,true,0,"正在准备导出…");job.worker.start();return true;
    }
    synchronized void cancel(){if(job!=null)job.cancel();}
    private void cleanupStage(String name)throws Exception {
        if(name.isEmpty())return;
        if(!name.matches("stage-[0-9a-f-]{36}"))throw new IOException("EXPORT_STAGE");
        File file=new File(OfficialHistoryStore.root(context),name),current=OfficialHistoryStore.current(context);
        if(current!=null&&current.getCanonicalFile().equals(file.getCanonicalFile()))throw new IOException("EXPORT_STAGE");
        OfficialHistoryStore.remove(file);
    }
    private void releaseGrant(String tree,int flags)throws Exception {
        if(tree.isEmpty()||flags==0)return;Uri uri=Uri.parse(tree);int held=0;
        for(UriPermission p:context.getContentResolver().getPersistedUriPermissions())if(p.getUri().equals(uri)){
            if(p.isReadPermission())held|=Intent.FLAG_GRANT_READ_URI_PERMISSION;if(p.isWritePermission())held|=Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
        }
        if((held&flags)!=0)context.getContentResolver().releasePersistableUriPermission(uri,held&flags);
    }
    private void recover()throws Exception {
        cleanupStage(prefs.getString("stage",""));
        releaseGrant(prefs.getString("tree",""),prefs.getInt("grant",0));
        if(!prefs.edit().remove("stage").remove("tree").remove("grant").putBoolean("in_progress",false).commit())throw new IOException("EXPORT_STATE");
    }
    private final class Job implements Runnable {
        final Uri tree;final Thread worker;final AtomicInteger phase=new AtomicInteger();
        volatile OfficialSettingsClient client;volatile Folder folder;
        Job(Uri tree){this.tree=tree;worker=new Thread(this,tree==null?"health-export-recovery":"official-health-export");}
        boolean active(){return phase.get()==0&&OfficialHistoryStore.allowed(context);}
        void progress(int percent,String message){state=new State(true,tree!=null&&phase.get()==0,percent,message);}
        void cancel(){
            if(tree==null||!phase.compareAndSet(0,1))return;
            state=new State(true,false,state.percent,"正在取消并清理本次导出…");worker.interrupt();
            new Thread(()->{OfficialSettingsClient c=client;if(c!=null)c.cancel();Folder f=folder;if(f!=null)f.cancel();},"health-export-cancel").start();
        }
        @Override public void run(){
            File stage=null;boolean completed=false;String result="";int ownedGrant=0;
            try{
                if(tree==null)completed=prefs.getBoolean("last_complete",false);
                recover();
                if(tree==null){result=completed?prefs.getString("last_result","")+"\n私有暂存与临时授权已清理。":"上次导出中断，私有暂存已清理。请核对原目录中的完整 manifest.json；未确认完成的文件不能当作有效备份，可重新选择目录导出。";return;}
                HealthExportFiles.check(this::active);ContentResolver resolver=context.getContentResolver();
                int required=Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION,existing=0;
                for(UriPermission p:resolver.getPersistedUriPermissions())if(p.getUri().equals(tree)){if(p.isReadPermission())existing|=Intent.FLAG_GRANT_READ_URI_PERMISSION;if(p.isWritePermission())existing|=Intent.FLAG_GRANT_WRITE_URI_PERMISSION;}
                ownedGrant=required&~existing;
                if(!prefs.edit().putBoolean("in_progress",true).putBoolean("last_complete",false).putString("tree",tree.toString()).putInt("grant",ownedGrant).commit())throw new IOException("EXPORT_STATE");
                if(ownedGrant!=0)resolver.takePersistableUriPermission(tree,ownedGrant);
                PackageInfo source=context.getPackageManager().getPackageInfo("com.heytap.health",0);
                stage=OfficialHistoryStore.createStage(context);
                if(!prefs.edit().putString("stage",stage.getName()).commit())throw new IOException("EXPORT_STATE");
                progress(5,"正在只读获取官方主库与备份库…");client=new OfficialSettingsClient(context);HealthExportFiles.check(this::active);client.exportHistory(stage);
                JSONObject original=OfficialHistoryStore.json(new File(stage,"manifest.json"));
                String[] names={"database.db","bak_database.db"},keys={"tables","backupTables"};
                JSONArray[] removed=new JSONArray[2];
                for(int i=0;i<names.length;i++){
                    progress(35+i*15,"正在核对数据库并清除已识别凭据（"+(i+1)+"/2）…");
                    removed[i]=HealthExportSnapshot.prepare(new File(stage,"databases/"+names[i]),original.getJSONObject(keys[i]),this::active);
                }
                HealthExportFiles.check(this::active);
                String id=UUID.randomUUID().toString(),name="official-health-"+LocalDateTime.now().format(DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss",Locale.ROOT))+"-"+id.substring(0,8);
                folder=new Folder(tree,name);JSONArray databases=new JSONArray();
                for(int i=0;i<names.length;i++){
                    progress(65+i*10,"正在保存并回读校验数据库（"+(i+1)+"/2）…");
                    JSONObject file=HealthExportFiles.copy(new File(stage,"databases/"+names[i]),names[i],folder,this::active);
                    databases.put(file.put("tables",original.getJSONObject(keys[i])).put("redactedColumns",removed[i]));
                }
                JSONObject readme=HealthExportFiles.text("README.txt",PRIVACY+"\n\n请保留 manifest.json 并核对其中两份数据库的文件大小、SHA-256 和表计数。仅完整且状态为 complete 的清单表示本次导出已完成；没有完整清单的目录可能是中断产物。主库与备份库分别是一致性快照，不保证取自同一时刻。\n",folder,this::active);
                progress(90,"正在清理私有暂存并写入校验清单…");cleanupStage(stage.getName());stage=null;
                if(!prefs.edit().remove("stage").commit())throw new IOException("EXPORT_STATE");
                JSONObject manifest=new JSONObject().put("schema",1).put("status","complete").put("exportId",id)
                    .put("scope","official_app_local").put("sourcePackage","com.heytap.health").put("sourceVersion",source.versionName)
                    .put("snapshotReadAt",original.getLong("readAt")).put("completedAt",Instant.now().toString())
                    .put("encrypted",false).put("independentDatabaseSnapshots",true).put("databases",databases).put("readme",readme).put("privacy",PRIVACY);
                HealthExportFiles.text("manifest.json",manifest.toString(2)+"\n",folder,this::active);
                synchronized(SyncCommit.LOCK){HealthExportFiles.check(this::active);if(!phase.compareAndSet(0,2))throw new InterruptedIOException("EXPORT_CANCELLED");}
                completed=true;result="导出完成\n目录："+folder.name+"\n已保存 2 份数据库、README.txt 和校验清单，文件回读校验通过。\n文件为明文敏感数据，请妥善保管。";
            }catch(Exception failure){
                result=(tree==null?"上次导出的临时清理失败":phase.get()==1?"导出已取消":"导出失败")+"\n未确认完成本次操作。\n"+error(failure);
            }finally{
                // Cancellation interrupts IO, but must not interrupt the following cleanup.
                Thread.interrupted();if(client!=null)client.cancel();boolean pending=false;
                String pendingStage=stage!=null?stage.getName():prefs.getString("stage","");
                try{cleanupStage(pendingStage);}catch(Exception failure){pending=true;result+="\n私有暂存未能清理，下次进入本页会重试。";}
                if(!completed&&folder!=null&&!folder.discard())result+="\n部分外部文件未能移除，请在所选位置手动检查／删除目录："+folder.name;
                try{releaseGrant(prefs.getString("tree",""),prefs.getInt("grant",0));}catch(Exception failure){pending=true;result+="\n临时目录授权未能释放，下次进入本页会重试。";}
                SharedPreferences.Editor edit=prefs.edit().putBoolean("in_progress",pending).putBoolean("last_complete",completed).putString("last_result",result);
                if(!pending)edit.remove("stage").remove("tree").remove("grant");
                if(!edit.commit())result+="\n任务结果未能持久保存。";
                synchronized(OfficialHealthExport.this){state=new State(false,false,completed?100:0,result);if(job==this)job=null;}
            }
        }
    }
    private static String error(Exception failure){
        String code=failure.getMessage();
        if(failure instanceof SecurityException)return "目录权限不可用，请重新选择可写目录。";
        if("EXPORT_VERIFY".equals(code))return "导出文件回读校验失败，请检查存储介质和可用空间。";
        if("EXPORT_STATE".equals(code))return "无法保存导出任务状态，请检查本机可用空间。";
        if("EXPORT_CANCELLED".equals(code))return "任务已取消或官方数据访问已关闭。";
        if("OFFICIAL_ACCESS_DISABLED".equals(code))return "请先在高级设置开启“允许读取官方 App 数据”。";
        if("EXPORT_PRIVACY".equals(code))return "凭据清理未通过，未发布健康数据库。";
        if("HISTORY_COUNT_MISMATCH".equals(code))return "数据库记录数核对失败，未发布完整备份。";
        if(code!=null&&code.startsWith("EXPORT_"))return "无法完成目录读写或临时文件处理，请检查权限和存储空间。";
        return OfficialSettingsClient.errorMessage(failure);
    }
    private final class Folder implements HealthExportFiles.Destination {
        final ContentResolver resolver=context.getContentResolver();final Uri directory;final String name;
        final Map<String,Uri> created=new LinkedHashMap<>();final CancellationSignal signal=new CancellationSignal();
        volatile ParcelFileDescriptor active;
        Folder(Uri tree,String name)throws Exception {
            Uri parent=DocumentsContract.buildDocumentUriUsingTree(tree,DocumentsContract.getTreeDocumentId(tree));
            directory=DocumentsContract.createDocument(resolver,parent,DocumentsContract.Document.MIME_TYPE_DIR,name);
            if(directory==null)throw new IOException("EXPORT_DIRECTORY");this.name=name;
        }
        @Override public OutputStream create(String name)throws Exception {
            Uri uri=DocumentsContract.createDocument(resolver,directory,name.endsWith(".db")?"application/vnd.sqlite3":name.endsWith(".json")?"application/json":"text/plain",name);
            if(uri==null)throw new IOException("EXPORT_FILE");created.put(name,uri);
            ParcelFileDescriptor file=resolver.openFileDescriptor(uri,"w",signal);if(file==null)throw new IOException("EXPORT_FILE");active=file;return new ParcelFileDescriptor.AutoCloseOutputStream(file);
        }
        @Override public InputStream read(String name)throws Exception {
            ParcelFileDescriptor file=resolver.openFileDescriptor(created.get(name),"r",signal);if(file==null)throw new IOException("EXPORT_FILE");active=file;return new ParcelFileDescriptor.AutoCloseInputStream(file);
        }
        void cancel(){signal.cancel();ParcelFileDescriptor file=active;if(file!=null)try{file.close();}catch(IOException ignored){}}
        boolean discard(){
            boolean removed=true;List<Uri> uris=new ArrayList<>(created.values());Collections.reverse(uris);
            for(Uri uri:uris)try{if(!DocumentsContract.deleteDocument(resolver,uri))removed=false;}catch(Exception failure){removed=false;}
            try{
                Uri children=DocumentsContract.buildChildDocumentsUriUsingTree(directory,DocumentsContract.getDocumentId(directory));
                try(Cursor rows=resolver.query(children,new String[]{DocumentsContract.Document.COLUMN_DOCUMENT_ID},null,null,null)){
                    if(rows==null||rows.moveToFirst())return false;
                }
                if(!DocumentsContract.deleteDocument(resolver,directory))removed=false;
            }catch(Exception failure){removed=false;}return removed;
        }
    }
}
