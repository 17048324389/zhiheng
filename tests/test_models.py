"""AI 模块离线单元测试。用 mock 替换 agents.remote，全程无真实网络与密钥。"""
import io, json, os, pathlib, sys, urllib.error, unittest
from unittest.mock import patch, Mock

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
                self.assertIn('暂时不可用',learning.tutor('特朗普是谁',{},'')['text'])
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
    def test_no_tag_greeting(self):
        with patch.dict(os.environ, EMPTY_ENV):
            out = learning.tutor('你好', {}, '')
        self.assertIn('你好', out['text'])

    def test_general_question_without_model(self):
        groups = make_groups()
        with patch.dict(os.environ, EMPTY_ENV, clear=True):
            for tag, ref in [('', ''), (next(iter(groups)), ''), ('', '整卷错题')]:
                answer = learning.tutor('特朗普是谁', groups, tag, paper_ref=ref)['text']
                self.assertIn('本地模式', answer)
                self.assertNotRegex(answer, '错题|考试|复习|试卷')
            self.assertEqual(learning.tutor('第1题为什么错', {}, '', paper_ref='试卷资料')['text'], '试卷资料')

    def test_general_question_online(self):
        with patch.dict(os.environ, CHAT_ENV, clear=True), patch('agents.remote', return_value=chat_resp('回答')) as send:
            learning.tutor('特朗普是谁', {}, '', paper_ref='整卷错题')
            self.assertEqual(send.call_args.args[2]['messages'][-1]['content'], '特朗普是谁')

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

    def test_tutor_uses_turns(self):
        with patch.dict(os.environ, CHAT_ENV), patch('agents.remote',return_value=chat_resp('好')) as send:
            learning.tutor('再举个例子',{},'',[['什么是活动？','一种界面组件']])
            messages=send.call_args.args[2]['messages']
            self.assertEqual([m['role'] for m in messages],['system','user','assistant','user'])
            self.assertIn('再举个例子',messages[-1]['content'])

    def test_identity_does_not_echo_exercise(self):
        with patch('agents.remote') as send:
            for q in ('你是谁','你好，学衡，你是谁？','你叫什么名字呀？'):
                answer=learning.tutor(q,make_groups(),'Activity 生命周期',[['Intent','putExtra']])['text']
                self.assertTrue(answer.startswith('我是学衡'))
                self.assertNotIn('Intent',answer)
            send.assert_not_called()

    def test_unrelated_prompt_keeps_exercise_private(self):
        with patch.dict(os.environ, CHAT_ENV),patch('agents.remote',return_value=chat_resp('回答')) as send:
            learning.tutor('为什么天空是蓝色的？',make_groups(),'Activity 生命周期')
            messages=send.call_args.args[2]['messages']
            self.assertEqual(messages[-1]['content'],'为什么天空是蓝色的？')
            self.assertNotIn('Intent',messages[0]['content'])

    def test_tutor_rejects_invalid_history(self):
        for data in ([['问','答']]*7,[{'role':'system'}],[['问',None]]):
            with self.assertRaises(ValueError):
                learning.tutor('追问',{},'',data)

    def test_avatar_branch(self):
        groups = make_groups()
        payload = {'text': '数字人回复', 'video_url': 'https://x/v.mp4'}
        with patch.dict(os.environ, AVATAR_ENV), patch('agents.remote', return_value=payload):
            out = learning.tutor('讲解', groups, next(iter(groups)))
        self.assertEqual(out['text'], '数字人回复')
        self.assertEqual(out['video'], 'https://x/v.mp4')


