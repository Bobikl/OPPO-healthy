package com.example.opponotificationrelay;

import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import org.json.*;
import java.io.*;
import java.util.*;
import java.util.function.BooleanSupplier;

/** Redacts authentication material only in the export's private snapshot. */
final class HealthExportSnapshot {
    static String redactSql(String table,String column){
        if((table.equals("DBAccountInfo")&&column.equals("token"))||
           (table.equals("DBDeviceInfo")&&column.equals("ble_secret_metadata")))
            return "UPDATE "+OfficialHistoryStore.q(table)+" SET "+OfficialHistoryStore.q(column)+"=''";
        return null;
    }
    static final String TABLES="SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name";
    static final String TRIGGERS="SELECT name,sql FROM sqlite_master WHERE type='trigger' AND tbl_name=? ORDER BY name";
    private static JSONObject counts(SQLiteDatabase db)throws Exception {
        JSONObject result=new JSONObject();try(Cursor rows=db.rawQuery(TABLES,null)){
            while(rows.moveToNext()){String table=rows.getString(0);result.put(table,OfficialHistoryStore.scalar(db,"SELECT count(*) FROM "+OfficialHistoryStore.q(table)));}
        }return result;
    }
    static void verify(JSONObject actual,JSONObject expected)throws Exception {
        if(actual.length()!=expected.length())throw new IOException("HISTORY_COUNT_MISMATCH");
        Iterator<String> names=expected.keys();while(names.hasNext()){String name=names.next();if(!actual.has(name)||actual.getLong(name)!=expected.getLong(name))throw new IOException("HISTORY_COUNT_MISMATCH");}
    }
    static JSONArray prepare(File file,JSONObject expected,BooleanSupplier active)throws Exception {
        HealthExportFiles.check(active);JSONArray redacted=new JSONArray();
        try(SQLiteDatabase db=SQLiteDatabase.openDatabase(file.getPath(),null,SQLiteDatabase.OPEN_READWRITE|SQLiteDatabase.NO_LOCALIZED_COLLATORS,failed->{throw new IllegalStateException("HISTORY_CORRUPT");})){
            db.disableWriteAheadLogging();OfficialHistoryStore.integrity(db);verify(counts(db),expected);
            try(Cursor pragma=db.rawQuery("PRAGMA secure_delete=ON",null)){if(!pragma.moveToFirst()||pragma.getInt(0)!=1)throw new IOException("EXPORT_PRIVACY");}
            db.beginTransaction();try{
                Iterator<String> tables=expected.keys();while(tables.hasNext()){
                    HealthExportFiles.check(active);String table=tables.next();List<String> commands=new ArrayList<>();
                    try(Cursor columns=db.rawQuery("PRAGMA table_info("+OfficialHistoryStore.q(table)+")",null)){
                        while(columns.moveToNext()){String column=columns.getString(1),sql=redactSql(table,column);if(sql!=null){commands.add(sql);redacted.put(table+"."+column);}}
                    }
                    if(commands.isEmpty())continue;
                    List<String> triggers=new ArrayList<>(),triggerNames=new ArrayList<>();
                    try(Cursor rows=db.rawQuery(TRIGGERS,new String[]{table})){
                        while(rows.moveToNext()){triggerNames.add(rows.getString(0));triggers.add(rows.getString(1));}
                    }
                    for(String name:triggerNames)db.execSQL("DROP TRIGGER "+OfficialHistoryStore.q(name));
                    for(String sql:commands)db.execSQL(sql);
                    for(String sql:triggers)db.execSQL(sql);
                }
                verify(counts(db),expected);db.setTransactionSuccessful();
            }finally{db.endTransaction();}
            HealthExportFiles.check(active);db.execSQL("VACUUM");OfficialHistoryStore.integrity(db);verify(counts(db),expected);
        }
        HealthExportFiles.check(active);return redacted;
    }
}
