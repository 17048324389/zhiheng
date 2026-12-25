BANK = [
 ("Activity 生命周期","当 Activity 首次创建时，系统会先调用哪个方法？",["onResume()","onCreate()","onPause()","onStop()"],1,"onCreate() 负责首次初始化和加载布局。之后才进入 onStart() 和 onResume()。"),
 ("Intent 传参","从列表页打开详情页，哪种方式适合传递一道题的编号？",["Intent.putExtra()","View.invalidate()","Activity.finish()","Toast.show()"],0,"用 putExtra 写入键值，在目标 Activity 中通过 getIntExtra 等方法读取。"),
 ("数据持久化","需要离线保存并按时间查询大量考试记录，优先选择什么？",["Toast","普通成员变量","SQLite","Intent"],2,"SQLite 支持持久化、条件查询与排序，适合结构化的历史记录。"),
 ("界面布局","LinearLayout 中让子控件依次从上到下排列，应设置哪个属性值？",["gravity=center","orientation=horizontal","layout_width=wrap_content","orientation=vertical"],3,"orientation 控制主轴方向，vertical 表示垂直排列。"),
 ("网络访问","应用访问网络需要在清单文件中声明哪项权限？",["INTERNET","CAMERA","READ_CONTACTS","RECORD_AUDIO"],0,"android.permission.INTERNET 允许应用打开网络套接字，属于普通权限。"),
 ("事件处理","希望点击按钮时提交答案，应注册哪一种监听器？",["OnFocusChangeListener","OnClickListener","OnScrollChangeListener","OnKeyListener"],1,"setOnClickListener 将按钮点击事件与提交逻辑关联。"),
 ("界面线程","耗时的网络请求通常应该放在哪里执行？",["主线程的 onCreate","主线程的 onDraw","后台线程","按钮的主线程回调中直接执行"],2,"耗时任务会阻塞界面。后台获取数据后回到主线程更新视图。"),
 ("Activity 生命周期","当前页面失去焦点并即将暂停交互时，会进入哪个回调？",["onPause()","onCreate()","onRestart()","onDestroy()"],0,"onPause 表示离开前台交互状态，此时页面仍可能部分可见。")
]
QUESTIONS = [dict(tag=t,title=q,options=o,answer=a,why=w) for t,q,o,a,w in BANK]
