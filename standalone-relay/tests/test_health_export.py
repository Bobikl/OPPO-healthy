"""Production export IO/SQLite logic with synthetic files; no phone or private data."""
from pathlib import Path
from contextlib import closing
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_environment import android_jar, java_bin, json_jar

BRIDGE = r'''
import json, sqlite3, sys
db=sqlite3.connect(sys.argv[1], isolation_level=None)
for line in sys.stdin:
 try:
  request=json.loads(line); op=request['op']; sql=request.get('sql','')
  if 'fault-update' in sys.argv[1] and sql.startswith('UPDATE "DBDeviceInfo"'): raise sqlite3.OperationalError('INJECTED_UPDATE_FAILURE')
  if op=='close': db.close(); result={'rows':[]}
  else:
   cursor=db.execute(sql,request.get('bind',[])); result={'rows':cursor.fetchall() if cursor.description else []}
 except Exception as error: result={'error':str(error)}
 print(json.dumps(result,ensure_ascii=False),flush=True)
 if request['op']=='close': break
'''

STUBS = {
    "android/database/Cursor.java": r'''package android.database;
import org.json.*;
public final class Cursor implements AutoCloseable {
 final JSONArray rows;int index=-1;public Cursor(JSONArray r){rows=r;}
 public boolean moveToFirst(){index=0;return index<rows.length();}public boolean moveToNext(){return ++index<rows.length();}
 Object value(int c){return rows.getJSONArray(index).get(c);}public String getString(int c){Object v=value(c);return v==JSONObject.NULL?null:v.toString();}
 public int getInt(int c){return ((Number)value(c)).intValue();}public long getLong(int c){return ((Number)value(c)).longValue();}public void close(){}
}''',
    "android/database/sqlite/SQLiteDatabase.java": r'''package android.database.sqlite;
import android.database.*;import java.io.*;import java.nio.charset.StandardCharsets;import java.util.concurrent.TimeUnit;import org.json.*;
public final class SQLiteDatabase implements AutoCloseable {
 public static final int OPEN_READWRITE=0,NO_LOCALIZED_COLLATORS=16;
 final Process child;final BufferedReader input;final PrintWriter output;boolean successful;
 SQLiteDatabase(String path){try{child=new ProcessBuilder(System.getenv("PYTHON_EXE"),"-X","utf8","-B",System.getProperty("sqlite.bridge"),path).redirectError(ProcessBuilder.Redirect.INHERIT).start();input=new BufferedReader(new InputStreamReader(child.getInputStream(),StandardCharsets.UTF_8));output=new PrintWriter(new OutputStreamWriter(child.getOutputStream(),StandardCharsets.UTF_8),true);}catch(Exception e){throw new IllegalStateException(e);}}
 public static SQLiteDatabase openDatabase(String path,Object factory,int flags,DatabaseErrorHandler handler){return new SQLiteDatabase(path);}
 JSONObject call(String op,String sql,Object[] bind){try{JSONObject r=new JSONObject().put("op",op).put("sql",sql);if(bind!=null)r.put("bind",new JSONArray(bind));output.println(r);JSONObject answer=new JSONObject(input.readLine());if(answer.has("error"))throw new IllegalStateException(answer.getString("error"));return answer;}catch(Exception e){throw new IllegalStateException(e);}}
 public Cursor rawQuery(String sql,String[] bind){return new Cursor(call("query",sql,bind).getJSONArray("rows"));}
 public void execSQL(String sql){call("exec",sql,null);}public void disableWriteAheadLogging(){call("exec","PRAGMA journal_mode=DELETE",null);}
 public void beginTransaction(){successful=false;execSQL("BEGIN");}public void setTransactionSuccessful(){successful=true;}public void endTransaction(){execSQL(successful?"COMMIT":"ROLLBACK");}
 public void close(){try{call("close","",null);output.close();input.close();if(!child.waitFor(5,TimeUnit.SECONDS)||child.exitValue()!=0)throw new IllegalStateException("BRIDGE_EXIT");}catch(Exception e){child.destroyForcibly();throw new IllegalStateException(e);}}
}''',
    "com/example/opponotificationrelay/OfficialSettingsClient.java": '''package com.example.opponotificationrelay;
final class OfficialSettingsClient {OfficialSettingsClient(android.content.Context c){}void cancel(){}void exportHistory(java.io.File f)throws Exception{}static String errorMessage(Exception e){return "fixture";}}
''',
    "com/example/opponotificationrelay/SyncCommit.java": '''package com.example.opponotificationrelay;
final class SyncCommit {static final Object LOCK=new Object();}
''',
    "com/example/opponotificationrelay/OfficialUiActivity.java": '''package com.example.opponotificationrelay;
public class OfficialUiActivity extends android.app.Activity {protected void onUiCreate(android.os.Bundle b){}protected void onUiResume(){}protected void onUiPause(){}protected void onUiDestroy(){}protected void onUiSaveInstanceState(android.os.Bundle b){}}
''',
    "com/example/opponotificationrelay/DeviceStyle.java": '''package com.example.opponotificationrelay;
final class DeviceStyle {static int dp(android.content.Context c,int n){return n;}static void styleTree(android.view.View v){}static android.widget.LinearLayout shell(android.app.Activity a,String s,android.view.View v){return null;}}
''',
}

