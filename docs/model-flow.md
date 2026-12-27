# 知衡 AI 模型调用时序图（feat/models-v2）

本文件用 Mermaid 时序图说明 AI 学习模块的调用关系，并明确区分四类路径：

| 标记 | 含义 | 当前状态 |
|---|---|---|
| 本地规则 | 无密钥、断网或异常时使用本机讲义与关键词规则 | 已实现，默认保底 |
| 真实模型 | 通过 HTTPS 调用硅基流动 GLM-4-9B 文本模型、方舟 Seedance | 文本已真实联调；视频在组长机联调 |
| 模拟测试 | 单元测试用 mock 替换外部调用，无网络无密钥 | 已实现，97 项离线测试 |
| 未实现数字人 | AVATAR 独立数字人接口 | 接口已适配，当前未配置、未启用 |

## 图 1：学衡 tutor 能力选择与异常降级

学生在「学衡」提问时，服务端按“数字人 → 文本模型 → 本地规则”的顺序选择可用能力；任一在线环节出错都降级到本地并加前缀，不会静默切换到另一条计费接口。

```mermaid
sequenceDiagram
    participant S as 学生
    participant W as 前端
    participant V as server.py
    participant L as learning.py
    participant A as agents.py
    participant D as 数字人(未实现)
    participant M as 文本模型(硅基流动)
    S->>W: 输入问题
    W->>V: POST /tutor
    V->>L: tutor(message,groups,tag)
    alt 配置数字人(未实现)
        L->>D: remote(AVATAR_URL)
        D-->>L: text 与 video
    else 配置文本模型(真实模型)
        L->>A: chat(prompt)
        A->>M: HTTPS 请求
        M-->>A: 模型回复
        A-->>L: 文本
    else 无密钥(本地规则)
        L->>L: 关键词或本地讲义
    end
    Note over L: 在线异常时捕获错误并降级，回复加“在线服务暂不可用·本地复习”
    L-->>V: 回复
    V-->>W: JSON
    W-->>S: 展示，可朗读
```

## 图 2：真实出题、AI 讲义与针对性练习

教师真实出题、学生请求 AI 讲义和变式练习均经由 agents 统一发起外部请求，返回结果先做结构校验再入库或展示。

```mermaid
sequenceDiagram
    participant T as 教师或学生
    participant V as server.py
    participant L as learning.py
    participant A as agents.py
    participant M as GLM-4-9B 文本模型
    T->>V: POST /generate
    V->>A: generate(topic,n)
    A->>M: chat(出题提示词)
    M-->>A: JSON 数组
    A->>A: parse_questions 与 check 校验
    A-->>V: 合格题目
    T->>V: POST /lesson 且 ai 为真
    V->>L: create_lesson(tag,items)
    L->>M: chat(学情诊断，区分答错与未作答)
    M-->>L: 诊断
    L->>M: chat(讲义、导图、脚本)
    M-->>L: JSON 对象
    L->>L: 校验导图分支 3 到 6 个
    L-->>V: 讲义与导图
    T->>V: POST /practice
    V->>L: practice(groups,tag,...)
    L->>M: chat(变式练习提示词)
    M-->>L: 新情境题目
    L-->>V: 针对性练习
```

## 图 3：Seedance 视频任务状态机（当前以模拟测试验证）

已有任务号时只允许查询、绝不自动创建收费任务；succeeded 但缺少有效播放地址时返回 unavailable 并保留原任务。真实创建必须显式确认。

