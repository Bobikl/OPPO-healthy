package com.example.opponotificationrelay;
import android.content.Context;import android.os.SystemClock;import java.io.*;import java.util.concurrent.*;import java.util.concurrent.atomic.*;
public final class HealthChannelReaderTest {
    static int checks;static void check(boolean value,String name){checks++;if(!value)throw new AssertionError(name);}
    static void guard(long deadline)throws Exception {if(SystemClock.elapsedRealtime()>=deadline)throw new IOException("TEST_DEADLINE");}
    static HealthChannelReader.Result read(HealthChannelReader.Send send)throws Exception{return HealthChannelReader.read(new Context(),SystemClock.elapsedRealtime()+2000,HealthChannelReaderTest::guard,send);}
    public static void main(String[] args)throws Exception {
        byte[] expected={1,2,3};RfcommWearTransport transport=RfcommWearTransport.instance;
        HealthChannelReader.Result result=read(reply->{reply.complete(true,expected,"");return true;});check(result.accepted&&result.bytes==expected&&result.goals.get(HealthSetting.STEP)==5000,"ACCEPTED_PAYLOAD_AND_SAME_READ_GOALS");
        try{result.goals.put(HealthSetting.STEP,1);throw new AssertionError("GOALS_MUTABLE");}catch(UnsupportedOperationException valid){check(true,"GOALS_FROZEN");}
        AtomicInteger attempts=new AtomicInteger();result=read(reply->{if(attempts.incrementAndGet()<3)return false;reply.complete(true,expected,"");return true;});check(result.accepted&&attempts.get()==3,"BUSY_SEND_RETRIES_WITHIN_BUDGET");
        RfcommWearTransport.notReady=true;result=read(reply->{reply.complete(true,expected,"");return true;});check(result.accepted&&RfcommWearTransport.refreshes==1,"READINESS_SHARED");
        result=read(reply->{reply.complete(true,expected,"");transport.generation++;return true;});check(!result.accepted,"RECONNECT_REJECTS_OLD_RESPONSE");
        result=read(reply->{reply.complete(false,expected,"REJECTED");return true;});check(!result.accepted&&result.detail.equals("REJECTED"),"FAILURE_DETAIL_PRESERVED");
        result=read(reply->{reply.complete(true,null,"");return true;});check(!result.accepted,"MISSING_BODY_REJECTED");
        AtomicInteger sends=new AtomicInteger();try{HealthChannelReader.read(new Context(),Long.MAX_VALUE,d->{throw new IOException("TEST_CANCEL");},reply->{sends.incrementAndGet();return true;});throw new AssertionError("CANCEL_SENT");}catch(IOException valid){check(sends.get()==0&&valid.getMessage().equals("TEST_CANCEL"),"CANCEL_BEFORE_SEND");}
        AtomicReference<OafHealthChannel.SleepReply> late=new AtomicReference<>();long start=SystemClock.elapsedRealtime();
        try{HealthChannelReader.read(new Context(),start+120,HealthChannelReaderTest::guard,reply->{late.set(reply);return true;});throw new AssertionError("MISSING_REPLY_ACCEPTED");}catch(IOException valid){check(SystemClock.elapsedRealtime()-start<1000&&valid.getMessage().equals("TEST_DEADLINE"),"MISSING_REPLY_BOUNDED");}
        late.get().complete(true,new byte[]{9},"LATE");result=read(reply->{reply.complete(true,expected,"");return true;});check(result.accepted&&result.bytes==expected,"LATE_REPLY_CANNOT_POLLUTE_NEXT_READ");
        AtomicBoolean cancel=new AtomicBoolean();try{HealthChannelReader.read(new Context(),Long.MAX_VALUE,d->{if(cancel.get())throw new IOException("TEST_CANCEL");},reply->{cancel.set(true);return true;});throw new AssertionError("INFLIGHT_CANCEL_ACCEPTED");}catch(IOException valid){check(valid.getMessage().equals("TEST_CANCEL"),"INFLIGHT_CANCEL_WITHOUT_DISCONNECT");}
        RfcommWearTransport.busy=true;start=SystemClock.elapsedRealtime();try{HealthChannelReader.read(new Context(),start+120,HealthChannelReaderTest::guard,reply->{throw new AssertionError("BUSY_CHANNEL_SENT");});throw new AssertionError("BUSY_FOREVER");}catch(IOException valid){check(SystemClock.elapsedRealtime()-start<1000,"BUSY_CHANNEL_BOUNDED");}finally{RfcommWearTransport.busy=false;}
        Thread.currentThread().interrupt();try{read(reply->true);throw new AssertionError("INTERRUPT_IGNORED");}catch(InterruptedException valid){check(Thread.currentThread().isInterrupted(),"INTERRUPT_PRESERVED");}finally{Thread.interrupted();}
        System.out.println("HealthChannelReaderTest: "+checks+" shared readiness/cancel/deadline/generation checks passed");
    }
}