# Platform fixtures for the application-owned task. SQLite still executes real SQL.
STUBS.update({
    "android/net/Uri.java": r'''package android.net;public final class Uri {
final String value;private Uri(String v){value=v;}public static Uri parse(String v){return new Uri(v);}public String toString(){return value;}public boolean equals(Object o){return o instanceof Uri&&value.equals(o.toString());}public int hashCode(){return value.hashCode();}}''',
    "android/os/CancellationSignal.java": '''package android.os;public final class CancellationSignal {public volatile boolean cancelled;public void cancel(){cancelled=true;}}''',
    "android/content/UriPermission.java": '''package android.content;import android.net.Uri;
public final class UriPermission {final Uri uri;final int flags;public UriPermission(Uri u,int f){uri=u;flags=f;}public Uri getUri(){return uri;}public boolean isReadPermission(){return (flags&1)!=0;}public boolean isWritePermission(){return (flags&2)!=0;}}''',
    "android/content/SharedPreferences.java": r'''package android.content;import java.util.*;
public final class SharedPreferences {
final Map<String,Object> values=new HashMap<>();public synchronized String getString(String n,String d){return (String)values.getOrDefault(n,d);}public synchronized int getInt(String n,int d){return (Integer)values.getOrDefault(n,d);}public synchronized boolean getBoolean(String n,boolean d){return (Boolean)values.getOrDefault(n,d);}public Editor edit(){return new Editor();}
public final class Editor {final Map<String,Object> changes=new HashMap<>();public Editor putString(String n,String v){changes.put(n,v);return this;}public Editor putInt(String n,int v){changes.put(n,v);return this;}public Editor putBoolean(String n,boolean v){changes.put(n,v);return this;}public Editor remove(String n){changes.put(n,null);return this;}public boolean commit(){synchronized(SharedPreferences.this){for(String n:changes.keySet()){Object v=changes.get(n);if(v==null)values.remove(n);else values.put(n,v);}return true;}}}
}''',
    "android/content/pm/PackageInfo.java": '''package android.content.pm;public final class PackageInfo {public String versionName="fixture-6.6.7";}''',
    "android/content/pm/PackageManager.java": '''package android.content.pm;public class PackageManager {public PackageInfo getPackageInfo(String p,int flags){return new PackageInfo();}}''',
    "android/content/Context.java": r'''package android.content;
import java.io.*;import java.util.*;
public class Context {
public File directory,template;public String mode="ok";public ContentResolver resolver;public volatile int reads;
final Map<String,SharedPreferences> stores=new HashMap<>();public Context(){}public Context(File f,File t,String m){directory=f;template=t;mode=m;resolver=new ContentResolver(this);}
public Context getApplicationContext(){return this;}public File getFilesDir(){return directory;}public synchronized SharedPreferences getSharedPreferences(String n,int flags){return stores.computeIfAbsent(n,k->new SharedPreferences());}public ContentResolver getContentResolver(){return resolver;}public android.content.pm.PackageManager getPackageManager(){return new android.content.pm.PackageManager();}
}''',
    "android/content/ContentResolver.java": r'''package android.content;
import android.net.Uri;import android.database.Cursor;import android.os.*;import java.io.*;import java.util.*;import org.json.*;
public final class ContentResolver {
public final Context context;final Map<Uri,Integer> grants=new HashMap<>();public final List<String> creations=new ArrayList<>();
ContentResolver(Context c){context=c;}public synchronized List<UriPermission> getPersistedUriPermissions(){List<UriPermission> r=new ArrayList<>();for(Uri u:grants.keySet())r.add(new UriPermission(u,grants.get(u)));return r;}
public synchronized void takePersistableUriPermission(Uri u,int f){if(context.mode.equals("denied"))throw new SecurityException("fixture denied");grants.put(u,grants.getOrDefault(u,0)|f);}public synchronized void releasePersistableUriPermission(Uri u,int f){int value=grants.getOrDefault(u,0)&~f;if(value==0)grants.remove(u);else grants.put(u,value);}
public ParcelFileDescriptor openFileDescriptor(Uri u,String mode,CancellationSignal signal)throws IOException {if(signal.cancelled)throw new IOException("cancelled");return new ParcelFileDescriptor(new File(u.toString()),context.mode);}
public Cursor query(Uri u,String[] p,String s,String[] a,String sort){JSONArray rows=new JSONArray();File[] files=new File(u.toString()).listFiles();if(files!=null)for(File f:files)rows.put(new JSONArray().put(f.getName()));return new Cursor(rows);}
public Uri create(Uri parent,String mime,String name)throws IOException {File f=new File(parent.toString(),name);if(mime.equals("directory")){if(!f.mkdir())throw new IOException("mkdir");}else if(!f.createNewFile())throw new IOException("exists");creations.add(name);return Uri.parse(f.getPath());}
public boolean delete(Uri uri){if(context.mode.equals("rollback-denied"))throw new SecurityException("fixture denied");return new File(uri.toString()).delete();}
}''',
    "android/provider/DocumentsContract.java": r'''package android.provider;import android.net.Uri;import android.content.ContentResolver;import java.io.*;
public final class DocumentsContract {
public static final class Document {public static final String MIME_TYPE_DIR="directory",COLUMN_DOCUMENT_ID="id";}
public static String getTreeDocumentId(Uri u){return u.toString();}public static String getDocumentId(Uri u){return u.toString();}public static Uri buildDocumentUriUsingTree(Uri u,String id){return Uri.parse(id);}public static Uri buildChildDocumentsUriUsingTree(Uri u,String id){return Uri.parse(id);}public static Uri createDocument(ContentResolver r,Uri p,String m,String n)throws IOException{return r.create(p,m,n);}public static boolean deleteDocument(ContentResolver r,Uri u){return r.delete(u);}
}''',
    "android/os/ParcelFileDescriptor.java": r'''package android.os;import java.io.*;
public final class ParcelFileDescriptor implements Closeable {
final File file;final String fault;volatile Closeable stream;public ParcelFileDescriptor(File f,String s){file=f;fault=s;}public void close()throws IOException{Closeable c=stream;if(c!=null)c.close();}
public static final class AutoCloseOutputStream extends OutputStream {
final ParcelFileDescriptor p;final FileOutputStream out;public AutoCloseOutputStream(ParcelFileDescriptor p)throws IOException{this.p=p;out=new FileOutputStream(p.file);p.stream=out;}public void write(int b)throws IOException{write(new byte[]{(byte)b},0,1);}public void write(byte[] b,int o,int n)throws IOException{if(p.fault.equals("write")||p.fault.equals("rollback-denied"))throw new IOException("fixture write failure");out.write(b,o,n);}public void flush()throws IOException{out.flush();}public void close()throws IOException{out.close();}}
public static final class AutoCloseInputStream extends InputStream {
final ParcelFileDescriptor p;final FileInputStream in;boolean first=true;public AutoCloseInputStream(ParcelFileDescriptor p)throws IOException{this.p=p;in=new FileInputStream(p.file);p.stream=in;}public int read()throws IOException{byte[] b=new byte[1];int n=read(b,0,1);return n==-1?-1:b[0]&255;}public int read(byte[] b,int o,int n)throws IOException{int count=in.read(b,o,n);if(first&&count>0&&p.fault.equals("corrupt")&&p.file.getName().endsWith(".db")){b[o]^=1;first=false;}return count;}public void close()throws IOException{in.close();}}
}''',
    "com/example/opponotificationrelay/OfficialSettingsClient.java": r'''package com.example.opponotificationrelay;
import java.io.*;import java.nio.file.*;
final class OfficialSettingsClient {final android.content.Context context;OfficialSettingsClient(android.content.Context c){context=c;}void cancel(){}
void exportHistory(File stage)throws Exception{context.reads++;if(context.mode.equals("cancel")){Thread.sleep(15000);throw new IOException("CANCEL_NOT_REQUESTED");}File dbs=new File(stage,"databases");if(!dbs.mkdir())throw new IOException("fixture");for(String name:new String[]{"database.db","bak_database.db"})Files.copy(new File(context.template,name).toPath(),new File(dbs,name).toPath());Files.copy(new File(context.template,"manifest.json").toPath(),new File(stage,"manifest.json").toPath());if(context.mode.equals("revoke-read"))context.getSharedPreferences("official_history",0).edit().putBoolean("allow_official",false).commit();}
static String errorMessage(Exception e){return "fixture platform failure";}}
''',
})

