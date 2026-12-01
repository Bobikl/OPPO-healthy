package com.example.opponotificationrelay;

import android.content.Context;
import java.util.*;
import java.util.concurrent.*;

/** Common bounded readiness / response wait; each caller supplies its identity guard and command. */
final class HealthChannelReader {
    interface Guard {void check(long deadline)throws Exception;}
    interface Send {boolean request(OafHealthChannel.SleepReply reply);}
    static final class Result {
        final boolean accepted;final byte[] bytes;final String detail;final Map<HealthSetting,Integer> goals;
        Result(boolean accepted,byte[] bytes,String detail,Map<HealthSetting,Integer> goals){this.accepted=accepted;this.bytes=bytes;this.detail=detail;this.goals=Collections.unmodifiableMap(goals);}
    }
    static Result read(Context c,long deadline,Guard guard,Send send)throws Exception {
        RfcommWearTransport transport=RfcommWearTransport.getInstance(c);CountDownLatch done=new CountDownLatch(1);
        boolean[] accepted={false};byte[][] body={null};String[] detail={""};boolean queued=false;long generation=-1;
        Map<HealthSetting,Integer> goals=new EnumMap<>(HealthSetting.class);
        try{
            while(!queued){
                guard.check(deadline);OafHealthChannel.Snapshot state=transport.healthSettings();
                if(!state.connected&&!state.busy)transport.requestHealthSettings();
                else if(state.connected&&!state.busy){
                    generation=transport.healthConnection();goals.clear();goals.putAll(state.values);
                    queued=send.request((ok,value,message)->{accepted[0]=ok;body[0]=value;detail[0]=message;done.countDown();});
                }
                if(!queued)Thread.sleep(100);
            }
            while(!done.await(100,TimeUnit.MILLISECONDS))guard.check(deadline);
            guard.check(deadline);
            return new Result(accepted[0]&&body[0]!=null&&generation>=0&&generation==transport.healthConnection(),body[0],detail[0],goals);
        }catch(InterruptedException interrupted){Thread.currentThread().interrupt();throw interrupted;}
    }
}
