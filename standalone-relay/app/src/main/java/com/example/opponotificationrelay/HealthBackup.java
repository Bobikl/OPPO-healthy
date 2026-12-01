package com.example.opponotificationrelay;

import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.*;
import java.util.function.BooleanSupplier;
import org.json.*;

/** Restores only a verified official-local export into a new private history stage. */
final class HealthBackup {
    interface Source {InputStream read(String name)throws Exception;}
    private static byte[] manifest(Source source)throws Exception {
        try(InputStream in=source.read("manifest.json");ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] bytes=new byte[8192];int n;while((n=in.read(bytes))!=-1){if(out.size()+n>1024*1024)throw new IOException("RESTORE_MANIFEST_LIMIT");out.write(bytes,0,n);}return out.toByteArray();
        }
    }
    static String hash(File file)throws Exception {MessageDigest digest=MessageDigest.getInstance("SHA-256");try(InputStream in=new FileInputStream(file)){byte[] b=new byte[65536];int n;while((n=in.read(b))!=-1)digest.update(b,0,n);}return HealthExportFiles.hex(digest.digest());}
    private static void copy(Source source,JSONObject description,File file,BooleanSupplier active)throws Exception {
        long expected=description.getLong("bytes");String sha=description.getString("sha256");
        if(expected<=0||expected>2L*1024*1024*1024||!sha.matches("[a-f0-9]{64}"))throw new IOException("RESTORE_DESCRIPTOR");
        long count=0;try(InputStream in=source.read(description.getString("file"));FileOutputStream out=new FileOutputStream(file)){
            byte[] bytes=new byte[65536];int n;while((n=in.read(bytes))!=-1){HealthExportFiles.check(active);count+=n;if(count>expected)throw new IOException("RESTORE_SIZE");out.write(bytes,0,n);}out.getFD().sync();
        }
        if(count!=expected||!sha.equals(hash(file)))throw new IOException("RESTORE_CHECKSUM");
    }
    static JSONObject prepare(Source source,File stage,BooleanSupplier active)throws Exception {
        JSONObject exported=new JSONObject(new String(manifest(source),StandardCharsets.UTF_8));
        if(exported.getInt("schema")!=1||!"complete".equals(exported.getString("status"))||!"official_app_local".equals(exported.getString("scope"))||!"com.heytap.health".equals(exported.getString("sourcePackage"))||!"6.6.7_097c6ef_260803".equals(exported.getString("sourceVersion"))||exported.getBoolean("encrypted"))throw new IOException("RESTORE_MANIFEST");
        String id=exported.getString("exportId");UUID.fromString(id);JSONArray entries=exported.getJSONArray("databases");
        if(entries.length()!=2)throw new IOException("RESTORE_DATABASES");Map<String,JSONObject> files=new HashMap<>();long needed=16L*1024*1024;
        for(int i=0;i<entries.length();i++){JSONObject entry=entries.getJSONObject(i);String name=entry.getString("file");if(!Arrays.asList("database.db","bak_database.db").contains(name)||files.put(name,entry)!=null)throw new IOException("RESTORE_DATABASES");long size=entry.getLong("bytes");if(size<=0||size>2L*1024*1024*1024)throw new IOException("RESTORE_SIZE");needed=Math.addExact(needed,size);}
        if(stage.getUsableSpace()<needed)throw new IOException("HISTORY_SPACE");File databases=new File(stage,"databases");if(!databases.mkdir())throw new IOException("HISTORY_DIRECTORY");
        JSONObject meta=new JSONObject();for(String name:new String[]{"database.db","bak_database.db"}){
            JSONObject entry=files.get(name);File file=new File(databases,name);copy(source,entry,file,active);
            HealthExportSnapshot.prepare(file,entry.getJSONObject("tables"),active);
            meta.put(name.equals("database.db")?"tables":"backupTables",entry.getJSONObject("tables"));
        }
        String account;
        try(SQLiteDatabase db=OfficialHistoryStore.open(new File(databases,"database.db"));Cursor rows=db.rawQuery("SELECT DISTINCT ssoid FROM DBAccountInfo WHERE isLogin=1",null)){
            if(!rows.moveToFirst())throw new IOException("RESTORE_ACCOUNT_UNVERIFIED");account=rows.getString(0);
            if(account==null||account.isEmpty()||account.length()>8192||account.codePoints().anyMatch(Character::isISOControl)||rows.moveToNext())throw new IOException("RESTORE_ACCOUNT_UNVERIFIED");
        }
        String scope=HealthArchive.hash(("restore-local:"+id+":"+account).getBytes(StandardCharsets.UTF_8));
        meta.put("account",account).put("scope",scope).put("sleepScope",scope).put("source","local-backup").put("localRestore",true).put("exportId",id).put("readAt",exported.getLong("snapshotReadAt"));
        meta.put("databaseSha256",hash(new File(databases,"database.db"))).put("backupSha256",hash(new File(databases,"bak_database.db")));
        HealthExportFiles.check(active);try(FileOutputStream out=new FileOutputStream(new File(stage,"manifest.json"))){out.write(meta.toString().getBytes(StandardCharsets.UTF_8));out.getFD().sync();}return meta;
    }
}
