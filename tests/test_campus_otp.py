"""离线校验 Android 本机校园服务代理的异常分类，不发起任何真实网络请求。"""
import io
import socket
import ssl
import sys
import unittest
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'android' / 'team'))

import campus_host  # noqa: E402


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.payload


class CampusRemoteTest(unittest.TestCase):
    def setUp(self):
        self._old_base = campus_host.BASE
        self._old_opener = campus_host.build_opener
        campus_host.BASE = 'https://example.workers.dev'
        self.requests = []

    def tearDown(self):
        campus_host.BASE = self._old_base
        campus_host.build_opener = self._old_opener

    def patch_open(self, handler):
        test = self

        class Opener:
            def open(self, req, timeout):
                test.requests.append((req, timeout))
                return handler(req, timeout)

        campus_host.build_opener = lambda *a, **k: Opener()

    def test_success_returns_json_and_request_id(self):
        def handler(req, timeout):
            self.assertEqual(timeout, 40)
            self.assertTrue(req.get_header('X-request-id'))
            return FakeResponse(b'{"ok":true}')

        self.patch_open(handler)
        self.assertEqual(campus_host.remote('code', {'email': 'a@dlmu.edu.cn'}, 'tok'), {'ok': True})

    def test_http_json_error_keeps_structured_code(self):
        def handler(req, timeout):
            headers = Message()
            raise HTTPError(req.full_url, 429, 'Too Many Requests', headers,
                            io.BytesIO('{"error":"操作过于频繁，请稍后重试","code":"RATE_LIMITED"}'.encode()))

        self.patch_open(handler)
        with self.assertRaises(campus_host.CampusRemoteError) as ctx:
            campus_host.remote('code', {}, '')
        self.assertEqual(ctx.exception.code, 'RATE_LIMITED')
        self.assertEqual(ctx.exception.status, 429)
        self.assertIn('频繁', str(ctx.exception))

    def test_http_401_non_json_is_auth_gateway(self):
        def handler(req, timeout):
            headers = Message()
            raise HTTPError(req.full_url, 401, 'Unauthorized', headers, io.BytesIO(b'<html>login</html>'))

        self.patch_open(handler)
        with self.assertRaises(campus_host.CampusRemoteError) as ctx:
            campus_host.remote('code', {}, '')
        self.assertEqual(ctx.exception.code, 'CAMPUS_AUTH')
        self.assertEqual(ctx.exception.status, 401)

    def test_http_502_non_json_is_bad_gateway(self):
        def handler(req, timeout):
            headers = Message()
            raise HTTPError(req.full_url, 502, 'Bad Gateway', headers, io.BytesIO(b'<html>bad gateway</html>'))

        self.patch_open(handler)
        with self.assertRaises(campus_host.CampusRemoteError) as ctx:
            campus_host.remote('code', {}, '')
        self.assertEqual(ctx.exception.code, 'CAMPUS_BAD_GATEWAY')
        self.assertEqual(ctx.exception.status, 502)

    def test_dns_failure_classified(self):
        def handler(req, timeout):
            raise URLError(socket.gaierror(-2, 'Name or service not known'))

        self.patch_open(handler)
        with self.assertRaises(campus_host.CampusRemoteError) as ctx:
            campus_host.remote('code', {}, '')
        self.assertEqual(ctx.exception.code, 'CAMPUS_DNS')
        self.assertEqual(len(self.requests), 1, '创建验证码请求不得静默重试')

    def test_tls_failure_classified_and_not_disabled(self):
        def handler(req, timeout):
            raise URLError(ssl.SSLCertVerificationError('certificate verify failed'))

        self.patch_open(handler)
        with self.assertRaises(campus_host.CampusRemoteError) as ctx:
            campus_host.remote('code', {}, '')
        self.assertEqual(ctx.exception.code, 'CAMPUS_TLS')
        self.assertIn('证书', str(ctx.exception))

    def test_timeout_classified_without_retry(self):
        def handler(req, timeout):
            raise URLError(TimeoutError('timed out'))

        self.patch_open(handler)
        with self.assertRaises(campus_host.CampusRemoteError) as ctx:
            campus_host.remote('code', {}, '')
        self.assertEqual(ctx.exception.code, 'CAMPUS_TIMEOUT')
        self.assertEqual(len(self.requests), 1, '超时后不得自动重试，避免重复创建/发信')

    def test_bad_json_classified(self):
        self.patch_open(lambda req, t: FakeResponse(b'not-json'))
        with self.assertRaises(campus_host.CampusRemoteError) as ctx:
            campus_host.remote('code', {}, '')
        self.assertEqual(ctx.exception.code, 'CAMPUS_BAD_RESPONSE')

    def test_missing_endpoint_is_config_error(self):
        campus_host.BASE = 'CAMPUS_ENDPOINT'
        self.patch_open(lambda req, t: (_ for _ in ()).throw(AssertionError('must not open')))
        with self.assertRaises(campus_host.CampusRemoteError) as ctx:
            campus_host.remote('code', {}, '')
        self.assertEqual(ctx.exception.code, 'CAMPUS_CONFIG')
        self.assertEqual(self.requests, [])


if __name__ == '__main__':
    unittest.main()
