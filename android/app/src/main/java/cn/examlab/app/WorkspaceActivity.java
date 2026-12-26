package cn.examlab.app;

import android.app.Activity;
import android.os.Bundle;
import android.content.Intent;
import android.webkit.*;
import android.net.Uri;
import android.widget.Toast;
import android.view.View;
import java.io.*;
import java.net.URL;

public class WorkspaceActivity extends Activity {
    private WebView web;
    private ValueCallback<Uri[]> pending;
    private static final int SELECT_CSV=12, SAVE_CSV=13, EXAM=14;
    protected String path(){return "/?native=1";}
    protected View content(WebView page){return page;}
    protected void loading(int percent){}
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        web=new WebView(this);
        View screen=content(web);
        screen.setOnApplyWindowInsetsListener((v,insets)->{
            v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),
                insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.setWebChromeClient(new WebChromeClient(){
            @Override public void onProgressChanged(WebView page,int percent){
                loading(percent);
            }
            @Override public boolean onShowFileChooser(WebView w,ValueCallback<Uri[]> cb,FileChooserParams params){
                if(pending!=null)pending.onReceiveValue(null);
                pending=cb;
                Intent choose=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE);
                startActivityForResult(choose,SELECT_CSV);
                return true;
            }
        });
        web.setDownloadListener((url,ua,cd,mime,len)->{
            if(url.equals(LoginActivity.BASE+"/template.csv"))saveTemplate();
        });
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest req){
                Uri uri=req.getUrl();
                if(uri.toString().equals(LoginActivity.BASE+"/template.csv"))saveTemplate();
                if("examapp".equals(uri.getScheme()) && req.isForMainFrame()){
                    if("workspace".equals(uri.getHost()) && WorkspaceActivity.this instanceof LoginActivity){
                        startActivity(new Intent(WorkspaceActivity.this,WorkspaceActivity.class));
                        finish();
                    } else if("paper".equals(uri.getHost()) && uri.getPath().matches("/[0-9]{1,9}")){
                        startActivityForResult(new Intent(WorkspaceActivity.this,PaperActivity.class)
                            .putExtra("paper",Integer.parseInt(uri.getLastPathSegment())),EXAM);
                    } else if("logout".equals(uri.getHost())){
                        startActivity(new Intent(WorkspaceActivity.this,LoginActivity.class)
                            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TASK|Intent.FLAG_ACTIVITY_NEW_TASK));
                    } else if("home".equals(uri.getHost()) && WorkspaceActivity.this instanceof PaperActivity){
                        String tab=uri.getLastPathSegment();
                        int index=tab!=null && tab.matches("[0-4]")?Integer.parseInt(tab):0;
                        setResult(RESULT_OK,new Intent().putExtra("tab",index));
                        finish();
                    }
                }
                return true;
            }
        });
        setContentView(screen);
        web.loadUrl(LoginActivity.BASE+path());
    }
    private void saveTemplate(){
        Intent save=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType("text/csv").putExtra(Intent.EXTRA_TITLE,"知衡试题模板.csv");
        startActivityForResult(save,SAVE_CSV);
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        Uri dest=result==RESULT_OK && data!=null?data.getData():null;
        if(request==EXAM){
            int tab=data==null?0:data.getIntExtra("tab",0);
            web.loadUrl(LoginActivity.BASE+path()+"&tab="+tab);
        }else if(request==SELECT_CSV && pending!=null){
            pending.onReceiveValue(dest!=null && "content".equals(dest.getScheme())?new Uri[]{dest}:null);
            pending=null;
        }else if(request==SAVE_CSV && dest!=null){
            new Thread(()->{
                try(InputStream src=new URL(LoginActivity.BASE+"/template.csv").openStream();
                    OutputStream out=getContentResolver().openOutputStream(dest)){
                    byte[] buffer=new byte[2048];
                    int n;
                    while((n=src.read(buffer))!=-1)out.write(buffer,0,n);
                    hint("模板已保存");
                }catch(Exception e){hint("保存失败，请检查连接后重试");}
            }).start();
        }
    }
    private void hint(String text){runOnUiThread(()->Toast.makeText(this,text,Toast.LENGTH_SHORT).show());}
    @Override protected void onDestroy(){
        if(pending!=null)pending.onReceiveValue(null);
        web.destroy();
        super.onDestroy();
    }
}
