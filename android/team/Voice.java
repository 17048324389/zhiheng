package cn.examlab.app;

import android.Manifest;
import android.app.Activity;
import android.content.pm.PackageManager;
import android.media.*;
import android.net.Uri;
import android.webkit.*;
import com.k2fsa.sherpa.onnx.*;
import java.util.concurrent.*;
import org.json.JSONObject;

/** Only the app's main document receives a port. Raw audio never leaves this process. */
final class Voice {
    static final int MIC=304;
    private final Activity owner;
    private final WebView web;
    private final ExecutorService work=Executors.newSingleThreadExecutor();
    private WebMessagePort port;
    private OfflineTts tts;
    private OnlineRecognizer recognizer;
    private volatile int active,finish;
    private int pending;
    private boolean closed;
    Voice(Activity a,WebView w){owner=a;web=w;}

    void connect(String url){
        String origin=LoginActivity.BASE;
        if(closed || origin==null || !url.startsWith(origin+"/") || !url.equals(web.getUrl()))return;
        if(port!=null)port.close();
        WebMessagePort[] channels=web.createWebMessageChannel();
        port=channels[0];
        port.setWebMessageCallback(new WebMessagePort.WebMessageCallback(){
            @Override public void onMessage(WebMessagePort p,WebMessage data){
                if(p!=port || closed)return;
                try{
                    JSONObject m=new JSONObject(data.getData());
                    int id=m.getInt("id");
                    String op=m.getString("op");
                    if(id<=0)return;
                    if(op.equals("cancel")){if(active==id)pause();return;}
                    if(op.equals("finish")){if(active==id)finish=id;return;}
                    if(!owner.hasWindowFocus())return;
                    if(op.equals("listen")){
                        active=id;finish=0;
                        if(owner.checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){
                            pending=id;
                            owner.requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},MIC);
                        }else work.execute(()->listen(id));
                    }else if(op.equals("speak")){
                        String s=m.getString("text");
                        if(s.length()>6000 || s.isEmpty())return;
                        active=id;work.execute(()->speak(id,s));
                    }
                }catch(Exception ignored){}
            }
        });
        web.postWebMessage(new WebMessage("voice-1",new WebMessagePort[]{channels[1]}),Uri.parse(origin));
    }
    void permission(int[] results){
        int id=pending;pending=0;
        if(id==0 || active!=id || closed)return;
        if(results.length>0 && results[0]==PackageManager.PERMISSION_GRANTED)work.execute(()->listen(id));
        else send(id,"error","麦克风未授权，请到应用权限中允许麦克风。");
    }
    void pause(){
        if(pending!=0 && pending==active)return;
        active=0;
    }
    void close(){
        closed=true;pending=0;active=0;
        if(port!=null)port.close();
        work.execute(()->{if(tts!=null)tts.release();if(recognizer!=null)recognizer.release();});
        work.shutdown();
    }
    private void send(int id,String type,String value){
        owner.runOnUiThread(()->{
            if(closed || active!=id || port==null)return;
            try{
                JSONObject m=new JSONObject().put("id",id).put("type",type).put("value",value);
                port.postMessage(new WebMessage(m.toString()));
            }catch(Exception ignored){}
        });
    }
    private void initAsr(){
        if(recognizer!=null)return;
        OnlineRecognizerConfig config=new OnlineRecognizerConfig();
        OnlineZipformer2CtcModelConfig ctc=new OnlineZipformer2CtcModelConfig();
        ctc.setModel("asr/model.int8.onnx");
        config.getModelConfig().setZipformer2Ctc(ctc);
        config.getModelConfig().setTokens("asr/tokens.txt");
        config.getModelConfig().setNumThreads(2);
        config.setEnableEndpoint(true);
        recognizer=new OnlineRecognizer(owner.getAssets(),config);
    }
    private String decode(OnlineStream stream,float[] samples){
        stream.acceptWaveform(samples,16000);
        while(recognizer.isReady(stream))recognizer.decode(stream);
        return recognizer.getResult(stream).getText().trim();
    }
    private void listen(int id){
        AudioRecord mic=null;
        OnlineStream stream=null;
        try{
            if(active!=id)return;
            initAsr();
            if(active!=id)return;
            stream=recognizer.createStream("");
            int size=AudioRecord.getMinBufferSize(16000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT);
            mic=new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION,16000,
                AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT,Math.max(size*2,8192));
            mic.startRecording();
            if(mic.getRecordingState()!=AudioRecord.RECORDSTATE_RECORDING)throw new IllegalStateException();
            send(id,"listening","");
            short[] chunk=new short[1600];
            String prev="";
            for(int total=0;active==id && finish!=id && total<16000*40;){
                int n=mic.read(chunk,0,chunk.length);
                if(n<=0)throw new IllegalStateException();
                total+=n;
                float[] x=new float[n];
                for(int k=0;k<n;k++)x[k]=chunk[k]/32768f;
                String text=decode(stream,x);
                if(!text.equals(prev)){prev=text;send(id,"partial",text);}
                if(recognizer.isEndpoint(stream)&&!text.isEmpty())break;
                if(total>=16000*9 && text.isEmpty())break;
            }
            mic.stop();
            if(active!=id)return;
            String text=decode(stream,new float[12800]);
            if(text.isEmpty())text=prev;
            if(text.isEmpty())send(id,"error","没听清，请靠近麦克风再说一次。");
            else send(id,"result",text);
        }catch(Exception|LinkageError e){send(id,"error","语音输入不可用，请检查麦克风权限或使用键盘听写。");}
        finally{if(mic!=null)mic.release();if(stream!=null)stream.release();}
    }
    private void initTts(){
        if(tts!=null)return;
        OfflineTtsVitsModelConfig v=new OfflineTtsVitsModelConfig();
        v.setModel("tts/zh_CN-xiao_ya-medium.onnx");
        v.setTokens("tts/tokens.txt");v.setLexicon("tts/lexicon.txt");
        OfflineTtsModelConfig m=new OfflineTtsModelConfig();m.setVits(v);m.setNumThreads(2);
        OfflineTtsConfig c=new OfflineTtsConfig();c.setModel(m);
        c.setRuleFsts("tts/date.fst,tts/phone.fst,tts/number.fst");
        tts=new OfflineTts(owner.getAssets(),c);
    }
    private void speak(int id,String text){
        AudioTrack track=null;
        try{
            if(active!=id)return;
            initTts();
            int rate=tts.sampleRate();
            AudioFormat format=new AudioFormat.Builder().setSampleRate(rate)
                .setChannelMask(AudioFormat.CHANNEL_OUT_MONO).setEncoding(AudioFormat.ENCODING_PCM_FLOAT).build();
            track=new AudioTrack.Builder().setAudioAttributes(new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
                .setAudioFormat(format).setBufferSizeInBytes(Math.max((rate+3)&~3,AudioTrack.getMinBufferSize(
                    rate,AudioFormat.CHANNEL_OUT_MONO,AudioFormat.ENCODING_PCM_FLOAT))).build();
            int frames=0;
            for(String line:text.replaceAll("(.{32})","$1\n").split("(?<=[。！？；，])|\\n")){
                if(active!=id)return;
                if(!line.matches(".*[\\p{L}\\p{N}].*"))continue;
                float[] pcm=tts.generate(line,0,1.08f).getSamples();
                if(active!=id)return;
                if(pcm.length==0)continue;
                if(frames==0){track.play();send(id,"speaking","");}
                for(int i=0;i<pcm.length && active==id;){
                    int n=track.write(pcm,i,Math.min(1600,pcm.length-i),AudioTrack.WRITE_BLOCKING);
                    if(n<=0)throw new IllegalStateException();
                    frames+=n;i+=n;
                }
            }
            if(frames==0)throw new IllegalArgumentException();
            long end=android.os.SystemClock.elapsedRealtime()+3000;
            while(active==id && track.getPlaybackHeadPosition()<frames && android.os.SystemClock.elapsedRealtime()<end)
                Thread.sleep(30);
            send(id,"done","");
        }catch(Exception|LinkageError e){send(id,"error","无法朗读此段内容，请查看文字。");}
        finally{if(track!=null){if(track.getPlayState()==AudioTrack.PLAYSTATE_PLAYING)track.pause();track.release();}}
    }
}