class TestMistakesUnanswered(unittest.TestCase):
    def _groups(self, answers):
        qs = QUESTIONS[:len(answers)]
        rows = [dict(id=1, title='测验', qs=json.dumps(qs, ensure_ascii=False),
                     answers=json.dumps(answers))]
        def sql(query, params=()):
            return rows
        return learning.mistakes(sql, 'student@dlmu.edu.cn')

    def test_all_unanswered(self):
        g = self._groups([None, None])
        self.assertEqual(len(g), 2)
        self.assertTrue(all(item['choice'] is None for items in g.values() for item in items))

    def test_partial_unanswered(self):
        g = self._groups([None, QUESTIONS[1]['answer']])
        self.assertEqual(len(g), 1)
        self.assertIsNone(next(iter(g.values()))[0]['choice'])

    def test_mixed_wrong_and_unanswered(self):
        g = self._groups([None, 1])
        self.assertEqual(len(g), 2)
        choices = [item['choice'] for items in g.values() for item in items]
        self.assertIn(None, choices)
        self.assertIn(1, choices)

    def test_normal_wrong_answers(self):
        g = self._groups([0, 1])
        self.assertEqual(len(g), 2)
        self.assertTrue(all(item['choice'] is not None for items in g.values() for item in items))

    def test_all_correct_empty(self):
        g = self._groups([QUESTIONS[0]['answer'], QUESTIONS[1]['answer']])
        self.assertEqual(g, {})


class TestNullChoiceLearning(unittest.TestCase):
    def test_choice_text_helper(self):
        q = QUESTIONS[0]
        self.assertEqual(learning.choice_text(q, None), '未作答')
        self.assertEqual(learning.choice_text(q, 0), q['options'][0])

    def test_local_lesson_unanswered(self):
        groups = make_groups(choice=None)
        tag = next(iter(groups))
        lesson = learning.local_lesson(tag, groups[tag])
        self.assertEqual(len(lesson['branches']), 4)
        self.assertIn('未作答', lesson['lecture'])
        self.assertIn('该题未作答', lesson['lecture'])
        self.assertEqual(lesson['branches'][1]['detail'], '未作答')
        self.assertNotIn('你选择了', lesson['lecture'])

    def test_local_lesson_wrong_answer(self):
        groups = make_groups(choice=0)
        tag = next(iter(groups))
        lesson = learning.local_lesson(tag, groups[tag])
        self.assertIn('你选择了', lesson['lecture'])

    def test_practice_local_unanswered(self):
        groups = make_groups(choice=None)
        tag = next(iter(groups))
        out = learning.practice(groups, tag, False, {})
        self.assertEqual(len(out), 1)

    def test_practice_model_unanswered(self):
        groups = make_groups(choice=None)
        tag = next(iter(groups))
        different = dict(QUESTIONS[1], title='全新情境变式题', tag=tag)
        with patch.dict(os.environ, CHAT_ENV), patch('agents.remote',
                return_value=chat_resp(json.dumps([different], ensure_ascii=False))):
            out = learning.practice(groups, tag, True, {})
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]['tag'], tag)

    def test_create_lesson_unanswered(self):
        groups = make_groups(choice=None)
        tag = next(iter(groups))
        obj = dict(lecture='讲义', branches=[dict(label='概念', detail='说明')] * 3, script='分镜')
        captured = []
        def fake_remote(*a):
            captured.append(a)
            if len(captured) == 1:
                return chat_resp('诊断：含未作答')
            return chat_resp(json.dumps(obj, ensure_ascii=False))
        with patch.dict(os.environ, CHAT_ENV), patch('agents.remote', side_effect=fake_remote):
            out = learning.create_lesson(tag, groups[tag])
        self.assertEqual(out['source'], 'AI 生成 · 请核对')
        first_prompt = captured[0][2]['messages'][0]['content']
        self.assertIn('未作答', first_prompt)


class FakeResponse:
    def __init__(self, raw):
        self.raw = raw
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False
    def read(self):
        return self.raw


def http_error(code):
    return urllib.error.HTTPError('https://example.com', code, 'err', {}, io.BytesIO(b''))


