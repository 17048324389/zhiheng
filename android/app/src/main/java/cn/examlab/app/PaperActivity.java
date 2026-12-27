package cn.examlab.app;

import android.content.SharedPreferences;
import android.view.Gravity;
import android.view.View;
import android.webkit.WebView;
import android.widget.*;

// 独立的考试与复盘页面，试卷编号由工作台传入。
public class PaperActivity extends WorkspaceActivity {
    private ProgressBar progress;

    // 原生阅读工具只保存字号，不缓存个人资料或试题答案。
    @Override protected View content(WebView page){
        SharedPreferences prefs=getSharedPreferences("reading",MODE_PRIVATE);
        int dp=Math.round(getResources().getDisplayMetrics().density * 16);
        LinearLayout screen=new LinearLayout(this);
        screen.setOrientation(LinearLayout.VERTICAL);
        screen.setBackgroundColor(0xfff5f8ff);
        LinearLayout bar=new LinearLayout(this);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(dp,0,dp/2,0);
        TextView title=new TextView(this);
        title.setText("知衡  ·  试卷阅读");
        title.setTextColor(0xff20345d);
        title.setTextSize(15);
        bar.addView(title,new LinearLayout.LayoutParams(0,-2,1));
        Button font=new Button(this,null,android.R.attr.borderlessButtonStyle);
        font.setTextColor(0xff284fd2);
        bar.addView(font);
        screen.addView(bar,-1,-2);
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        screen.addView(progress,-1,Math.max(2,dp/6));
        screen.addView(page,new LinearLayout.LayoutParams(-1,0,1));
        int normal=page.getSettings().getTextZoom();
        applyZoom(page,font,normal,prefs.getInt("scale",100));
        font.setOnClickListener(v->{
            PopupMenu menu=new PopupMenu(this,v);
            menu.getMenu().add(0,100,0,"跟随系统");
            menu.getMenu().add(0,115,1,"放大 15%");
            menu.getMenu().add(0,130,2,"放大 30%");
            menu.setOnMenuItemClickListener(item->{
                int scale=item.getItemId();
                applyZoom(page,font,normal,scale);
                prefs.edit().putInt("scale",scale).apply();
                return true;
            });
            menu.show();
        });
        return screen;
    }

    private void applyZoom(WebView page,Button font,int normal,int scale){
        page.getSettings().setTextZoom(Math.round(normal*scale/100f));
        font.setText("字号 "+scale+"% ▾");
    }

    @Override protected void loading(int percent){
        progress.setProgress(percent);
        progress.setVisibility(percent==100?View.INVISIBLE:View.VISIBLE);
    }

    @Override protected String path(){
        return super.path()+"&paper="+getIntent().getIntExtra("paper",0);
    }
}
