package com.example.opponotificationrelay;

import java.util.*;
import java.util.concurrent.*;

/** One running read and at most one queued read for each health request lane. */
final class HealthReadWorker extends ThreadPoolExecutor {
    enum Lane { SUMMARY, RAW, CALENDAR }
    private static final class Read implements Runnable {
        final Lane lane;final Runnable action,discard;
        Read(Lane lane,Runnable action,Runnable discard){this.lane=lane;this.action=action;this.discard=discard;}
        public void run(){action.run();}
    }
    HealthReadWorker(){super(1,1,0,TimeUnit.MILLISECONDS,new ArrayBlockingQueue<>(Lane.values().length),r->new Thread(r,"health-detail-read"));}
    void latest(Lane lane,Runnable action,Runnable discard){
        Read old=null;RejectedExecutionException failure=null;
        synchronized(this){
            for(Runnable queued:getQueue())if(queued instanceof Read&&((Read)queued).lane==lane&&getQueue().remove(queued)){old=(Read)queued;break;}
            try{super.execute(new Read(lane,action,discard));}catch(RejectedExecutionException rejected){failure=rejected;}
        }
        if(old!=null)old.discard.run();
        if(failure!=null){discard.run();throw failure;}
    }
    @Override public List<Runnable> shutdownNow(){List<Runnable> stopped=super.shutdownNow();for(Runnable task:stopped)if(task instanceof Read)((Read)task).discard.run();return stopped;}
}
