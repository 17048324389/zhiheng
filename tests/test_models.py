"""AI 模块离线单元测试。用 mock 替换 agents.remote，全程无真实网络与密钥。"""
import json, os, pathlib, sys, urllib.error, unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import agents, learning
from bank import QUESTIONS

EMPTY_ENV = dict(CHAT_KEY='', CHAT_MODEL='', CHAT_URL='', ARK_KEY='',
                 SEEDANCE_MODEL='', AVATAR_URL='', AVATAR_KEY='')
CHAT_ENV = dict(CHAT_KEY='ck', CHAT_MODEL='cm', CHAT_URL='https://example.com/chat',
                ARK_KEY='', SEEDANCE_MODEL='', AVATAR_URL='', AVATAR_KEY='')
VIDEO_ENV = dict(CHAT_KEY='', CHAT_MODEL='', CHAT_URL='', ARK_KEY='ak', SEEDANCE_MODEL='sm',
                 AVATAR_URL='', AVATAR_KEY='')
AVATAR_ENV = dict(CHAT_KEY='', CHAT_MODEL='', CHAT_URL='', ARK_KEY='', SEEDANCE_MODEL='',
                  AVATAR_URL='https://example.com/avatar', AVATAR_KEY='avk')

Q = dict(QUESTIONS[0])
Q_JSON = json.dumps([Q], ensure_ascii=False)
Q_FENCED = '```json\n' + Q_JSON + '\n```'
Q_NOISY = '好的，这是题目：\n```\n' + Q_JSON + '\n```\n请核对。'
Q_GARBLED = '```json\n[{"tag":"x","title":'
Q_EMPTY = '```json\n[]\n```'


def chat_resp(content):
    return {'choices': [{'message': {'content': content}}]}


def make_groups(tag='Activity 生命周期', choice=0):
    q = next(x for x in QUESTIONS if x['tag'] == tag)
    return {tag: [dict(paper=1, exam='阶段测验', number=1, q=q, choice=choice)]}


class TestSliceJson(unittest.TestCase):
    def test_plain_array(self):
        self.assertEqual(json.loads(agents._slice_json(Q_JSON, '[', ']')), [Q])

    def test_fenced_array(self):
        self.assertEqual(json.loads(agents._slice_json(Q_FENCED, '[', ']')), [Q])

    def test_noisy_text(self):
        self.assertEqual(json.loads(agents._slice_json(Q_NOISY, '[', ']')), [Q])

    def test_bracket_inside_string(self):
        q = dict(Q, title='题干含[特殊]符号')
        text = json.dumps([q], ensure_ascii=False)
        self.assertEqual(json.loads(agents._slice_json(text, '[', ']')), [q])

    def test_missing_bracket(self):
        with self.assertRaises(ValueError):
            agents._slice_json('没有任何 JSON', '[', ']')

    def test_unclosed(self):
        with self.assertRaises(ValueError):
            agents._slice_json('[{"a":1}', '[', ']')


