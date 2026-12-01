package com.example.opponotificationrelay;
import android.content.Context;import android.database.Cursor;import java.time.*;import java.util.*;import java.io.IOException;
/** Reads independent watch rows, never imported official risk results. */
public final class OsaAnalysisRepository {
 private OsaAnalysisRepository(){}
 private static void checkScope(Context c,OsaAnalysisScope scope,java.util.function.BooleanSupplier cancel)throws IOException{scope.check(RelayConfig.getTargetMac(c),LocalDate.now(),ZoneId.systemDefault(),cancel.getAsBoolean());}
 private static void guard(Context c,String device,java.util.function.BooleanSupplier cancel,long until)throws IOException{if(cancel.getAsBoolean()||!device.equals(RelayConfig.getTargetMac(c)))throw new IOException("OSA_SYNC_CANCELLED");if(android.os.SystemClock.elapsedRealtime()>=until)throw new IOException("OSA_SYNC_DEADLINE");}
 public static void refresh(Context c,String device,LocalDate date,java.util.function.BooleanSupplier cancel)throws Exception {
  refresh(c,new OsaAnalysisScope(device,date,ZoneId.systemDefault()),cancel);
 }
 static void refresh(Context c,OsaAnalysisScope scope,java.util.function.BooleanSupplier cancelled)throws Exception {
  checkScope(c,scope,cancelled);String device=scope.device;
  java.util.function.BooleanSupplier cancel=()->cancelled.getAsBoolean()||!scope.current(RelayConfig.getTargetMac(c),LocalDate.now(),ZoneId.systemDefault(),false);
  long deadline=android.os.SystemClock.elapsedRealtime()+180000;int from=scope.from,to=(int)Math.min(System.currentTimeMillis()/1000,scope.to);
  for(HealthSyncProtocol.Kind kind:new HealthSyncProtocol.Kind[]{HealthSyncProtocol.Kind.SLEEP_STAGE,HealthSyncProtocol.Kind.OXYGEN}){
   int next=from;boolean complete=false;for(int page=0;page<48;page++){
    guard(c,device,cancel,deadline);HealthSyncProtocol.Request request=HealthSyncProtocol.range(kind,next,to);byte[] bytes=read(c,device,request,cancel,deadline);HealthSyncProtocol.Summary result=HealthSyncProtocol.parse(request,bytes);HealthArchive.get(c).save(device,request,bytes,Collections.emptyMap());
    if(!result.more){complete=true;break;}if(result.end<=next||result.end>=to)throw new IOException("OSA_INPUT_CURSOR");next=result.end;
   }if(!complete)throw new IOException("OSA_INPUT_PAGE_LIMIT");
  }
  List<OsaWatchProtocol.Samples> pages=new ArrayList<>();int next=from;boolean complete=false;for(int page=0;page<24;page++){
   OsaWatchProtocol.Request request=OsaWatchProtocol.sensor(next,to);OsaWatchProtocol.Samples result=OsaWatchProtocol.sensor(request,OsaWatchSync.read(c,device,request,cancel,deadline));pages.add(result);if(!result.more){complete=true;break;}if(result.end<=next||result.end>=to)throw new IOException("OSA_INPUT_CURSOR");next=result.end;
  }if(!complete)throw new IOException("OSA_INPUT_PAGE_LIMIT");guard(c,device,cancel,deadline);try(OsaInputStore store=new OsaInputStore(c)){store.commit(device,"sensor",from,to,pages);}
 }
 private static byte[] read(Context c,String device,HealthSyncProtocol.Request request,java.util.function.BooleanSupplier cancel,long deadline)throws Exception{
  RfcommWearTransport t=RfcommWearTransport.getInstance(c);long until=Math.min(deadline,android.os.SystemClock.elapsedRealtime()+30000);
  HealthChannelReader.Result result=HealthChannelReader.read(c,until,limit->guard(c,device,cancel,limit),reply->t.readHealthHistory(request,reply));if(!result.accepted)throw new IOException("OSA_INPUT_RESPONSE");return result.bytes;
 }
 public static OsaAnalysisInput load(Context context,String device,LocalDate date)throws Exception{
  return load(context,new OsaAnalysisScope(device,date,ZoneId.systemDefault()));
 }
 static OsaAnalysisInput load(Context context,OsaAnalysisScope scope)throws Exception{
  checkScope(context,scope,()->false);String device=scope.device;int from=scope.from,to=scope.to;
  TreeMap<Integer,Integer> sleep=new TreeMap<>(),oxygen=new TreeMap<>();String canonical=HealthArchive.device(device);
  try(Cursor c=HealthArchive.get(context).getReadableDatabase().rawQuery("SELECT kind,stamp,body FROM records WHERE device=? AND kind IN ('SLEEP_STAGE','OXYGEN') AND stamp>=? AND stamp<? ORDER BY stamp LIMIT 6001",new String[]{canonical,""+from,""+to})){
   int rows=0;while(c.moveToNext()){if(++rows>6000)throw new IOException("OSA_INPUT_LIMIT");int stamp=c.getInt(1);HealthProto.Node n=HealthProto.parse(c.getBlob(2));if(c.getString(0).equals("SLEEP_STAGE"))sleep.put(stamp,n.number(2,0));else{
    byte[] offsets=n.bytes(2),values=n.bytes(3);if(offsets==null||values==null||offsets.length!=values.length)throw new IOException("OSA_OXYGEN_SHAPE");
    for(int i=0;i<values.length;i++){int sec=(offsets[i]&255)>>>2,value=(values[i]&255)>>>3;if(sec>59)throw new IOException("OSA_OXYGEN_TIME");int packed=OsaAnalysisInput.packedSpo2(offsets[i]&255,values[i]&255);if(packed>0)oxygen.put(stamp+sec,packed);}
   }}
  }
  try(OsaInputStore store=new OsaInputStore(context)){OsaAnalysisInput result=OsaAnalysisInput.build(sleep,store.samples(device,"sensor",from,to),oxygen);checkScope(context,scope,()->false);return result;}
 }
}
