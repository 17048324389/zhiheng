package cn.examlab.app;

// 独立的考试与复盘页面，试卷编号由工作台传入。
public class PaperActivity extends WorkspaceActivity {
    @Override protected String path(){
        return super.path()+"&paper="+getIntent().getIntExtra("paper",0);
    }
}