class TestParseQuestions(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(agents.parse_questions(Q_JSON), [Q])

    def test_fenced(self):
        self.assertEqual(agents.parse_questions(Q_FENCED), [Q])

    def test_garbled(self):
        with self.assertRaises(ValueError):
            agents.parse_questions(Q_GARBLED)

    def test_empty(self):
        with self.assertRaises(ValueError):
            agents.parse_questions(Q_EMPTY)

    def test_count_mismatch(self):
        with self.assertRaises(ValueError):
            agents.parse_questions(Q_JSON, n=2)

    def test_count_match(self):
        self.assertEqual(agents.parse_questions(Q_JSON, n=1), [Q])


class TestCheck(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(agents.check([dict(Q)]), [Q])

    def test_answer_out_of_range(self):
        q = dict(Q, answer=4)
        with self.assertRaises(ValueError):
            agents.check([q])

    def test_answer_not_int(self):
        q = dict(Q, answer='1')
        with self.assertRaises(ValueError):
            agents.check([q])

    def test_duplicate_options(self):
        q = dict(Q, options=['a', 'a', 'b', 'c'])
        with self.assertRaises(ValueError):
            agents.check([q])

    def test_count_out_of_range(self):
        with self.assertRaises(ValueError):
            agents.check([])

    def test_missing_field(self):
        q = dict(Q)
        del q['why']
        with self.assertRaises(ValueError):
            agents.check([q])


class TestGenerate(unittest.TestCase):
    def test_local_fallback(self):
        with patch.dict(os.environ, EMPTY_ENV):
            result = agents.generate('android', 2)
        self.assertEqual(len(result), 2)

    def test_local_no_match(self):
        with patch.dict(os.environ, EMPTY_ENV):
            with self.assertRaises(ValueError):
                agents.generate('量子力学', 1)

    def test_model_generate(self):
        with patch.dict(os.environ, CHAT_ENV), patch('agents.remote', return_value=chat_resp(Q_FENCED)):
            result = agents.generate('Activity', 1)
        self.assertEqual(result, [Q])


class TestVideo(unittest.TestCase):
    def test_not_configured(self):
        with patch.dict(os.environ, EMPTY_ENV):
            with self.assertRaises(ValueError):
                agents.video('脚本', None)

    def test_create_task(self):
        with patch.dict(os.environ, VIDEO_ENV), patch('agents.remote', return_value={'id': 'task-123'}):
            self.assertEqual(agents.video('脚本', None), 'task-123')

    def test_bad_task_id(self):
        with patch.dict(os.environ, VIDEO_ENV):
            with self.assertRaises(ValueError):
                agents.video('脚本', 'bad id!!')

    def _query(self, payload, expected_status):
        with patch.dict(os.environ, VIDEO_ENV), patch('agents.remote', return_value=payload):
            out = agents.video('脚本', 'task-1')
        self.assertEqual(out['status'], expected_status)

    def test_queued(self):
        self._query({'status': 'queued', 'content': {}}, 'queued')

    def test_running(self):
        self._query({'status': 'running', 'content': {}}, 'running')

    def test_succeeded(self):
        out = None
        with patch.dict(os.environ, VIDEO_ENV), patch('agents.remote',
                return_value={'status': 'succeeded', 'content': {'video_url': 'https://x/v.mp4'}}):
            out = agents.video('脚本', 'task-1')
        self.assertEqual(out['status'], 'succeeded')
        self.assertEqual(out['url'], 'https://x/v.mp4')

    def test_failed(self):
        self._query({'status': 'failed', 'content': {}}, 'failed')

    def test_expired(self):
        self._query({'status': 'expired', 'content': {}}, 'expired')

    def test_canceled_maps_to_cancelled(self):
        self._query({'status': 'canceled', 'content': {}}, 'cancelled')

    def test_non_https_url_dropped(self):
        with patch.dict(os.environ, VIDEO_ENV), patch('agents.remote',
                return_value={'status': 'succeeded', 'content': {'video_url': 'http://x/v.mp4'}}):
            out = agents.video('脚本', 'task-1')
        self.assertEqual(out['url'], '')

    def test_missing_playback(self):
        for content in (None, {}, {'video_url':'https://'}, {'video_url':123}):
            self._query({'status':'succeeded','content':content}, 'unavailable')

    def test_network_error(self):
        with patch.dict(os.environ, VIDEO_ENV), patch('agents.remote',
                side_effect=urllib.error.URLError('timeout')):
            with self.assertRaises(ValueError):
                agents.video('脚本', 'task-1')


class TestReady(unittest.TestCase):
    def test_tutor_timeout(self):
        for env in (CHAT_ENV,dict(AVATAR_URL='https://example.org',AVATAR_KEY='test')):
            with patch.dict(os.environ,env,clear=True), patch('agents.remote',side_effect=TimeoutError) as api:
                self.assertIn('本地复习',learning.tutor('讲解',{},'')['text'])
                api.assert_called_once()

    def test_empty(self):
        with patch.dict(os.environ, EMPTY_ENV):
            r = agents.ready()
        self.assertFalse(r['chat'])
        self.assertFalse(r['video'])

    def test_chat_ready(self):
        with patch.dict(os.environ, CHAT_ENV):
            self.assertTrue(agents.ready()['chat'])


class TestLocalLesson(unittest.TestCase):
    def test_structure(self):
        groups = make_groups(choice=0)
        tag = next(iter(groups))
        lesson = learning.local_lesson(tag, groups[tag])
        self.assertEqual(lesson['source'], '本地整理')
        self.assertEqual(len(lesson['branches']), 4)
        self.assertTrue(lesson['lecture'])
        self.assertTrue(lesson['script'])


class TestCreateLesson(unittest.TestCase):
    def _remote(self, second_content):
        return [chat_resp('诊断结论'), chat_resp(second_content)]

    def test_success(self):
        obj = dict(lecture='讲义', branches=[dict(label='概念', detail='说明')] * 3, script='分镜')
        with patch.dict(os.environ, CHAT_ENV), patch('agents.remote',
                side_effect=self._remote(json.dumps(obj, ensure_ascii=False))):
            out = learning.create_lesson('Activity 生命周期', make_groups()['Activity 生命周期'])
        self.assertEqual(out['source'], 'AI 生成 · 请核对')
        self.assertEqual(out['lecture'], '讲义')
        self.assertEqual(len(out['branches']), 3)

    def test_branches_too_few(self):
        obj = dict(lecture='讲义', branches=[dict(label='概念', detail='说明')] * 2, script='分镜')
        with patch.dict(os.environ, CHAT_ENV), patch('agents.remote',
                side_effect=self._remote(json.dumps(obj, ensure_ascii=False))):
            with self.assertRaises(ValueError):
                learning.create_lesson('Activity 生命周期', make_groups()['Activity 生命周期'])

    def test_missing_script(self):
        obj=dict(lecture='讲义',branches=[dict(label='概念',detail='说明')]*3)
        with patch.dict(os.environ, CHAT_ENV), patch('agents.remote',side_effect=self._remote(json.dumps(obj))):
            with self.assertRaises(ValueError):
                learning.create_lesson('Activity 生命周期',make_groups()['Activity 生命周期'])

    def test_garbled_object(self):
        with patch.dict(os.environ, CHAT_ENV), patch('agents.remote',
                side_effect=self._remote('{"lecture":损坏')):
            with self.assertRaises(ValueError):
                learning.create_lesson('Activity 生命周期', make_groups()['Activity 生命周期'])


class TestPractice(unittest.TestCase):
    def test_local_practice(self):
        groups = make_groups()
        tag = next(iter(groups))
        out = learning.practice(groups, tag, False, {})
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]['tag'], tag)


