"""手动模型联调脚本（需显式运行，不会被服务或测试自动调用）。

用途：在不依赖真实邮箱、数据库和真实学生资料的前提下，用虚构错题
验证 agents 与 learning 的本地规则、真实模型调用与异常处理。

运行方式：
    .venv\\Scripts\\python.exe manual_model_check.py
说明：
    1. 离线部分无需密钥，始终执行；
    2. 在线部分仅当配置工具已填入文本模型且以校园版环境运行时才执行，
       会产生真实 API 请求；未配置时自动跳过并给出提示；
    3. 本脚本不读取、不打印任何密钥，输出均为虚构或脱敏内容。
"""
import json
import time
import agents
import learning

# 虚构题目与错题，明确标注，不对应任何真实学生或考试。
FAKE_Q = dict(tag='虚构知识点', title='【虚构】下列说法正确的是？',
              options=['虚构选项甲', '虚构选项乙', '虚构选项丙', '虚构选项丁'],
              answer=1, why='【虚构解析】用于联调的虚构题目，仅验证调用链路。')
# 同一知识点下构造“答错”和“未作答”两条虚构记录。
FAKE_ITEMS = [
    dict(paper=0, exam='虚构测验', number=1, q=FAKE_Q, choice=0),
    dict(paper=0, exam='虚构测验', number=2, q=FAKE_Q, choice=None),
]
FAKE_GROUPS = {'虚构知识点': FAKE_ITEMS}


def show(title):
    print('\n' + '=' * 16 + ' ' + title + ' ' + '=' * 16)


def timed(label, fn):
    start = time.perf_counter()
    result = fn()
    print(f'[{label}] 用时 {time.perf_counter() - start:.2f} 秒')
    return result


def offline_checks():
    show('离线部分（无需密钥）')
    print('未作答选项文本：', learning.choice_text(FAKE_Q, None))
    print('下标 0 选项文本：', learning.choice_text(FAKE_Q, 0))
    unanswered = learning.local_lesson('虚构知识点', [FAKE_ITEMS[1]])
    print('未作答本地讲义含“未作答”：', '未作答' in unanswered['lecture'])
    wrong = learning.local_lesson('虚构知识点', [FAKE_ITEMS[0]])
    print('答错本地讲义含“你选择了”：', '你选择了' in wrong['lecture'])
    local_qs = learning.practice(FAKE_GROUPS, '虚构知识点', False, {})
    print('本地针对性练习数量：', len(local_qs))
    try:
        agents.parse_questions('没有 JSON 的虚构文本')
    except ValueError as exc:
        print('损坏输入被拦截：', exc)


def online_checks():
    show('在线部分（真实模型）')
    ready = agents.ready()
    print('模型就绪状态：', ready)
    if not ready['chat']:
        print('未检测到文本模型配置，跳过真实调用。')
        print('请先用「配置知衡.cmd」填入接口地址、模型 ID 与密钥，并在校园版环境运行本脚本。')
        return
    reply = timed('简单问答', lambda: agents.chat('用一句话介绍 Activity 的 onCreate，限30字。'))
    print('问答摘要：', reply[:80])
    generated = timed('真实出题', lambda: agents.generate('虚构 Android 主题', 1))
    print('出题数量：', len(generated), '；首题知识点：', generated[0]['tag'])
    lesson = timed('AI 讲义', lambda: learning.create_lesson('虚构知识点', FAKE_ITEMS))
    print('讲义来源：', lesson['source'], '；导图分支数：', len(lesson['branches']))
    tutored = timed('学衡对话', lambda: learning.tutor('讲解一下', FAKE_GROUPS, '虚构知识点'))
    print('学衡回复摘要：', tutored['text'][:80])


def main():
    print('手动模型联调开始：所有题目与错题均为虚构数据。')
    offline_checks()
    online_checks()
    show('联调结束')
    print('如在线部分出现限流、空内容或超时，请按界面提示稍后重试，并检查配置。')


if __name__ == '__main__':
    main()
