"""Device-private invitation, never a provider credential."""
import json
import re
import threading
import ssl
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, HTTPRedirectHandler, Request


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

class ConnectionIssue(ValueError):
    safe_for_user = True


class MobileGateway:
    def __init__(self, home):
        self.path = home / 'tutor_connection.json'
        self.lock = threading.Lock()
        try:
            self.links = json.loads(self.path.read_text('utf8'))
        except (OSError, ValueError):
            self.links = {}

    def active(self, user):
        return user in self.links

    def check(self,user):
        if not self.active(user):
            raise ValueError('请先粘贴个人连接码。')
        try:
            self.request(self.links[user], 'check', {})
        except ConnectionIssue as e:
            raise ValueError(str(e)) from None
        return dict(online=True)

    def link(self, user, code):
        if not isinstance(code, str):
            raise ValueError('请粘贴学衡连接码')
        with self.lock:
            updated = self.links.copy()
            if code:
                match = re.fullmatch(r'zh1:([a-z0-9.-]{4,180}):([a-zA-Z0-9_-]{32,64})', code.strip())
                if not match:
                    raise ValueError('连接码格式不正确，请复制完整连接码')
                try:
                    self.request(match.groups(), 'check', {})
                except ConnectionIssue as e:
                    raise ValueError(str(e)) from None
                except (OSError, ValueError, AttributeError):
                    raise ValueError('连接失败，请检查连接码、网络和服务状态') from None
                updated[user] = match.groups()
            else:
                updated.pop(user, None)
            tmp = self.path.with_suffix('.tmp')
            tmp.write_text(json.dumps(updated), 'utf8')
            tmp.replace(self.path)
            self.links = updated
        return dict(online=self.active(user))

    def request(self, link, op, data):
        host, token = link
        req = Request('https://' + host + '/' + op, json.dumps(data, ensure_ascii=False).encode(),
                      {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json',
                       'User-Agent': 'Zhiheng/0.4.4 (Android)'})
        try:
            with build_opener(Direct).open(req, timeout=12 if op=='check' else 70) as response:
                result = json.loads(response.read(65536))
        except HTTPError as e:
            raise ConnectionIssue({
                401:'连接码无效或已撤销，请在「在线设置」重新连接。',
                403:'当前网络的访问请求被拒绝，请换用其他网络重试。',
                429:'问答过于频繁，请稍等一分钟后重试。',
                502:'模型服务暂时无法返回答案，请稍后重试。'
            }.get(e.code, f'在线服务返回 {e.code}，请稍后重试。')) from None
        except (URLError,OSError) as e:
            reason=getattr(e,'reason',e)
            if isinstance(reason, ssl.SSLError):
                raise ConnectionIssue('安全连接失败，请核对手机时间或切换网络。') from None
            raise ConnectionIssue('手机无法连接问答服务，请在 Wi-Fi 和移动数据之间切换后重试。') from None
        if not isinstance(result, dict) or result.get('ok') is not True:
            raise ValueError('服务不可用')
        return result

    def ask(self, user, context, turns):
        result = self.request(self.links.get(user, ('','')), 'chat', dict(
            question=context['question'], reference=context['reference'][:4000], history=turns))
        text = result.get('text')
        if not isinstance(text, str) or not text.strip():
            raise ValueError('没有回答')
        return dict(text=text.strip())