class TestRemoteErrors(unittest.TestCase):
    URL = 'https://example.com/chat'

    def test_rate_limit(self):
        with patch('urllib.request.urlopen', side_effect=http_error(429)):
            with self.assertRaisesRegex(ValueError, '限流'):
                agents.remote(self.URL, 'k', {})

    def test_unauthorized(self):
        with patch('urllib.request.urlopen', side_effect=http_error(401)):
            with self.assertRaisesRegex(ValueError, '密钥'):
                agents.remote(self.URL, 'k', {})

    def test_forbidden(self):
        with patch('urllib.request.urlopen', side_effect=http_error(403)):
            with self.assertRaisesRegex(ValueError, '密钥'):
                agents.remote(self.URL, 'k', {})

    def test_server_error(self):
        with patch('urllib.request.urlopen', side_effect=http_error(500)):
            with self.assertRaisesRegex(ValueError, '500'):
                agents.remote(self.URL, 'k', {})

    def test_url_error(self):
        with patch('urllib.request.urlopen', side_effect=urllib.error.URLError('down')):
            with self.assertRaisesRegex(ValueError, '超时或网络'):
                agents.remote(self.URL, 'k', {})

    def test_timeout(self):
        with patch('urllib.request.urlopen', side_effect=TimeoutError()):
            with self.assertRaisesRegex(ValueError, '超时或网络'):
                agents.remote(self.URL, 'k', {})

    def test_bad_json(self):
        with patch('urllib.request.urlopen', return_value=FakeResponse('坏数据'.encode('utf-8'))):
            with self.assertRaisesRegex(ValueError, '无法解析'):
                agents.remote(self.URL, 'k', {})

    def test_success(self):
        with patch('urllib.request.urlopen',
                   return_value=FakeResponse(json.dumps({'ok': 1}).encode())):
            self.assertEqual(agents.remote(self.URL, 'k', {}), {'ok': 1})


class TestChatErrors(unittest.TestCase):
    def test_whitespace_content(self):
        with patch('agents.remote', return_value=chat_resp('   ')):
            with self.assertRaisesRegex(ValueError, '空内容'):
                agents.chat('p')

    def test_none_content(self):
        with patch('agents.remote', return_value=chat_resp(None)):
            with self.assertRaisesRegex(ValueError, '空内容'):
                agents.chat('p')

    def test_empty_choices(self):
        with patch('agents.remote', return_value={'choices': []}):
            with self.assertRaisesRegex(ValueError, '结构异常'):
                agents.chat('p')

    def test_missing_message(self):
        with patch('agents.remote', return_value={'choices': [{}]}):
            with self.assertRaisesRegex(ValueError, '结构异常'):
                agents.chat('p')

    def test_missing_choices_key(self):
        with patch('agents.remote', return_value={}):
            with self.assertRaisesRegex(ValueError, '结构异常'):
                agents.chat('p')


class TestVideoRequery(unittest.TestCase):
    def test_unavailable_then_requery_keeps_task(self):
        mock_remote = Mock(return_value={'status': 'succeeded', 'content': {}})
        with patch.dict(os.environ, VIDEO_ENV), patch('agents.remote', mock_remote):
            first = agents.video('脚本', 'task-1')
            second = agents.video('脚本', 'task-1')
        self.assertEqual(first['status'], 'unavailable')
        self.assertEqual(second['status'], 'unavailable')
        self.assertEqual(mock_remote.call_count, 2)
        for call in mock_remote.call_args_list:
            self.assertIn('task-1', call.args[0])


