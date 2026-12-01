package com.example.opponotificationrelay;
import java.util.*;import java.util.concurrent.*;import java.util.concurrent.atomic.*;
public final class HealthReadWorkerTest {
    static void check(boolean value,String name){if(!value)throw new AssertionError(name);}
    public static void main(String[] args)throws Exception {
        HealthReadWorker worker=new HealthReadWorker();CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);List<Integer> ran=Collections.synchronizedList(new ArrayList<>());AtomicInteger dropped=new AtomicInteger();
        try{
            worker.latest(HealthReadWorker.Lane.SUMMARY,()->{entered.countDown();try{release.await();}catch(InterruptedException e){Thread.currentThread().interrupt();}},dropped::incrementAndGet);
            check(entered.await(2,TimeUnit.SECONDS),"RUNNING_READ_STARTED");
            for(int i=0;i<10000;i++){final int value=i;for(HealthReadWorker.Lane lane:HealthReadWorker.Lane.values())worker.latest(lane,()->ran.add(value),dropped::incrementAndGet);check(worker.getQueue().size()==3,"ONLY_LATEST_PER_LANE");}
            check(dropped.get()==29997,"EVERY_REPLACED_TASK_RELEASED");release.countDown();worker.shutdown();check(worker.awaitTermination(3,TimeUnit.SECONDS),"READS_TERMINATE");
            check(ran.equals(Arrays.asList(9999,9999,9999)),"LATEST_THREE_READS_ONLY");
            try{worker.latest(HealthReadWorker.Lane.RAW,()->ran.add(-1),dropped::incrementAndGet);throw new AssertionError("SHUTDOWN_ACCEPTED");}catch(RejectedExecutionException expected){}
            check(dropped.get()==29998&&!ran.contains(-1),"REJECTED_TASK_RELEASED");
        }finally{release.countDown();worker.shutdownNow();}
        HealthReadWorker stopped=new HealthReadWorker();CountDownLatch running=new CountDownLatch(1);AtomicInteger cancelled=new AtomicInteger();
        stopped.latest(HealthReadWorker.Lane.RAW,()->{running.countDown();try{Thread.sleep(30000);}catch(InterruptedException e){Thread.currentThread().interrupt();}},()->{});
        check(running.await(2,TimeUnit.SECONDS),"CANCEL_FIXTURE_RUNNING");stopped.latest(HealthReadWorker.Lane.CALENDAR,()->{throw new AssertionError("CANCELLED_TASK_RAN");},cancelled::incrementAndGet);stopped.shutdownNow();check(stopped.awaitTermination(3,TimeUnit.SECONDS)&&cancelled.get()==1,"QUEUED_CANCEL_RELEASED");
        System.out.println("HealthReadWorkerTest: 30000 replacements, bounded queue, cancellation passed");
    }
}