FLOW_RUNNER = r'''package com.example.opponotificationrelay;
import android.content.*;import android.net.Uri;import java.io.*;import java.nio.file.*;import java.util.*;import org.json.*;
public final class ExportFlowCheck {
 public static void main(String[] a)throws Exception {
  File root=new File(a[1]);root.mkdirs();File parent=new File(a[3]);parent.mkdirs();Files.write(new File(parent,"existing.txt").toPath(),new byte[]{1,2,3});
  Context c=new Context(root,new File(a[2]),a[0]);Uri tree=Uri.parse(parent.getPath());
  File history=new File(root,"official-history");history.mkdirs();String prior="stage-"+UUID.randomUUID();File saved=new File(history,prior);saved.mkdir();Files.write(new File(saved,"keep.txt").toPath(),new byte[]{8});c.getSharedPreferences("official_history",0).edit().putString("current",prior).commit();
  if(a[0].equals("existing-permission"))c.resolver.takePersistableUriPermission(tree,1);
  File interrupted=null;
  if(a[0].equals("recover")){String name="stage-"+UUID.randomUUID();interrupted=new File(history,name);interrupted.mkdir();Files.write(new File(interrupted,"private.txt").toPath(),new byte[]{9});c.getSharedPreferences("health_export",0).edit().putBoolean("in_progress",true).putString("stage",name).commit();}
  OfficialHealthExport job=OfficialHealthExport.get(c);boolean duplicate=false;
  if(!a[0].equals("recover")){job.start(tree);duplicate=job.start(tree);if(a[0].equals("cancel")){long end=System.currentTimeMillis()+5000;while(c.reads==0&&System.currentTimeMillis()<end)Thread.sleep(5);job.cancel();}}
  long end=System.currentTimeMillis()+18000;while(job.state().running&&System.currentTimeMillis()<end)Thread.sleep(10);
  if(job.state().running)throw new AssertionError("JOB_TIMEOUT");
  File[] stages=history.listFiles();int leftovers=0;for(File f:stages)if(!f.equals(saved))leftovers++;
  int flags=0;for(UriPermission p:c.resolver.getPersistedUriPermissions())if(p.getUri().equals(tree)){if(p.isReadPermission())flags|=1;if(p.isWritePermission())flags|=2;}
  JSONObject r=new JSONObject().put("percent",job.state().percent).put("message",job.state().message).put("privateLeftovers",leftovers).put("historyPreserved",new File(saved,"keep.txt").isFile()).put("existingPreserved",new File(parent,"existing.txt").isFile()).put("grantFlags",flags).put("pending",c.getSharedPreferences("health_export",0).getBoolean("in_progress",false)).put("duplicateStarted",duplicate).put("creations",new JSONArray(c.resolver.creations));
  File[] folders=parent.listFiles(File::isDirectory);r.put("folders",folders.length);if(folders.length>0){r.put("folder",folders[0].getPath());r.put("manifestPresent",new File(folders[0],"manifest.json").exists());}System.out.println(r);
 }
}'''

