package cn.examlab.app;

import android.content.Context;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

final class TeamServer {
    static synchronized String start(Context app) {
        if (!Python.isStarted()) Python.start(new AndroidPlatform(app));
        return Python.getInstance().getModule("teamhost")
                .callAttr("start",app.getFilesDir().getAbsolutePath()).toString();
    }
}
