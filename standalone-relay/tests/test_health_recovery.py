"""Actual restore/deletion owners, synthetic SQLite and isolated Android lifecycle boundaries."""
from pathlib import Path
from contextlib import closing
import hashlib,json,os,subprocess,sys,tempfile,unittest,uuid
from test_health_export import STUBS as EXPORT_STUBS,BRIDGE,java_bin,json_jar,android_jar
ROOT=Path(__file__).resolve().parents[1]

RUNNER=r'''package com.example.opponotificationrelay;
import android.content.*;import java.io.*;import java.nio.file.*;import java.nio.charset.StandardCharsets;import org.json.*;
public final class RecoveryCheck {
static void check(boolean b,String m){if(!b)throw new AssertionError(m);}static void text(File f,String s)throws Exception{f.getParentFile().mkdirs();Files.write(f.toPath(),s.getBytes(StandardCharsets.UTF_8));}
public static void main(String[] args)throws Exception {
 Context c=new Context(new File(args[1]),null,"ok");c.directory.mkdirs();String mode=args[0];File exported=new File(args[2]);String old="stage-00000000-0000-0000-0000-000000000000";File previous=new File(OfficialHistoryStore.root(c),old);text(new File(previous,"manifest.json"),new JSONObject().put("account","fixture-account").toString());c.getSharedPreferences("official_history",0).edit().putString("current",old).commit();
 android.content.SharedPreferences state=c.getSharedPreferences("health_local_maintenance",0);
 if(mode.equals("backup")||mode.equals("reject")){
  File stage=new File(c.directory,"new-stage");stage.mkdirs();boolean ok=false;try{JSONObject meta=HealthBackup.prepare(name->new FileInputStream(new File(exported,name)),stage,()->true);check(meta.getBoolean("localRestore")&&meta.getString("account").equals("fixture-account"),"RESTORE_LOCAL_IDENTITY");ok=true;}catch(Exception e){if(mode.equals("backup"))throw e;}
  check(ok==mode.equals("backup"),"BACKUP_EXPECTATION");check(OfficialHistoryStore.current(c).equals(previous),"PREPARATION_NEVER_PUBLISHES");System.out.println(new JSONObject().put("status","passed").put("accepted",ok));return;
 }
 if(mode.equals("prepare-flow")){
  File archive=c.getDatabasePath("health-archive.db");archive.getParentFile().mkdirs();try(android.database.sqlite.SQLiteDatabase db=android.database.sqlite.SQLiteDatabase.openDatabase(archive.getPath(),null,0,null)){db.execSQL("CREATE TABLE records(value TEXT)");db.execSQL("INSERT INTO records VALUES('raw-watch-fixture')");db.execSQL("CREATE TABLE official_activity(value TEXT)");db.execSQL("INSERT INTO official_activity VALUES('old-derived')");db.execSQL("CREATE TABLE official_activity_scope(value TEXT)");db.execSQL("INSERT INTO official_activity_scope VALUES('old-scope')");}text(c.getDatabasePath("health-details.db"),"old-cache");
  HealthLocalData.prepare(c,android.net.Uri.parse(exported.getPath()));long until=System.nanoTime()+5_000_000_000L;while(HealthLocalData.restoring()&&System.nanoTime()<until)Thread.sleep(5);check(HealthLocalData.prepared(c),"APPLICATION_OWNED_PREPARE");check(!HealthLocalData.pending(c)&&OfficialHistoryStore.current(c).equals(previous),"PREPARE_HAS_NO_LIVE_EFFECT");HealthLocalData.queue(c,false);check(!c.getSharedPreferences("cloud_sync_v1",0).getBoolean("enabled",true)&&!OfficialHistoryStore.allowed(c),"SOURCES_DISABLED_BEFORE_RESTART");HealthLocalData.recover(c);check(!HealthLocalData.pending(c)&&HealthLocalData.localRestore(c)&&HealthLocalData.paused(c),"LOCAL_RESTORE_PUBLISHED");check(!OfficialHistoryStore.current(c).equals(previous)&&previous.exists(),"ORIGINAL_HISTORY_PRESERVED");try{HealthLocalData.requireSync(c);throw new AssertionError("RESTORED_UPLOAD_ALLOWED");}catch(IOException expected){}HealthLocalData.resume(c);check(!HealthLocalData.paused(c)&&HealthLocalData.localRestore(c),"COLLECTION_RESUME_DOES_NOT_ENABLE_RESTORE_UPLOAD");
  check(!c.getDatabasePath("health-details.db").exists(),"OLD_DETAIL_CACHE_REMOVED");try(android.database.sqlite.SQLiteDatabase db=android.database.sqlite.SQLiteDatabase.openDatabase(archive.getPath(),null,0,null)){check(OfficialHistoryStore.scalar(db,"SELECT count(*) FROM records")==1,"RAW_WATCH_ARCHIVE_PRESERVED");check(OfficialHistoryStore.scalar(db,"SELECT count(*) FROM official_activity")==0&&OfficialHistoryStore.scalar(db,"SELECT count(*) FROM official_activity_scope")==0,"OLD_DERIVED_ACTIVITY_CLEARED");}
 }else if(mode.equals("restore-corrupt")||mode.equals("restore-account")||mode.equals("restore-commit-fail")){
  File stage=new File(OfficialHistoryStore.root(c),"stage-11111111-1111-1111-1111-111111111111");stage.mkdirs();HealthBackup.prepare(name->new FileInputStream(new File(exported,name)),stage,()->true);state.edit().putString("ready",stage.getName()).putString("pending","restore").putBoolean("paused",true).commit();
  if(mode.equals("restore-corrupt"))text(new File(stage,"databases/database.db"),"corrupt");else if(mode.equals("restore-account"))HealthAccountStore.reject=true;else state.fail=true;
  HealthLocalData.recover(c);check(HealthLocalData.pending(c)&&HealthLocalData.status(c).contains("尚未完成"),"FAILURE_VISIBLE_AND_DURABLE");
  if(mode.equals("restore-commit-fail")){check(OfficialHistoryStore.current(c).equals(stage)&&!HealthLocalData.canCancelRestore(c),"PUBLISHED_RESTORE_REQUIRES_COMPLETION");try{HealthLocalData.cancelRestore(c);throw new AssertionError("PUBLISHED_RESTORE_CANCELLED");}catch(IOException expected){}state.fail=false;HealthLocalData.recover(c);check(!HealthLocalData.pending(c)&&HealthLocalData.localRestore(c),"INTERRUPTED_PUBLICATION_COMPLETES");}
  else {check(OfficialHistoryStore.current(c).equals(previous)&&HealthLocalData.canCancelRestore(c),"FAILED_RESTORE_PRESERVES_CURRENT");HealthLocalData.cancelRestore(c);check(!HealthLocalData.pending(c)&&OfficialHistoryStore.current(c).equals(previous)&&HealthLocalData.paused(c),"UNAPPLIED_RESTORE_CANCEL_UNBLOCKS_SETTINGS");HealthAccountStore.reject=false;HealthLocalData.discard(c);check(!HealthLocalData.prepared(c)&&previous.exists(),"DISCARD_NEVER_REMOVES_CURRENT");}
 }else if(mode.equals("delete")||mode.equals("delete-retry")){
  for(String db:new String[]{"health-archive.db","health-details.db","cloud-journal-v1.db","official-sync.db","snore-sessions.db","osa-inputs.db"})for(String suffix:new String[]{"","-wal","-shm","-journal"})text(new File(c.getDatabasePath(db)+suffix),"health fixture");
  for(String name:new String[]{"snore-recordings/a.wav","health-sync-probe/a.pb","keep-pairing.bin"})text(new File(c.getFilesDir(),name),"private fixture");
  text(new File(exported,"user-extra.txt"),"external backup");c.getSharedPreferences("relay",0).edit().putString("oaf_credentials","pairing fixture").commit();c.getSharedPreferences("health_account_state_v1",0).edit().putString("login","preserved").commit();c.getSharedPreferences("osa_local_results",0).edit().putString("fixture","result").commit();
  state.edit().putString("pending","delete").putBoolean("paused",true).commit();if(mode.equals("delete-retry"))c.getSharedPreferences("official_history",0).fail=true;
  HealthLocalData.recover(c);if(mode.equals("delete-retry")){check(HealthLocalData.pending(c)&&HealthLocalData.status(c).contains("尚未完成"),"PARTIAL_DELETE_RETRY_DURABLE");c.getSharedPreferences("official_history",0).fail=false;HealthLocalData.recover(c);}
  check(!HealthLocalData.pending(c)&&HealthLocalData.paused(c)&&!HealthLocalData.localRestore(c),"DELETION_COMPLETE_PAUSED");check(!OfficialHistoryStore.root(c).exists()&&!new File(c.getFilesDir(),"snore-recordings").exists(),"HEALTH_FILES_REMOVED");check(c.getDatabasePath("health-archive.db").getParentFile().list().length==0,"DATABASE_AND_JOURNAL_FILES_REMOVED");check(new File(c.getFilesDir(),"keep-pairing.bin").isFile()&&new File(exported,"user-extra.txt").isFile(),"PAIRING_AND_EXTERNAL_BACKUP_UNTOUCHED");check(c.getSharedPreferences("relay",0).getString("oaf_credentials","").equals("pairing fixture")&&c.getSharedPreferences("health_account_state_v1",0).getString("login","").equals("preserved"),"CONFIG_AND_LOGIN_PRESERVED");check(c.getSharedPreferences("osa_local_results",0).getString("fixture","").isEmpty(),"ANALYSIS_RESULTS_CLEARED");
 }else if(mode.equals("busy")){
  SnoreRecordingService.running=true;try{HealthLocalData.queue(c,true);throw new AssertionError("ACTIVE_RECORDING_DELETED");}catch(IOException expected){}check(!HealthLocalData.pending(c)&&previous.exists(),"BUSY_REFUSAL_HAS_NO_EFFECT");
 }else throw new AssertionError(mode);
 System.out.println(new JSONObject().put("status","passed"));
}}
'''

class HealthRecoveryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work=tempfile.TemporaryDirectory(prefix='health-recovery-tests-');cls.addClassCleanup(cls.work.cleanup);cls.folder=Path(cls.work.name);cls.classes=cls.folder/'classes';cls.classes.mkdir();cls.java=java_bin();cls.bridge=cls.folder/'bridge.py';cls.bridge.write_text(BRIDGE,encoding='utf-8')
        source=ROOT/'app/src/main/java/com/example/opponotificationrelay'
        stubs=dict(EXPORT_STUBS)
        for name in list(stubs):
            if name.startswith('com/example/'):del stubs[name]
        stubs['android/content/SharedPreferences.java']=stubs['android/content/SharedPreferences.java'].replace('final Map<String,Object> values','public boolean fail;final Map<String,Object> values').replace('final Map<String,Object> changes=new HashMap<>();','boolean clear;final Map<String,Object> changes=new HashMap<>();public Editor clear(){clear=true;return this;}').replace('synchronized(SharedPreferences.this){for','synchronized(SharedPreferences.this){if(fail)return false;if(clear)values.clear();for')
        stubs['android/content/Context.java']=stubs['android/content/Context.java'].replace('public File getFilesDir(){return directory;}','public File getFilesDir(){return directory;}public File getDatabasePath(String name){return new File(directory.getParentFile(),"databases/"+name);}')
        stubs['android/content/ContentResolver.java']=stubs['android/content/ContentResolver.java'].replace('public Cursor query(', 'public InputStream openInputStream(Uri uri)throws IOException{return new FileInputStream(new File(uri.toString()));}public Cursor query(').replace('new JSONArray().put(f.getName())','new JSONArray().put(f.getPath()).put(f.getName())')
        stubs['android/provider/DocumentsContract.java']=stubs['android/provider/DocumentsContract.java'].replace('COLUMN_DOCUMENT_ID="id"','COLUMN_DOCUMENT_ID="id",COLUMN_DISPLAY_NAME="name"')
        stubs['android/database/sqlite/SQLiteDatabase.java']=stubs['android/database/sqlite/SQLiteDatabase.java'].replace('OPEN_READWRITE=0,','OPEN_READWRITE=0,OPEN_READONLY=1,')
        owner=(source/'OfficialHistoryStore.java').read_text(encoding='utf-8')
        helpers=[line for line in owner.splitlines() if line.strip().startswith(('private static SharedPreferences prefs(', 'static boolean allowed(', 'static File root(', 'static File current(', 'static JSONObject json(', 'static void remove(', 'static String q(', 'static long scalar(', 'static void integrity(', 'static SQLiteDatabase open('))]
        assert len(helpers)==10
        stubs['com/example/opponotificationrelay/OfficialHistoryStore.java']='package com.example.opponotificationrelay;import android.content.*;import android.database.*;import android.database.sqlite.*;import java.io.*;import java.nio.file.*;import java.nio.charset.StandardCharsets;import java.util.*;import org.json.*;final class OfficialHistoryStore {static final Object LOCK=new Object();static void setAllowed(Context c,boolean allowed){c.getSharedPreferences("official_history",0).edit().putBoolean("allow_official",allowed).commit();}\n'+'\n'.join(helpers)+'\n}'
        hash_method=next(line for line in (source/'HealthArchive.java').read_text(encoding='utf-8').splitlines() if line.strip().startswith('static String hash('))
        stubs['com/example/opponotificationrelay/Fixtures.java']='''package com.example.opponotificationrelay;import android.content.*;import java.io.*;import java.security.*;import java.util.*;
final class SyncCommit {static final Object LOCK=new Object();}
final class HealthArchive {'''+hash_method+'''}
final class HealthAccountStore {static boolean reject;static void requireAccount(Context c,String account)throws IOException{if(reject)throw new IOException("ACCOUNT_HISTORY_MISMATCH");}}
final class CloudSyncState {static void change(Context c,String k,boolean v){c.getSharedPreferences("cloud_sync_v1",0).edit().putBoolean(k,v).commit();}}
final class HistoryImportUi {static boolean running(){return false;}}
final class SnoreRecordingService {static boolean running;static boolean isRunning(){return running;}}
final class OfficialHealthExport {static class State {boolean running;}static OfficialHealthExport get(Context c){return new OfficialHealthExport();}State state(){return new State();}}
'''
        stubs['com/example/opponotificationrelay/RecoveryCheck.java']=RUNNER
        files=[]
        for name,text in stubs.items():
            path=cls.folder/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text,encoding='utf-8');files.append(str(path))
        files += [str(source/(name+'.java')) for name in ('HealthBackup','HealthLocalData','HealthExportFiles','HealthExportSnapshot')]
        cls.cp=os.pathsep.join(map(str,(cls.classes,json_jar(),android_jar())))
        subprocess.run([str(cls.java/'javac.exe'),'-J-Dfile.encoding=UTF-8','-encoding','UTF-8','-cp',cls.cp,'-d',str(cls.classes),*files],check=True,timeout=40)

    def fixture(self,tag):
        base=self.folder/tag;base.mkdir();folder=base/'export';folder.mkdir();counts={'DBAccountInfo':1,'DBDeviceInfo':1,'measurements':3}
        for name in ('database.db','bak_database.db'):
            with closing(__import__('sqlite3').connect(folder/name)) as db:
                db.executescript("CREATE TABLE DBAccountInfo(ssoid TEXT,token TEXT,isLogin INTEGER);INSERT INTO DBAccountInfo VALUES('fixture-account','',1);CREATE TABLE DBDeviceInfo(ble_secret_metadata TEXT);INSERT INTO DBDeviceInfo VALUES('');CREATE TABLE measurements(id INTEGER PRIMARY KEY,value REAL,note TEXT);INSERT INTO measurements VALUES(1,NULL,'缺失'),(2,0,'零'),(3,36.5,'腕温');");db.commit()
        manifest={'schema':1,'status':'complete','scope':'official_app_local','sourcePackage':'com.heytap.health','sourceVersion':'6.6.7_097c6ef_260803','encrypted':False,'exportId':str(uuid.uuid4()),'snapshotReadAt':123456,'databases':[dict(file=n,bytes=(folder/n).stat().st_size,sha256=hashlib.sha256((folder/n).read_bytes()).hexdigest(),tables=counts) for n in ('database.db','bak_database.db')]}
        (folder/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False),encoding='utf-8');return base,folder,manifest

    def run_case(self,mode,base,folder):
        result=subprocess.run([str(self.java/'java.exe'),'-Dfile.encoding=UTF-8','-Dsqlite.bridge='+str(self.bridge),'-cp',self.cp,'com.example.opponotificationrelay.RecoveryCheck',mode,str(base/'private'),str(folder)],capture_output=True,text=True,encoding='utf-8',env={**os.environ,'PYTHON_EXE':sys.executable},timeout=15)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr);self.assertEqual(json.loads(result.stdout)['status'],'passed')

    def test_restore_and_local_delete(self):
        for mode in ('backup','prepare-flow','restore-corrupt','restore-account','restore-commit-fail','delete','delete-retry','busy'):
            with self.subTest(mode=mode):
                base,folder,_=self.fixture(mode);self.run_case(mode,base,folder)
                if mode=='backup':
                    with closing(__import__('sqlite3').connect(base/'private/new-stage/databases/database.db')) as db:self.assertEqual(db.execute('SELECT value,note FROM measurements ORDER BY id').fetchall(),[(None,'缺失'),(0.0,'零'),(36.5,'腕温')])

    def test_reject_bad_backup_before_publication(self):
        for fault in ('checksum','count','duplicate','traversal','incomplete','account','version'):
            with self.subTest(fault=fault):
                base,folder,manifest=self.fixture('bad-'+fault)
                if fault=='checksum':manifest['databases'][0]['sha256']='0'*64
                if fault=='count':manifest['databases'][0]['tables']['measurements']=4
                if fault=='duplicate':manifest['databases'][1]['file']='database.db'
                if fault=='traversal':manifest['databases'][0]['file']='../database.db'
                if fault=='incomplete':manifest['status']='writing'
                if fault=='version':manifest['sourceVersion']='future-unverified'
                if fault=='account':
                    with closing(__import__('sqlite3').connect(folder/'database.db')) as db:db.execute('UPDATE DBAccountInfo SET isLogin=0');db.commit()
                    manifest['databases'][0]['sha256']=hashlib.sha256((folder/'database.db').read_bytes()).hexdigest()
                (folder/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8');self.run_case('reject',base,folder)

if __name__=='__main__':unittest.main()
