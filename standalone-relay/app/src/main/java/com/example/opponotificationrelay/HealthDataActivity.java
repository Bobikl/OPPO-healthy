package com.example.opponotificationrelay;

import android.app.*;
import android.content.*;
import android.os.*;
import android.widget.*;

/** Explicit local-only actions; no official or cloud restore/delete entry exists. */
public final class HealthDataActivity extends Activity {
    private static final int PICK=2102;private TextView status;private Button restore,apply,delete,resume,back,retry,discard,cancelRestore;private boolean selecting;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final Runnable refresh=new Runnable(){public void run(){render();main.postDelayed(this,400);}};
    @Override public void onCreate(Bundle saved){
        super.onCreate(saved);selecting=saved!=null&&saved.getBoolean("selecting");
        ScrollView scroll=new ScrollView(this);LinearLayout body=new LinearLayout(this);body.setOrientation(1);int p=(int)(20*getResources().getDisplayMetrics().density);body.setPadding(p,p,p,p);scroll.addView(body);
        TextView info=new TextView(this);info.setText("本地健康数据管理\n\n恢复：选择导出目录中含 manifest.json 的文件夹，核对两份数据库后切换独立版历史副本。原始手表档案保留；恢复副本仅供本地查看，不向官方应用或云端上传。重新导入官方历史会替换恢复副本。\n\n删除：删除独立版健康档案、历史副本、显示缓存、本地同步记录、睡眠录音及分析。配对凭据、账号登录、通知设置、官方应用、云端记录及外部备份保留。\n\n恢复和删除会关闭健康同步与官方实时读取，并暂停自动健康采集；应用退出后重新打开完成操作，通知连接会短暂中断。备份包含明文健康与身份数据，请妥善保管。");body.addView(info);
        restore=button(body,"选择备份文件夹并核对",()->{Intent pick=new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);try{selecting=true;startActivityForResult(pick,PICK);}catch(ActivityNotFoundException failure){selecting=false;toast("系统没有文件夹选择器");}});
        apply=button(body,"应用已核对的恢复",()->confirm(false));delete=button(body,"删除独立版本地健康数据",()->confirm(true));
        discard=button(body,"丢弃本次恢复暂存",()->{try{HealthLocalData.discard(this);}catch(Exception failure){toast("暂存清理未完成，请稍后重试");}render();});
        resume=button(body,"恢复本地自动采集",()->{try{HealthLocalData.resume(this);HealthSyncManager.get(this).request(true);render();}catch(Exception failure){toast("本地维护尚未完成，请先重试");}});
        retry=button(body,"重试未完成的本地维护",()->{HealthLocalData.startup(this);render();});
        cancelRestore=button(body,"取消尚未应用的恢复",()->{try{HealthLocalData.cancelRestore(this);}catch(Exception failure){toast("恢复已开始应用或正在执行，请等待并重试维护");}render();});
        back=button(body,"返回首页",()->{startActivity(new Intent(this,MainActivity.class));finish();});
        status=new TextView(this);status.setTextIsSelectable(true);body.addView(status);setContentView(scroll);render();
    }
    private Button button(LinearLayout body,String text,Runnable action){Button b=new Button(this);b.setText(text);b.setOnClickListener(v->action.run());body.addView(b);return b;}
    private void toast(String text){Toast.makeText(this,text,Toast.LENGTH_LONG).show();}
    private void confirm(boolean remove){new AlertDialog.Builder(this).setTitle(remove?"删除本地健康数据？":"切换到恢复副本？").setMessage(remove?"独立版本地健康记录及录音将删除，无法撤销。请先保管好备份。官方应用、云端和配对信息保留。应用将退出，重新打开完成删除。":"将替换当前导入的历史副本，手表原始档案保留。恢复副本仅供本地查看。应用将退出，重新打开完成恢复。").setNegativeButton("取消",null).setPositiveButton(remove?"确认删除并退出":"恢复并退出",(d,w)->{
            try{HealthLocalData.queue(this,remove);finishAffinity();android.os.Process.killProcess(android.os.Process.myPid());}
            catch(Exception failure){toast("未能开始维护，请结束录音、导入或导出任务后重试");render();}
        }).show();}
    private void render(){if(status==null)return;boolean pending=HealthLocalData.pending(this),working=HealthLocalData.restoring()||HealthLocalData.maintenanceRunning(),ready=HealthLocalData.prepared(this);
        status.setText(HealthLocalData.status(this)+(HealthLocalData.paused(this)?"\n自动健康采集已暂停":"\n自动健康采集可运行"));restore.setEnabled(!pending&&!working&&!ready&&!selecting);apply.setEnabled(!pending&&!working&&ready);discard.setEnabled(!pending&&!working&&ready);delete.setEnabled(!pending&&!working);resume.setEnabled(!pending&&!working&&HealthLocalData.paused(this));retry.setEnabled(pending&&!working);cancelRestore.setEnabled(HealthLocalData.canCancelRestore(this));back.setEnabled(!pending&&!working);
    }
    @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(request!=PICK)return;selecting=false;if(result==RESULT_OK&&data!=null&&data.getData()!=null)try{HealthLocalData.prepare(this,data.getData());}catch(Exception failure){toast("无法开始核对，请先结束导入、导出或录音任务");}render();}
    @Override protected void onResume(){super.onResume();refresh.run();}
    @Override protected void onPause(){main.removeCallbacks(refresh);super.onPause();}
    @Override protected void onDestroy(){main.removeCallbacks(refresh);super.onDestroy();}
    @Override protected void onSaveInstanceState(Bundle out){super.onSaveInstanceState(out);out.putBoolean("selecting",selecting);}
    @Override public void onBackPressed(){if(!HealthLocalData.pending(this))super.onBackPressed();}
}
