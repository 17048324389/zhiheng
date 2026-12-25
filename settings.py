"""只在开发电脑本地编辑 .env，不经浏览器传输密钥。"""
from pathlib import Path
import re, tkinter as tk
from tkinter import ttk, messagebox
from urllib.parse import urlparse
from identity import hash_password

ROOT=Path(__file__).resolve().parent
env=ROOT/'.env'
labels={
 'QQ_EMAIL':'QQ 发件邮箱','QQ_SMTP_CODE':'QQ 邮箱 SMTP 授权码',
 'ADMIN_USERNAME':'管理员账号','NEW_PASSWORD':'新密码（留空保留）','TEACHER_EMAILS':'教师海大邮箱',
 'CLASS_NAMES':'班级名称','CHAT_URL':'文本接口完整地址','CHAT_MODEL':'文本模型 ID',
 'CHAT_KEY':'文本模型 API Key','ARK_KEY':'方舟视频 API Key','SEEDANCE_MODEL':'Seedance 模型 ID',
 'AVATAR_URL':'数字人地址（可选）','AVATAR_KEY':'数字人密钥（可选）'}
def read(path):
    return dict(line.split('=',1) for line in path.read_text('utf-8-sig').splitlines() if '=' in line and not line.startswith('#'))
def validate(data):
    if data['ADMIN_USERNAME'] and not re.fullmatch(r'[a-zA-Z0-9_.-]{3,64}',data['ADMIN_USERNAME']):
        raise ValueError('管理员账号用 3–64 位字母、数字、点、横线或下划线')
    for k in ('TEACHER_EMAILS','CLASS_NAMES'):
        data[k]=','.join(v.strip() for v in data[k].replace('，',',').split(',') if v.strip())
    for k in ('TEACHER_EMAILS',):
        for address in filter(None,data[k].split(',')):
            if not re.fullmatch(r'[a-z0-9][a-z0-9._+-]{0,63}@dlmu\.edu\.cn',address,re.I):raise ValueError('角色名单只接受 @dlmu.edu.cn 邮箱')
    if data['QQ_EMAIL'] and not re.fullmatch(r'[\w.+-]+@qq\.com',data['QQ_EMAIL'],re.I):
        raise ValueError('填写完整 QQ 邮箱，例如 12345@qq.com')
    for key in ('CHAT_URL','AVATAR_URL'):
        if data[key] and (urlparse(data[key]).scheme!='https' or not urlparse(data[key]).hostname):
            raise ValueError('外部接口须使用 HTTPS 完整地址')
    if any('\n' in v or '\r' in v for v in data.values()):raise ValueError('请删除换行')
def run():
    values=read(ROOT/'.env.example')
    if env.exists():values.update(read(env))
    window=tk.Tk()
    window.title('知衡 · 校园版配置')
    frame=ttk.Frame(window,padding=18)
    frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='知衡    /    校园版配置',font=('Microsoft YaHei UI',15,'bold')).grid(row=0,column=0,columnspan=2,sticky='w')
    ttk.Label(frame,text='名单与班级用逗号分隔。使用 QQ 邮箱授权码，不要填写邮箱登录密码。').grid(row=1,column=0,columnspan=2,pady=10,sticky='w')
    inputs={}
    for i,(key,title) in enumerate(labels.items(),2):
        ttk.Label(frame,text=title).grid(row=i,column=0,pady=6,sticky='w')
        field=ttk.Entry(frame,width=58,show='*' if key.endswith(('_KEY','_CODE','_PASSWORD')) else '')
        field.insert(0,values.get(key,''))
        field.grid(row=i,column=1,padx=8,pady=5,sticky='ew')
        inputs[key]=field
    def save():
        data={k:f.get().strip() for k,f in inputs.items() if k!='NEW_PASSWORD'}
        try:
            validate(data)
            password=inputs['NEW_PASSWORD'].get()
            if password:
                if not data['ADMIN_USERNAME']:raise ValueError('请填写管理员账号')
                data['ADMIN_PASSWORD_HASH']=hash_password(password)
            elif data['ADMIN_USERNAME'] and not values.get('ADMIN_PASSWORD_HASH'):
                raise ValueError('首次配置管理员请同时填写密码')
            values.pop('ADMIN_EMAILS',None)
            values.update(data)
            tmp=ROOT/'.env.new'
            tmp.write_text(''.join(f'{k}={v}\n' for k,v in values.items()),encoding='utf8')
            tmp.replace(env)
            messagebox.showinfo('已保存','重启校园版后生效。演示模式不读取此配置。')
            window.destroy()
        except (ValueError,OSError) as e:messagebox.showerror('未保存',str(e))
    ttk.Label(frame,text='配置以明文写入本机 .env。不要转发此文件。仅填写你信任的官方接口地址。').grid(row=15,column=0,columnspan=2,pady=8)
    ttk.Button(frame,text='保存到本机',command=save).grid(row=16,column=0,columnspan=2,pady=9)
    window.mainloop()
if __name__=='__main__':run()
