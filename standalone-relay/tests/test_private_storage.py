"""Real AES-GCM with synthetic Android Keystore/AtomicFile boundaries."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_environment import java_bin,json_jar,android_jar

STUBS={
'android/content/SharedPreferences.java':r'''package android.content;import java.util.*;
public final class SharedPreferences {public boolean denyRemoves;final Map<String,Object> values=new HashMap<>();public synchronized String getString(String k,String d){return (String)values.getOrDefault(k,d);}public synchronized long getLong(String k,long d){return ((Number)values.getOrDefault(k,d)).longValue();}public synchronized boolean getBoolean(String k,boolean d){return (Boolean)values.getOrDefault(k,d);}public synchronized boolean contains(String k){return values.containsKey(k);}public Editor edit(){return new Editor();}
public final class Editor {final Map<String,Object> changes=new HashMap<>();public Editor putString(String k,String v){changes.put(k,v);return this;}public Editor putLong(String k,long v){changes.put(k,v);return this;}public Editor putBoolean(String k,boolean v){changes.put(k,v);return this;}public Editor remove(String k){changes.put(k,null);return this;}public boolean commit(){synchronized(SharedPreferences.this){if(denyRemoves&&changes.containsValue(null))return false;for(String k:changes.keySet()){Object v=changes.get(k);if(v==null)values.remove(k);else values.put(k,v);}return true;}}}}
''',
'android/content/Context.java':r'''package android.content;import java.io.*;import java.util.*;
public final class Context {public static final int MODE_PRIVATE=0;final File directory;final Map<String,SharedPreferences> prefs=new HashMap<>();public Context(File f){directory=f;f.mkdirs();}public Context getApplicationContext(){return this;}public File getNoBackupFilesDir(){return directory;}public synchronized SharedPreferences getSharedPreferences(String n,int mode){return prefs.computeIfAbsent(n,k->new SharedPreferences());}}
''',
'android/util/AtomicFile.java':r'''package android.util;import java.io.*;import java.nio.file.*;
public final class AtomicFile {public static boolean failWrites;final File base;public AtomicFile(File f){base=f;}public File getBaseFile(){return base;}public byte[] readFully()throws IOException{File backup=new File(base+".bak");if(backup.exists())Files.move(backup.toPath(),base.toPath(),StandardCopyOption.REPLACE_EXISTING);try(FileInputStream in=new FileInputStream(base)){return in.readAllBytes();}}
public FileOutputStream startWrite()throws IOException{base.getParentFile().mkdirs();return new FileOutputStream(base+".new"){public void write(int b)throws IOException{if(failWrites)throw new IOException("FIXTURE_WRITE");super.write(b);}public void write(byte[] b)throws IOException{if(failWrites)throw new IOException("FIXTURE_WRITE");super.write(b);}};}
public void finishWrite(FileOutputStream out)throws IOException{out.getFD().sync();out.close();Files.move(new File(base+".new").toPath(),base.toPath(),StandardCopyOption.REPLACE_EXISTING);}public void failWrite(FileOutputStream out){try{out.close();}catch(IOException e){}new File(base+".new").delete();}public void delete(){base.delete();new File(base+".new").delete();new File(base+".bak").delete();}}
''',
'android/util/Base64.java':'''package android.util;public final class Base64 {public static final int NO_WRAP=2;public static byte[] decode(String s,int flags){return java.util.Base64.getDecoder().decode(s);}}''',
'android/security/keystore/KeyProperties.java':'''package android.security.keystore;public final class KeyProperties {public static final String KEY_ALGORITHM_AES="AES",BLOCK_MODE_GCM="GCM",ENCRYPTION_PADDING_NONE="NoPadding";public static final int PURPOSE_ENCRYPT=1,PURPOSE_DECRYPT=2;}''',
'android/security/keystore/KeyGenParameterSpec.java':r'''package android.security.keystore;public final class KeyGenParameterSpec implements java.security.spec.AlgorithmParameterSpec {public final String alias;public final int bits;KeyGenParameterSpec(String a,int b){alias=a;bits=b;}public static final class Builder {String alias;int bits=256;public Builder(String a,int purpose){alias=a;}public Builder setBlockModes(String... m){return this;}public Builder setEncryptionPaddings(String... p){return this;}public Builder setKeySize(int b){bits=b;return this;}public KeyGenParameterSpec build(){return new KeyGenParameterSpec(alias,bits);}}}''',
'com/example/opponotificationrelay/Fixtures.java':'''package com.example.opponotificationrelay;
import android.content.Context;import java.io.*;import org.json.*;
final class FileLogger {static void w(String a,String b){}}
final class SyncCommit {static final Object LOCK=new Object();}
final class OfficialHistoryStore {static final Object LOCK=new Object();static File current(Context c){return null;}static JSONObject json(File f){return null;}}
final class CloudSyncEngine {static Runnable revoke(){return ()->{};}}
final class CloudSyncScheduler {static void schedule(Context c,boolean v){}static void cancelManual(Context c){}}
'''
}

PROVIDER=r'''package com.example.opponotificationrelay;
import java.security.*;import java.security.cert.Certificate;import java.security.spec.AlgorithmParameterSpec;import java.util.*;import java.io.*;import javax.crypto.*;import javax.crypto.spec.SecretKeySpec;import android.security.keystore.KeyGenParameterSpec;
public final class FixtureProvider extends Provider {
static final Map<String,SecretKey> keys=new HashMap<>();static int generated;static boolean deny;
public FixtureProvider(){super("AndroidKeyStore",1.0,"Synthetic platform boundary");put("KeyStore.AndroidKeyStore",Store.class.getName());put("KeyGenerator.AES",Generator.class.getName());}
public static final class Store extends KeyStoreSpi {
public Key engineGetKey(String a,char[] p)throws UnrecoverableKeyException{if(deny)throw new UnrecoverableKeyException("FIXTURE_KEY_UNAVAILABLE");return keys.get(a);}public boolean engineContainsAlias(String a){return keys.containsKey(a);}public void engineLoad(InputStream s,char[] p){}public void engineStore(OutputStream s,char[] p){}public Enumeration<String> engineAliases(){return Collections.enumeration(keys.keySet());}public int engineSize(){return keys.size();}public boolean engineIsKeyEntry(String a){return keys.containsKey(a);}public boolean engineIsCertificateEntry(String a){return false;}public Certificate[] engineGetCertificateChain(String a){return null;}public Certificate engineGetCertificate(String a){return null;}public Date engineGetCreationDate(String a){return new Date();}public String engineGetCertificateAlias(Certificate c){return null;}public void engineDeleteEntry(String a){keys.remove(a);}public void engineSetKeyEntry(String a,Key k,char[] p,Certificate[] c){throw new UnsupportedOperationException();}public void engineSetKeyEntry(String a,byte[] k,Certificate[] c){throw new UnsupportedOperationException();}public void engineSetCertificateEntry(String a,Certificate c){throw new UnsupportedOperationException();}}
public static final class Generator extends KeyGeneratorSpi {KeyGenParameterSpec spec;public void engineInit(SecureRandom r){}public void engineInit(int size,SecureRandom r){}public void engineInit(AlgorithmParameterSpec s,SecureRandom r){spec=(KeyGenParameterSpec)s;}public SecretKey engineGenerateKey(){byte[] bytes=new byte[spec.bits/8];new SecureRandom().nextBytes(bytes);SecretKey key=new SecretKeySpec(bytes,"AES");keys.put(spec.alias,key);generated++;return key;}}
}'''

RUNNER=r'''package com.example.opponotificationrelay;
import android.content.*;import android.util.AtomicFile;import java.io.*;import java.nio.file.*;import java.nio.charset.StandardCharsets;import java.security.*;import javax.crypto.*;import javax.crypto.spec.*;import org.json.*;
public final class PrivateStoreCheck {
static void check(boolean v,String m){if(!v)throw new AssertionError(m);}static JSONObject pairing(String mac)throws Exception{return new JSONObject().put("schema",2).put("uuidType",1).put("transport",2).put("mac",mac).put("ksc",java.util.Base64.getEncoder().encodeToString("fixture-ksc-1234".getBytes(StandardCharsets.UTF_8))).put("localDeviceId",java.util.Base64.getEncoder().encodeToString(new byte[]{1,2,3,4,5,6})).put("kscAlias",java.util.Base64.getEncoder().encodeToString(new byte[]{6,5,4,3,2,1})).put("source","synthetic");}
static File cipher(Context c){return new File(c.getNoBackupFilesDir(),"oaf-pairing-credentials.bin");}
static void same(JSONObject a,JSONObject b)throws Exception{for(String f:new String[]{"mac","ksc","kscAlias","localDeviceId","source"})check(a.getString(f).equals(b.getString(f)),"FIELD_"+f);}
public static void main(String[] args)throws Exception {
Security.addProvider(new FixtureProvider());Context c=new Context(new File(args[1]));SharedPreferences p=RelayConfig.getPrefs(c);JSONObject original=pairing("AA:BB:CC:DD:EE:01");p.edit().putString("target_mac",original.getString("mac")).commit();String mode=args[0];
if(mode.equals("migrate")||mode.equals("cleanup-fail")){
 p.edit().putString("oaf_credentials",original.toString()).putLong("credentials_verified_at",1234).commit();p.denyRemoves=mode.equals("cleanup-fail");same(original,PairingCredentialStore.load(c));check(cipher(c).isFile(),"CIPHER_PRESENT");check(p.contains("oaf_credentials")==mode.equals("cleanup-fail"),"LEGACY_CLEANUP");check(p.getLong("credentials_verified_at",0)==1234,"SAME_IDENTITY_VERIFIED");check(!new String(Files.readAllBytes(cipher(c).toPath()),StandardCharsets.ISO_8859_1).contains(original.getString("ksc")),"NO_PLAINTEXT");
 if(mode.equals("cleanup-fail")){long until=System.currentTimeMillis()+3000;String status="";while(System.currentTimeMillis()<until){status=PairingCredentialStore.status(c);if(status.contains("清理未完成"))break;Thread.sleep(20);}check(status.contains("清理未完成"),"CLEANUP_FAILURE_VISIBLE");p.denyRemoves=false;PairingCredentialStore.load(c);check(!p.contains("oaf_credentials"),"CLEANUP_RETRY");}
}else if(mode.equals("write-fail")){
 p.edit().putString("oaf_credentials",original.toString()).putLong("credentials_verified_at",1234).commit();AtomicFile.failWrites=true;try{PairingCredentialStore.load(c);throw new AssertionError("WRITE_ACCEPTED");}catch(IOException expected){}check(p.contains("oaf_credentials")&&!cipher(c).exists(),"FAILED_MIGRATION_PRESERVED");AtomicFile.failWrites=false;PairingCredentialStore.load(c);byte[] saved=Files.readAllBytes(cipher(c).toPath());p.edit().putLong("credentials_verified_at",1234).commit();AtomicFile.failWrites=true;try{PairingCredentialStore.save(c,original);throw new AssertionError("SAVE_ACCEPTED");}catch(IOException expected){}check(java.util.Arrays.equals(saved,Files.readAllBytes(cipher(c).toPath())),"OLD_CIPHER_PRESERVED");check(p.getLong("credentials_verified_at",0)==1234,"VERIFIED_RESTORED");
}else if(mode.equals("missing-key")||mode.equals("tamper")||mode.equals("key-unavailable")){
 PairingCredentialStore.save(c,original);p.edit().putString("oaf_credentials",original.toString()).commit();byte[] saved=Files.readAllBytes(cipher(c).toPath());int generated=FixtureProvider.generated;
 if(mode.equals("missing-key"))FixtureProvider.keys.clear();if(mode.equals("key-unavailable"))FixtureProvider.deny=true;if(mode.equals("tamper")){saved[saved.length-1]^=1;Files.write(cipher(c).toPath(),saved);}
 try{PairingCredentialStore.load(c);throw new AssertionError("BROKEN_CIPHER_FELL_BACK");}catch(Exception expected){}check(FixtureProvider.generated==generated,"NO_KEY_REPLACEMENT");check(java.util.Arrays.equals(saved,Files.readAllBytes(cipher(c).toPath()))&&p.contains("oaf_credentials"),"MATERIAL_PRESERVED");
}else if(mode.equals("target")){
 p.edit().putString("oaf_credentials",original.toString()).putString("target_mac","AA:BB:CC:DD:EE:02").commit();try{PairingCredentialStore.load(c);throw new AssertionError("OTHER_TARGET_MIGRATED");}catch(Exception expected){}check(!cipher(c).exists()&&p.contains("oaf_credentials"),"OTHER_TARGET_PRESERVED");
}else if(mode.equals("account-format")){
 String alias="health_account_session_v1";byte[] aad="oppo-relay/health-account/v1".getBytes(StandardCharsets.UTF_8);JSONObject value=new JSONObject().put("schema",1);for(String f:new String[]{"account","token","deviceId","appId","httpSecret","appVersion","versionName"})value.put(f,"fixture-"+f);value.put("wirePackage","com.heytap.health");AtomicFile f=new AtomicFile(new File(c.getNoBackupFilesDir(),"health-account-session.bin"));PrivateJsonFile.write(f,alias,aad,value);check(HealthAccountStore.load(c).getString("token").equals("fixture-token"),"OLD_SESSION_READER");byte[] bytes=f.readFully();Cipher old=Cipher.getInstance("AES/GCM/NoPadding");old.init(Cipher.DECRYPT_MODE,FixtureProvider.keys.get(alias),new GCMParameterSpec(128,java.util.Arrays.copyOfRange(bytes,1,13)));old.updateAAD(aad);check(new JSONObject(new String(old.doFinal(bytes,13,bytes.length-13),StandardCharsets.UTF_8)).getString("account").equals("fixture-account"),"OLD_ENVELOPE_COMPATIBLE");try{PrivateJsonFile.read(f,alias,"wrong".getBytes(StandardCharsets.UTF_8));throw new AssertionError("WRONG_AAD_ACCEPTED");}catch(AEADBadTagException expected){}Files.move(f.getBaseFile().toPath(),new File(f.getBaseFile()+".bak").toPath());check(HealthAccountStore.load(c)!=null,"ATOMIC_BACKUP_RECOVERED");
}else if(mode.equals("fresh-save")){
 p.edit().putString("oaf_credentials",original.toString()).putLong("credentials_verified_at",1234).commit();check(PairingCredentialStore.save(c,original),"CLEAN_SAVE");same(original,PairingCredentialStore.load(c));check(p.getLong("credentials_verified_at",0)==0,"NEW_IMPORT_REQUIRES_AUTH");byte[] first=Files.readAllBytes(cipher(c).toPath());PairingCredentialStore.save(c,original);check(!java.util.Arrays.equals(first,Files.readAllBytes(cipher(c).toPath())),"FRESH_GCM_IV");
}else throw new AssertionError("UNKNOWN_CASE");
System.out.println(new JSONObject().put("status","passed").put("case",mode));
}}
'''


class PrivateStorageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work=tempfile.TemporaryDirectory(prefix='private-storage-tests-')
        cls.addClassCleanup(cls.work.cleanup)
        cls.folder=Path(cls.work.name);cls.classes=cls.folder/'classes';cls.classes.mkdir()
        source=ROOT/'app/src/main/java/com/example/opponotificationrelay'
        config=(source/'RelayConfig.java').read_text(encoding='utf-8')
        helpers=[line for line in config.splitlines() if line.strip().startswith(('public static SharedPreferences getPrefs(', 'public static String getTargetMac(', 'public static byte[] field('))]
        if len(helpers)!=3:raise RuntimeError('Credential helpers not found')
        validate=re.search(r'    static void validate\(.*?\n    }',config,re.S).group(0)
        fixture='package com.example.opponotificationrelay;import android.content.*;import android.util.Base64;import org.json.*;final class RelayConfig {\n'+'\n'.join(helpers)+'\n'+validate+'\n}'
        sources=[]
        files={**STUBS,'com/example/opponotificationrelay/RelayConfig.java':fixture,
               'com/example/opponotificationrelay/FixtureProvider.java':PROVIDER,
               'com/example/opponotificationrelay/PrivateStoreCheck.java':RUNNER}
        for name,text in files.items():
            path=cls.folder/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text,encoding='utf-8');sources.append(str(path))
        sources += [str(source/(n+'.java')) for n in ('PrivateJsonFile','PairingCredentialStore','HealthAccountStore')]
        cls.java=java_bin();cls.cp=os.pathsep.join(map(str,(cls.classes,json_jar(),android_jar())))
        subprocess.run([str(cls.java/'javac.exe'),'-J-Dfile.encoding=UTF-8','-encoding','UTF-8','-cp',cls.cp,'-d',str(cls.classes),*sources],check=True,timeout=40)

    def test_migration_failure_boundaries_and_existing_session_format(self):
        for mode in ('migrate','fresh-save','cleanup-fail','write-fail','missing-key','tamper','key-unavailable','target','account-format'):
            with self.subTest(mode=mode):
                result=subprocess.run([str(self.java/'java.exe'),'-Dfile.encoding=UTF-8','-cp',self.cp,'com.example.opponotificationrelay.PrivateStoreCheck',mode,str(self.folder/mode)],capture_output=True,text=True,encoding='utf-8',check=True,timeout=12)
                self.assertEqual(json.loads(result.stdout)['status'],'passed')


if __name__=='__main__':unittest.main()