RUNNER = r'''package com.example.opponotificationrelay;
import java.io.*;import java.nio.charset.StandardCharsets;import java.nio.file.*;import java.util.*;import java.util.concurrent.atomic.*;import org.json.*;
public final class ExportCheck {
 static final class Sink implements HealthExportFiles.Destination {
  final Map<String,byte[]> files=new HashMap<>();String mode;AtomicBoolean active;boolean outputClosed,inputClosed;
  Sink(String m,AtomicBoolean a){mode=m;active=a;}
  public OutputStream create(String name)throws Exception{
   if(mode.equals("write-fail"))throw new IOException("WRITE_FAILURE");
   return new ByteArrayOutputStream(){public void write(byte[] b,int o,int n){super.write(b,o,n);if(mode.equals("cancel-mid-write"))active.set(false);}public void close()throws IOException{outputClosed=true;files.put(name,toByteArray());if(mode.equals("close-fail"))throw new IOException("CLOSE_FAILURE");}};
  }
  public InputStream read(String name){byte[] b=files.get(name).clone();if(mode.equals("corrupt"))b[0]^=1;if(mode.equals("truncate"))b=Arrays.copyOf(b,b.length-1);return new ByteArrayInputStream(b){public void close(){inputClosed=true;}};}
 }
 public static void main(String[] args)throws Exception {
  JSONObject result=new JSONObject();
  try{
   if(args[0].equals("snapshot")){
    JSONObject expected=new JSONObject(new String(Files.readAllBytes(Paths.get(args[2])),StandardCharsets.UTF_8));AtomicInteger checks=new AtomicInteger();
    JSONArray redacted=HealthExportSnapshot.prepare(new File(args[1]),expected,()->!args[3].equals("cancel")||checks.incrementAndGet()<3);
    result.put("redacted",redacted);
   }else{
    AtomicBoolean active=new AtomicBoolean(!args[1].equals("cancel-before"));Sink sink=new Sink(args[1],active);
    JSONObject file=args[0].equals("copy")?HealthExportFiles.copy(new File(args[2]),"database.db",sink,active::get):HealthExportFiles.text("README.txt","健康数据：请妥善保管\n",sink,active::get);
    result.put("file",file).put("outputClosed",sink.outputClosed).put("inputClosed",sink.inputClosed);
   }
   result.put("status","ok");
  }catch(Exception failure){StringBuilder message=new StringBuilder();for(Throwable f=failure;f!=null;f=f.getCause())message.append(f.getMessage()).append(' ');result.put("status","error").put("error",message.toString());}
  System.out.println(result);
 }
}'''


class HealthExportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory(prefix="health-export-tests-")
        cls.addClassCleanup(cls.work.cleanup)
        cls.folder = Path(cls.work.name)
        cls.java = java_bin()
        cls.classes = cls.folder / "classes"
        cls.classes.mkdir()
        cls.bridge = cls.folder / "sqlite_bridge.py"
        cls.bridge.write_text(BRIDGE, encoding="utf-8")
        production = ROOT / "app/src/main/java/com/example/opponotificationrelay"
        # Keep shared SQL helpers from their production owner, rather than duplicating them.
        owner = (production / "OfficialHistoryStore.java").read_text(encoding="utf-8")
        shared = [line for line in owner.splitlines()
                  if line.strip().startswith(("private static SharedPreferences prefs(", "static boolean allowed(",
                      "static void requireAllowed(", "static File root(", "static File current(", "static JSONObject json(",
                      "static void remove(", "static String q(", "static long scalar(", "static void integrity("))]
        if len(shared) != 10:
            raise RuntimeError("Production history helpers not found")
        store = """package com.example.opponotificationrelay;
import android.content.*;import android.database.*;import android.database.sqlite.*;import java.io.*;import java.nio.file.*;import java.nio.charset.StandardCharsets;import java.util.*;import org.json.*;
final class OfficialHistoryStore {
""" + "\n".join(shared) + "\n" + re.search(r"    static File createStage\(.*?\n    }", owner, re.S).group(0) + "\n}"
        sources = []
        for name, text in {**STUBS, "com/example/opponotificationrelay/OfficialHistoryStore.java": store,
                           "com/example/opponotificationrelay/ExportCheck.java": RUNNER,
                           "com/example/opponotificationrelay/ExportFlowCheck.java": FLOW_RUNNER}.items():
            path = cls.folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            sources.append(str(path))
        sources += [str(production / (name + ".java")) for name in
                    ("HealthExportFiles", "HealthExportSnapshot", "OfficialHealthExport", "HealthExportActivity")]
        cls.cp = os.pathsep.join(map(str, (cls.classes, json_jar(), android_jar())))
        subprocess.run([str(cls.java / "javac.exe"), "-J-Dfile.encoding=UTF-8", "-encoding", "UTF-8",
                        "-cp", cls.cp, "-d", str(cls.classes), *sources], check=True, timeout=45)

    def run_java(self, *args, main="ExportCheck"):
        env = {**os.environ, "PYTHON_EXE": sys.executable}
        result = subprocess.run([str(self.java / "java.exe"), "-Dfile.encoding=UTF-8", "-Dsqlite.bridge=" + str(self.bridge),
                                 "-cp", self.cp, "com.example.opponotificationrelay." + main, *map(str, args)],
                                capture_output=True, text=True, encoding="utf-8", env=env, check=True, timeout=25)
        return json.loads(result.stdout)

    def flow(self, mode):
        base = self.folder / ("flow-" + mode)
        template = base / "template"
        template.mkdir(parents=True)
        source, counts = self.fixture("flow-source-" + mode + ".db")
        for name in ("database.db", "bak_database.db"):
            (template / name).write_bytes(source.read_bytes())
        manifest = {"readAt": 123456, "tables": json.loads(counts.read_text(encoding="utf-8")),
                    "backupTables": json.loads(counts.read_text(encoding="utf-8"))}
        (template / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        original = hashlib.sha256(source.read_bytes()).hexdigest()
        result = self.run_java(mode, base / "private", template, base / "selected", main="ExportFlowCheck")
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), original)
        self.assertTrue(result["historyPreserved"] and result["existingPreserved"], result)
        self.assertEqual(result["privateLeftovers"], 0, result)
        self.assertFalse(result["pending"], result)
        self.assertFalse(result["duplicateStarted"], result)
        return result

    def fixture(self, name):
        path = self.folder / name
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
CREATE TABLE DBAccountInfo(id INTEGER PRIMARY KEY,token TEXT NOT NULL,ssoid TEXT);
CREATE TABLE DBDeviceInfo(id INTEGER PRIMARY KEY,ble_secret_metadata TEXT NOT NULL,mac TEXT);
CREATE TABLE readings(id INTEGER PRIMARY KEY,account TEXT,value REAL,body BLOB);
CREATE TABLE extra_metric(id INTEGER PRIMARY KEY,note TEXT);
CREATE TABLE audit(id INTEGER PRIMARY KEY,value TEXT);
CREATE TABLE room_master_table(id INTEGER PRIMARY KEY,identity_hash TEXT);
INSERT INTO DBAccountInfo VALUES(1,'TOKEN_FIXTURE_NEVER_EXPORT_59271','fixture-account');
INSERT INTO DBDeviceInfo VALUES(1,'BLE_SECRET_FIXTURE_NEVER_EXPORT_85127','fixture-device');
INSERT INTO readings VALUES(1,'fixture-account',NULL,X'0001FF'),(2,'fixture-account',0,X''),(3,'other-fixture-account',16.75,X'10AA');
INSERT INTO extra_metric VALUES(1,'未知健康字段保留');
INSERT INTO room_master_table VALUES(42,'fixture-schema');
CREATE TRIGGER account_update AFTER UPDATE ON DBAccountInfo BEGIN UPDATE readings SET value=-999;INSERT INTO audit(value) VALUES('unexpected');END;
""")
        expected = self.counts(path)
        metadata = path.with_suffix(".counts.json")
        metadata.write_text(json.dumps(expected), encoding="utf-8")
        return path, metadata

    def counts(self, path):
        with closing(sqlite3.connect(path)) as db:
            names = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            return {n: db.execute('SELECT count(*) FROM "' + n.replace('"', '""') + '"').fetchone()[0] for n in names}

    def test_snapshot_preserves_health_schema_counts_and_clears_credentials(self):
        path, meta = self.fixture("success.db")
        with closing(sqlite3.connect(path)) as db:
            original = db.execute("SELECT * FROM readings ORDER BY id").fetchall()
            schema = db.execute("SELECT type,name,sql FROM sqlite_master ORDER BY type,name").fetchall()
        result = self.run_java("snapshot", path, meta, "active")
        self.assertEqual(result["status"], "ok", result)
        self.assertEqual(set(result["redacted"]), {"DBAccountInfo.token", "DBDeviceInfo.ble_secret_metadata"})
        self.assertEqual(self.counts(path), json.loads(meta.read_text(encoding="utf-8")))
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("SELECT * FROM readings ORDER BY id").fetchall(), original)
            self.assertEqual(db.execute("SELECT type,name,sql FROM sqlite_master ORDER BY type,name").fetchall(), schema)
            self.assertEqual(db.execute("SELECT token,ssoid FROM DBAccountInfo").fetchone(), ("", "fixture-account"))
            self.assertEqual(db.execute("SELECT ble_secret_metadata,mac FROM DBDeviceInfo").fetchone(), ("", "fixture-device"))
            self.assertEqual(db.execute("SELECT note FROM extra_metric").fetchone()[0], "未知健康字段保留")
        raw = path.read_bytes()
        self.assertNotIn(b"TOKEN_FIXTURE_NEVER_EXPORT_59271", raw)
        self.assertNotIn(b"BLE_SECRET_FIXTURE_NEVER_EXPORT_85127", raw)

    def test_snapshot_failure_and_cancellation_roll_back(self):
        for name, mode, message in (("fault-update.db", "active", "INJECTED_UPDATE_FAILURE"),
                                     ("cancel.db", "cancel", "EXPORT_CANCELLED")):
            with self.subTest(name=name):
                path, meta = self.fixture(name)
                result = self.run_java("snapshot", path, meta, mode)
                self.assertEqual(result["status"], "error", result)
                self.assertIn(message, result["error"])
                with closing(sqlite3.connect(path)) as db:
                    self.assertEqual(db.execute("SELECT token FROM DBAccountInfo").fetchone()[0], "TOKEN_FIXTURE_NEVER_EXPORT_59271")
                    self.assertIsNotNone(db.execute("SELECT sql FROM sqlite_master WHERE name='account_update'").fetchone())
                    self.assertEqual(db.execute("SELECT count(*) FROM audit").fetchone()[0], 0)

    def test_count_mismatch_is_rejected_before_redaction(self):
        path, meta = self.fixture("mismatch.db")
        expected = json.loads(meta.read_text(encoding="utf-8"))
        expected["readings"] += 1
        meta.write_text(json.dumps(expected), encoding="utf-8")
        result = self.run_java("snapshot", path, meta, "active")
        self.assertEqual(result["status"], "error")
        self.assertIn("HISTORY_COUNT_MISMATCH", result["error"])

    def test_utf8_document_and_real_file_copy_are_verified(self):
        text = self.run_java("text", "ok")
        self.assertEqual(text["status"], "ok", text)
        self.assertTrue(text["outputClosed"] and text["inputClosed"])
        self.assertEqual(text["file"]["sha256"], hashlib.sha256("健康数据：请妥善保管\n".encode("utf-8")).hexdigest())
        file = self.folder / "stream.db"
        file.write_bytes(bytes(range(256)) * 1000)
        copied = self.run_java("copy", "ok", file)
        self.assertEqual(copied["status"], "ok", copied)
        self.assertEqual(copied["file"]["bytes"], file.stat().st_size)
        self.assertEqual(copied["file"]["sha256"], hashlib.sha256(file.read_bytes()).hexdigest())

    def test_missing_expected_table_and_corrupt_database_are_rejected(self):
        path, meta = self.fixture("table-set.db")
        counts = json.loads(meta.read_text(encoding="utf-8"))
        counts.pop("extra_metric")
        meta.write_text(json.dumps(counts), encoding="utf-8")
        result = self.run_java("snapshot", path, meta, "active")
        self.assertEqual(result["status"], "error")
        self.assertIn("HISTORY_COUNT_MISMATCH", result["error"])
        corrupt = self.folder / "corrupt.db"
        corrupt.write_bytes(b"not a SQLite database")
        self.assertEqual(self.run_java("snapshot", corrupt, meta, "active")["status"], "error")

    def test_io_failure_or_cancellation_never_returns_success(self):
        for mode in ("write-fail", "close-fail", "corrupt", "truncate", "cancel-before", "cancel-mid-write"):
            with self.subTest(mode=mode):
                result = self.run_java("text", mode)
                self.assertEqual(result["status"], "error", result)

    def test_whole_job_writes_completion_last_and_preserves_prior_permission(self):
        for mode in ("ok", "existing-permission"):
            with self.subTest(mode=mode):
                result = self.flow(mode)
                self.assertEqual(result["percent"], 100, result)
                self.assertEqual(result["creations"][-1], "manifest.json")
                self.assertEqual(result["grantFlags"], 1 if mode == "existing-permission" else 0)
                folder = Path(result["folder"])
                manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(manifest["status"], "complete")
                self.assertEqual(len(manifest["databases"]), 2)
                for db in manifest["databases"]:
                    file = folder / db["file"]
                    self.assertEqual(file.stat().st_size, db["bytes"])
                    raw = file.read_bytes()
                    self.assertEqual(hashlib.sha256(raw).hexdigest(), db["sha256"])
                    self.assertNotIn(b"TOKEN_FIXTURE_NEVER_EXPORT_59271", raw)
                    self.assertNotIn(b"BLE_SECRET_FIXTURE_NEVER_EXPORT_85127", raw)
                    with closing(sqlite3.connect(file)) as saved:
                        self.assertEqual(saved.execute("SELECT value FROM readings ORDER BY id").fetchall(), [(None,), (0.0,), (16.75,)])
                self.assertIn("未加密", (folder / "README.txt").read_text(encoding="utf-8"))

    def test_whole_job_failure_cancel_and_provider_cleanup_failure(self):
        for mode in ("write", "corrupt", "cancel", "rollback-denied", "denied", "revoke-read"):
            with self.subTest(mode=mode):
                result = self.flow(mode)
                self.assertEqual(result["percent"], 0, result)
                self.assertEqual(result["grantFlags"], 0)
                self.assertFalse(result.get("manifestPresent", False), result)
                if mode == "rollback-denied":
                    self.assertEqual(result["folders"], 1)
                    self.assertIn("手动检查", result["message"])
                else:
                    self.assertEqual(result["folders"], 0, result)

    def test_interrupted_job_recovers_only_its_own_private_stage(self):
        result = self.flow("recover")
        self.assertEqual(result["folders"], 0)
        self.assertIn("上次导出中断", result["message"])


if __name__ == "__main__":
    unittest.main()