```mermaid
sequenceDiagram
    participant S as 学生
    participant V as server.py
    participant A as agents.py
    participant R as Seedance 接口
    S->>V: POST /video
    alt 已有任务号
        V->>A: video(script,task)
        A->>R: 仅查询状态，不创建
        R-->>A: queued、running、succeeded、failed、expired、cancelled
        alt succeeded 但无有效 HTTPS 地址
            A-->>V: unavailable，保留原任务
        else failed 或 expired 或 cancelled
            V->>V: 清除任务号，允许后续重建
        else 正常状态
            A-->>V: 状态与可播放地址
        end
    else 无任务且 confirmed 为真
        V->>A: video(script)
        A->>R: 创建收费任务（不自动重试）
        alt 供应商明确拒绝（401/403/402/429 等明确拒绝，408 与 5xx 需核实）
            A-->>V: VideoCreateFailed，code=VIDEO_CREATE_FAILED
            V-->>S: failed，可检查配置或额度后重新确认
        else 超时/中断/缺有效编号
            A-->>V: VideoCreateUnknown，code=VIDEO_CREATE_UNKNOWN
            V-->>S: unknown，禁止自动重复创建，需人工核实
        else 正常返回
            R-->>A: 任务 id，经格式校验后返回
        end
    end
    Note over S,R: 本机用 mock 模拟缺地址、失败、过期、取消、限流与超时；真实联调在组长机核对费用后进行
```

## 图 4：单元测试如何用 mock 做离线模拟

测试通过 patch 把 agents.remote 替换为 mock 替身，返回虚构响应或抛出指定异常，全程无网络、无密钥、无真实学生资料。

```mermaid
sequenceDiagram
    participant U as 测试运行器
    participant X as test_models.py
    participant C as agents 与 learning
    participant K as mock 替身
    U->>X: 运行 unittest
    X->>K: patch remote 为虚构数据或异常
    X->>C: 调用被测函数
    C->>K: 发起调用(被拦截)
    K-->>C: 虚构响应或异常
    C-->>X: 结果
    Note over X,K: 离线、无密钥、无真实学生数据，覆盖正常与异常分支
```

## 多 Agent 职责划分（输入、输出与异常处理）

| 阶段 | 负责模块 | 输入 | 输出 | 异常处理 |
|---|---|---|---|---|
| 错题归集 | learning.mistakes | 试卷题目、答案（可含 null） | 按知识点分组的错题 | null 不当下标，未作答同样入组 |
| 学情诊断 | create_lesson 第 1 次 chat | 题干、选项、答案、误选（含 null） | 诊断文本，区分答错与未作答 | 在线异常向上抛，由调用方降级 |
| 讲义/图谱/分镜 | create_lesson 第 2 次 chat | 诊断与参考解析 | lecture、3～6 个 branches、script | 结构与分支数校验，不符即报错 |
| 本地讲义 | learning.local_lesson | 单个知识点错题 | 本地讲义、分支、脚本 | 纯本地规则，无外部依赖 |
| 变式练习 | learning.practice | 错题组、历史、是否 AI | 1～3 道新情境题 | 重复原题即报错，可降级本地题 |
| 学衡对话 | learning.tutor | 提问、错题组、知识点 | 文本（可带视频） | 在线异常降级本地并加前缀 |
| 视频创建 | agents.video | 讲解脚本 | 经校验的有效任务号 | 明确失败 / 结果不确定二分 |
| 视频查询 | agents._query_video | 任务号 | status、url | 异常归 unavailable，不删任务号 |

**整体调用顺序：** 交卷 → mistakes 错题归集 → local_lesson 本地保底 → 教师确认后 create_lesson（先诊断、再讲义）→ 学生确认后视频创建与轮询 → practice 变式练习；tutor 学衡可在任意阶段答疑。

**统一异常约定：** 模型层异常均为 `ModelError`（继承 ValueError），携带稳定 `code` 与中文 `message`；视频创建明确拒绝抛 `VideoCreateFailed`（VIDEO_CREATE_FAILED），超时/中断/缺编号抛 `VideoCreateUnknown`（VIDEO_CREATE_UNKNOWN）。前端可依据 code 区分状态，不要只匹配中文文案。

## 边界说明

- 数字人（AVATAR）仅在配置工具填入地址与密钥后启用，当前为“未实现/未启用”，不影响文本与本地路径；
- 真实文本调用需在配置工具填入硅基流动接口、模型 ID 与密钥，并以校园版环境运行；演示模式不读取密钥；
- 真实视频调用与费用确认由组长统一处理，本分支只提交接口与模拟测试。
