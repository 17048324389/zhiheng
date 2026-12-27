"""Device-private invitation, never a provider credential."""
import json
import re
import threading
from urllib.request import build_opener, HTTPRedirectHandler, Request


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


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
                       'User-Agent': 'Zhiheng/0.4.3 (Android)'})
        with build_opener(Direct).open(req, timeout=12 if op=='check' else 70) as response:
            result = json.loads(response.read(65536))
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
