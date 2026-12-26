# jing 棒交接 · AI 出题、学习资料与视频服务

## 变更摘要

- 新增健壮的模型 JSON 解析：自动剥离 Markdown 代码块（```json 或裸围栏），按字符串感知的括号匹配定位最外层数组/对象，兼容前后解释文字。
- 出题与重练结果校验：空结果、损坏 JSON、题量不符均返回可读错误，引导改用题库或手动录题；解析结果统一通过 `check()` 校验（tag、title、4 个不重复选项、0–3 整数 answer、why）。
- 错题数据最小化：只外发知识点、题干、选项、正确答案、解析与误选，不含邮箱、班级。
- 视频状态机：覆盖 submitted、queued、running、succeeded、failed、expired、cancelled（canceled 自动归一）与网络超时；成功仅返回 HTTPS URL，查询不重复创建、无确认不提交。
- 学衡保留数字人 → 文本模型 → 本地规则的降级链，外部 video_url 经服务端转换。实时口型与语音流留待下一版。

## 依赖

运行主服务仅用 Python 3.12 标准库，无新增运行时依赖。测试依赖见 requirements-dev.txt，全部离线 mock，不发起真实网络请求。

## 配置检查顺序（不填真实值）

CHAT_URL → CHAT_MODEL → CHAT_KEY → ARK_KEY → SEEDANCE_MODEL。演示模式下这些密钥会被清空，不真实调用。

## 接口与脱敏示例（同源 POST，JSON）

POST /lesson
```json
{"lesson":{"lecture":"……","branches":[{"label":"概念","detail":"……"}],"script":"……","source":"本地整理"},"hasTask":false}
```
AI 讲义的 source 为「AI 生成 · 请核对」，并带 diagnosis；branches 为 3–6 个 label/detail 节点。

POST /video
```json
{"status":"queued","url":""}
```
成功时 `{"status":"succeeded","url":"https://example.com/v.mp4"}`；首次确认提交返回 `{"status":"submitted"}`。

POST /practice
```json
{"qs":[{"tag":"Activity 生命周期","title":"……","options":["……"],"answer":1,"why":"……"}]}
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

## 测试结果

- test_models.py：45 个用例全部通过，覆盖解析、校验、视频状态机与降级链的成功/失败分支。
- tests/school.py：SCHOOL PASS，无回归。

## 未通过项与限制

- 全部为 mock 离线测试，未真实调用文本模型、Seedance 与数字人，真实联调由组长在配置密钥后执行。
- 未实现永久视频存储、实时口型与语音流；视频地址为供应商临时地址。

## 下一棒注意事项

- 字段名与路由保持不变，可直接按上述结构渲染；模型异常时展示错误与重试，禁止内置假成功。
- 用 lesson.source 区分本地与 AI 来源；视频需按 status 区分排队、运行、成功、失败等态，成功再显示 url。
