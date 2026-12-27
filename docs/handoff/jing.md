# jing 棒交接 · AI 出题、学习资料与视频服务

## 变更摘要

- 未作答（null）兼容：所有学生答案下标访问均兼容 `choice=None`，未作答统一显示「未作答」，不再把 None 当作下标；未作答题目正常进入错题复盘、知识图谱、AI 讲义与针对性练习。
- AI 诊断纪律：明确区分「答错」与「未作答」，未作答可能因时间不足或跳题，不臆断学生选择了错误选项或完全未掌握，只分析题目本身涉及的知识。
- 模型异常可读处理：限流（HTTP 429）、密钥无效（401/403）、余额不足（402）、网络超时、返回空文本、结构缺失、JSON 不完整均转为带稳定 `code` 的 `ModelError`（继承 ValueError）与中文提示，不再冒泡成通用 502，服务端可据 code 识别。
- 健壮的模型 JSON 解析：自动剥离 Markdown 代码块，按字符串感知的括号匹配定位最外层数组/对象；空结果、损坏 JSON、题量不符返回可读错误，统一通过 `check()` 校验。
- 出题质量门：`check()` 新增重复题干拦截（题干归一化后比较，忽略空白与标点），`audit()` 增强审题提示，覆盖知识准确性、歧义、选项互斥、干扰项与答案分布；题目必须经教师预览确认后才发布。
- 错题数据最小化：只外发知识点、题干、选项、正确答案、解析与误选，不含邮箱、班级等真实身份信息。
- 视频创建二分：明确拒绝（401/403/402/429 等明确拒绝，408 与 5xx 需核实）抛 `VideoCreateFailed`（VIDEO_CREATE_FAILED）；超时、中断、缺有效编号抛 `VideoCreateUnknown`（VIDEO_CREATE_UNKNOWN），禁止自动重复创建。
- 视频状态机：覆盖 submitted、queued、running、succeeded、failed、unknown、expired、cancelled（canceled 自动归一）、unavailable；缺有效地址时保留原任务、只查询，不自动创建收费任务。
- 学衡保留数字人 → 文本模型 → 本地规则的降级链，外部 video_url 经服务端转换；在线异常时降级并加「在线服务暂不可用 · 本地复习」前缀。

## 新增文件

- `manual_model_check.py`：需手动运行的本地联调脚本，使用虚构错题调用 agents 与 learning，不依赖真实邮箱、数据库，不包含密钥；未配置时自动跳过在线部分。
- `docs/model-flow.md`：Mermaid 调用时序图，区分本地规则、真实模型、模拟测试与未实现数字人。

## 依赖

运行主服务仅用 Python 3.12 标准库，无新增运行时依赖。测试依赖见 requirements-dev.txt，单元测试全程离线 mock，不发起真实网络请求。

## 配置检查顺序（不填真实值）

CHAT_URL → CHAT_MODEL → CHAT_KEY → ARK_KEY → SEEDANCE_MODEL。演示模式下这些密钥会被清空、不真实调用；真实联调以校园版（非 demo）启动。

## 异常错误码（ModelError.code，服务端与前端按 code 判断）

| code | 触发场景 | 视频创建归类 |
|---|---|---|
| AUTH_FAILED | HTTP 401/403，密钥无效或无权限 | VIDEO_CREATE_FAILED |
| INSUFFICIENT_BALANCE | HTTP 402，余额不足 | VIDEO_CREATE_FAILED |
| RATE_LIMITED | HTTP 429，触发限流 | VIDEO_CREATE_FAILED |
| RESULT_UNCERTAIN | HTTP 408 或 5xx | VIDEO_CREATE_UNKNOWN |
| HTTP_ERROR | 其他 HTTP 状态码错误 | VIDEO_CREATE_FAILED |
| NETWORK_ERROR | 超时、连接中断 | VIDEO_CREATE_UNKNOWN |
| BAD_RESPONSE | 返回内容无法解析 | VIDEO_CREATE_UNKNOWN |
| INVALID_TASK / VIDEO_QUERY_UNAVAILABLE | 任务号非法、查询失败 | 查询返回 unavailable，不删号 |

视频创建成功只返回匹配 `[a-zA-Z0-9_-]+` 的任务编号字符串；返回非对象、缺 id、空 id、非法 id 均按 VIDEO_CREATE_UNKNOWN 处理。

## 接口与脱敏示例（同源 POST，JSON）

POST /lesson
```json
{"lesson":{"lecture":"……","branches":[{ "label":"概念","detail":"……"}],"script":"……","source":"本地整理"},"hasTask":false}
```
AI 讲义的 source 为「AI 生成 · 请核对」，并带 diagnosis；branches 为 3–6 个 label/detail 节点。

POST /video
```json
{"status":"queued","url":""}
```
成功时 `{"status":"succeeded","url":"https://example.com/v.mp4"}`；缺播放地址返回 `{"status":"unavailable","url":""}` 并保留任务；首次确认提交返回 `{"status":"submitted"}`。创建被拒绝返回 `{"status":"failed","code":"VIDEO_CREATE_FAILED"}`，结果不确定返回 `{"status":"unknown","code":"VIDEO_CREATE_UNKNOWN"}`，后者禁止自动重复创建。

POST /practice
```json
{"qs":[{"tag":"……","title":"……","options":["……"],"answer":1,"why":"……"}]}
```

POST /tutor
```json
{"text":"……","video":""}
```
数字人可用时附带 `video`（HTTPS）。

任一失败分支返回 HTTP 400/502，响应体为 `{"error":"可定位原因的中文提示"}`。

## 复现步骤

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m unittest discover -s tests -p "test_models.py"
.venv\Scripts\python.exe tests\school.py
```
真实联调（需本机已配置文本模型）：
```
.venv\Scripts\python.exe manual_model_check.py
```

## 测试结果（实测）

- test_models.py：97 个用例全部通过，覆盖解析、校验、未答项、模型异常错误码、视频创建二分、查询状态机与降级链的成功/失败分支。
- tests/school.py：SCHOOL PASS，无回归。
- 多 Agent 各阶段职责、输入输出与调用顺序见 `docs/model-flow.md`。
- 真实模型联调（THUDM/GLM-4-9B-0414）：问答约 1.7s、单题约 3.4s、教师 3 题约 8.4s、AI 讲义约 12～13s、学衡约 2.5s、AI 变式约 6.4s，均返回合法结构。

## 联调中发现的问题

- 原定 Qwen/Qwen2.5-7B-Instruct 在实测时段服务端持续读取超时（60～120s 无响应），同账号其他模型正常，判断为免费模型排队拥塞，经确认改用 GLM-4-9B。
- 教师 3 题人工审核发现部分题目存在知识瑕疵（如「流式布局」答案给 LinearLayout 不严谨），印证小模型题目须教师人工复核，系统已用「AI 生成 · 请核对」与 audit 提示。
- AI 变式偶发返回不完整 JSON，被解析层拦截，重试后成功。

## 未通过项与限制

- 真实 Seedance 视频与数字人（AVATAR）尚未在本机联调，费用与权限由组长统一核对；当前视频仅提交接口与离线模拟。
- 未实现永久视频存储、实时口型与语音流；视频地址为供应商临时地址。

## 下一棒注意事项

- 字段名与路由保持不变，可直接按上述结构渲染；模型异常时展示错误与重试，禁止内置假成功。
- 用 lesson.source 区分本地与 AI 来源；视频需按 status 区分排队、运行、成功、失败等态，成功再显示 url。
- 未作答项展示「未作答」，不要用 null 直接做选项下标。
