package com.example.opponotificationrelay;

import android.app.AlertDialog;
import android.content.Intent;
import android.os.*;
import android.widget.*;

/** Only user interaction and observation; the export survives page recreation. */
public final class HealthExportActivity extends OfficialUiActivity {
    private static final int SELECT_DIRECTORY=2101;
    private OfficialHealthExport export;
    private TextView status;
    private ProgressBar progress;
    private Button start,cancel;
    private boolean selecting,selectionReturned;
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final Runnable refresh=new Runnable(){public void run(){render();handler.postDelayed(this,300);}};
    @Override protected void onUiCreate(Bundle saved){
        export=OfficialHealthExport.get(this);selecting=!selectionReturned&&saved!=null&&saved.getBoolean("selecting");
        ScrollView scroll=new ScrollView(this);LinearLayout body=new LinearLayout(this);body.setOrientation(1);
        int p=DeviceStyle.dp(this,20);body.setPadding(p,p,p,p);scroll.addView(body);
        TextView info=new TextView(this);info.setText("导出官方健康在这部手机已保存的全部健康数据。主库、备份库和校验清单保存在所选文件夹的新子目录中，不修改官方数据。\n\n"+OfficialHealthExport.PRIVACY);info.setTextSize(14);body.addView(info);
        start=new Button(this);start.setText("选择文件夹并导出");start.setOnClickListener(v->new AlertDialog.Builder(this).setTitle("导出敏感健康数据")
            .setMessage(OfficialHealthExport.PRIVACY).setNegativeButton("取消",null).setPositiveButton("已了解，选择文件夹",(dialog,which)->{
                Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
                try{selecting=true;selectionReturned=false;startActivityForResult(intent,SELECT_DIRECTORY);render();}catch(android.content.ActivityNotFoundException failure){selecting=false;Toast.makeText(this,"系统没有可用的文件夹选择器",Toast.LENGTH_LONG).show();}
            }).show());body.addView(start);
        cancel=new Button(this);cancel.setText("取消本次导出");cancel.setOnClickListener(v->{export.cancel();render();});body.addView(cancel);
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);progress.setMax(100);body.addView(progress);
        status=new TextView(this);status.setTextIsSelectable(true);body.addView(status);
        DeviceStyle.styleTree(body);DeviceStyle.shell(this,"导出官方全部健康数据",scroll);render();
    }
    private void render(){
        if(export==null||start==null)return;OfficialHealthExport.State state=export.state();
        start.setEnabled(!state.running&&!selecting);cancel.setEnabled(state.cancellable);
        progress.setIndeterminate(state.running&&state.percent<35);progress.setProgress(state.percent);status.setText(state.message);
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);if(request!=SELECT_DIRECTORY)return;selecting=false;selectionReturned=true;
        if(result==RESULT_OK&&data!=null&&data.getData()!=null){
            try{if(!OfficialHealthExport.get(this).start(data.getData()))Toast.makeText(this,"已有导出任务，请等待当前任务结束",Toast.LENGTH_LONG).show();}
            catch(Exception failure){Toast.makeText(this,OfficialHistoryStore.allowed(this)?OfficialSettingsClient.errorMessage(failure):"请先在高级设置开启“允许读取官方 App 数据”",Toast.LENGTH_LONG).show();}
        }render();
    }
    @Override protected void onUiResume(){handler.removeCallbacks(refresh);refresh.run();}
    @Override protected void onUiPause(){handler.removeCallbacks(refresh);}
    @Override protected void onUiDestroy(){handler.removeCallbacks(refresh);}
    @Override protected void onUiSaveInstanceState(Bundle out){out.putBoolean("selecting",selecting);}
}