class TestTutor(unittest.TestCase):
    def test_no_tag_hint(self):
        with patch.dict(os.environ, EMPTY_ENV):
            out = learning.tutor('你好', {}, '')
        self.assertIn('先去考试大厅', out['text'])

    def test_local_practice_hint(self):
        groups = make_groups()
        with patch.dict(os.environ, EMPTY_ENV):
            out = learning.tutor('我想练习', groups, next(iter(groups)))
        self.assertIn('练习', out['text'])

    def test_local_plan_hint(self):
        groups = make_groups()
        with patch.dict(os.environ, EMPTY_ENV):
            out = learning.tutor('给我计划', groups, next(iter(groups)))
        self.assertIn('复习', out['text'])

    def test_local_lesson_fallback(self):
        groups = make_groups()
        with patch.dict(os.environ, EMPTY_ENV):
            out = learning.tutor('讲解一下', groups, next(iter(groups)))
        self.assertTrue(out['text'])

    def test_chat_fallback(self):
        groups = make_groups()
        with patch.dict(os.environ, CHAT_ENV), patch('agents.remote', return_value=chat_resp('文本回答')):
            out = learning.tutor('讲解', groups, next(iter(groups)))
        self.assertEqual(out['text'], '文本回答')

    def test_avatar_branch(self):
        groups = make_groups()
        payload = {'text': '数字人回复', 'video_url': 'https://x/v.mp4'}
        with patch.dict(os.environ, AVATAR_ENV), patch('agents.remote', return_value=payload):
            out = learning.tutor('讲解', groups, next(iter(groups)))
        self.assertEqual(out['text'], '数字人回复')
        self.assertEqual(out['video'], 'https://x/v.mp4')


if __name__ == '__main__':
    unittest.main(verbosity=2)