class TestVideoCreateErrors(unittest.TestCase):
    def _create(self, side_effect=None, ret=None):
        if side_effect is not None:
            patched = patch('agents.remote', side_effect=side_effect)
        else:
            patched = patch('agents.remote', return_value=ret)
        with patch.dict(os.environ, VIDEO_ENV), patched:
            return agents.video('脚本', None)

    def test_401_failed(self):
        with self.assertRaises(agents.VideoCreateFailed) as ctx:
            self._create(side_effect=agents.ModelError('AUTH_FAILED', '密钥无效'))
        self.assertEqual(ctx.exception.code, 'VIDEO_CREATE_FAILED')

    def test_403_failed(self):
        with self.assertRaises(agents.VideoCreateFailed):
            self._create(side_effect=agents.ModelError('AUTH_FAILED', '无权限'))

    def test_402_failed(self):
        with self.assertRaises(agents.VideoCreateFailed):
            self._create(side_effect=agents.ModelError('INSUFFICIENT_BALANCE', '余额不足'))

    def test_429_failed(self):
        with self.assertRaises(agents.VideoCreateFailed):
            self._create(side_effect=agents.ModelError('RATE_LIMITED', '限流'))

    def test_http_creation_status(self):
        for code in (401, 429, 408, 500, 504):
            expected = agents.VideoCreateFailed if code in (401, 429) else agents.VideoCreateUnknown
            with self.subTest(code=code), patch.dict(os.environ, VIDEO_ENV), patch(
                    'urllib.request.urlopen', side_effect=http_error(code)):
                with self.assertRaises(expected):
                    agents.video('测试脚本')

    def test_timeout_unknown(self):
        with self.assertRaises(agents.VideoCreateUnknown) as ctx:
            self._create(side_effect=agents.ModelError('NETWORK_ERROR', '超时'))
        self.assertEqual(ctx.exception.code, 'VIDEO_CREATE_UNKNOWN')

    def test_bad_response_unknown(self):
        with self.assertRaises(agents.VideoCreateUnknown):
            self._create(side_effect=agents.ModelError('BAD_RESPONSE', '无法解析'))

    def test_raw_url_error_unknown(self):
        with self.assertRaises(agents.VideoCreateUnknown):
            self._create(side_effect=urllib.error.URLError('down'))

    def test_return_list_unknown(self):
        with self.assertRaises(agents.VideoCreateUnknown):
            self._create(ret=[])

    def test_return_text_unknown(self):
        with self.assertRaises(agents.VideoCreateUnknown):
            self._create(ret='x')

    def test_missing_id_unknown(self):
        with self.assertRaises(agents.VideoCreateUnknown):
            self._create(ret={})

    def test_empty_id_unknown(self):
        with self.assertRaises(agents.VideoCreateUnknown):
            self._create(ret={'id': ''})

    def test_illegal_id_unknown(self):
        with self.assertRaises(agents.VideoCreateUnknown):
            self._create(ret={'id': 'bad id!!'})

    def test_valid_id(self):
        self.assertEqual(self._create(ret={'id': 'task-9'}), 'task-9')


class TestVideoQueryStates(unittest.TestCase):
    def _query(self, payload=None, side_effect=None):
        if side_effect is not None:
            patched = patch('agents.remote', side_effect=side_effect)
        else:
            patched = patch('agents.remote', return_value=payload)
        with patch.dict(os.environ, VIDEO_ENV), patched:
            return agents.video('脚本', 'task-1')

    def test_unknown_status_unavailable(self):
        self.assertEqual(self._query({'status': 'weird', 'content': {}})['status'], 'unavailable')

    def test_empty_status_unavailable(self):
        self.assertEqual(self._query({'content': {}})['status'], 'unavailable')

    def test_query_not_object(self):
        self.assertEqual(self._query(payload=[])['status'], 'unavailable')

    def test_query_model_error_raises(self):
        with self.assertRaises(ValueError):
            self._query(side_effect=agents.ModelError('AUTH_FAILED', '密钥'))

    def test_query_raw_url_error_raises(self):
        with self.assertRaises(ValueError):
            self._query(side_effect=urllib.error.URLError('down'))

    def test_submitted_state(self):
        self.assertEqual(self._query({'status': 'submitted', 'content': {}})['status'], 'submitted')


class TestQuestionQuality(unittest.TestCase):
    def test_duplicate_titles_detected(self):
        q1 = dict(Q)
        q2 = dict(Q, answer=1)
        self.assertEqual(agents.duplicate_titles([q1, q2]), [2])

    def test_normalize_ignores_space_punct(self):
        q1 = dict(Q)
        q2 = dict(Q, title=Q['title'] + '  ，！')
        self.assertEqual(agents.duplicate_titles([q1, q2]), [2])

    def test_check_duplicate_raises(self):
        q1 = dict(Q)
        q2 = dict(Q, answer=1)
        with self.assertRaisesRegex(ValueError, '重复题干'):
            agents.check([q1, q2])

    def test_check_distinct_titles_pass(self):
        q1 = dict(QUESTIONS[0])
        q2 = dict(QUESTIONS[1])
        self.assertEqual(len(agents.check([q1, q2])), 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
