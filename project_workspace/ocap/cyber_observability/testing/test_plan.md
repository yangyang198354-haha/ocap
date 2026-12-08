<file_header>
<author_agent>test-engineer</author_agent><timestamp>2026-12-08T08:02:39+08:00</timestamp><project_name>ocap_cyber_observability</project_name><version>1.0.0</version><input_files><file>../requirements/user_stories.md</file><file>../architecture/module_design.md</file><file>../development/code_review_report.md</file></input_files><phase>PHASE_07,PHASE_08,PHASE_09</phase><status>APPROVED</status>
</file_header>

## 策略
INCREMENTAL baseline零新增失败。先映射既有context/LangGraph/boundaries/journeys及双端page/stream/restore，再补缺。Python项目venv、test_settings SQLite，外部模型替身；图/ORM/权限/文件IO/双端真实Vue组件不替身。数据为测试UUID/用户/临时目录，无DATA_REQUIRED。所有新Python用例分层tag，JS由既有Vitest发现。

## AC执行映射
|AC|实际执行用例|明确断言|结果|
|---|---|---|---|
|471-01|INT488|实际中房公开业务取数和工具开始结束|PASS|
|471-02|UNIT480/481、INT489|格式契约置信类别及最多一次纠正|PASS|
|471-03|既有journeys E002及路由澄清用例|真实澄清/无证据与错误分类|PASS|
|472-01|UNIT482、INT487|误识别身份词→完整Job图审核SSE发布|PASS|
|472-02|UNIT483、既有隐私边界|号码/无来源姓名拒绝|PASS|
|473-01|INT487、E2E480、双端组件新增|实际阶段先于正文、子任务展示|PASS|
|473-02|双端cyber_observability.spec.js|初始无伪造事件|PASS|
|474-01|E2E480、双端归约|文件SQLite真实并行及依赖/task工具归属|PASS|
|474-02|既有LangGraph INT472/478|跳过与继续分支真实执行|PASS|
|475-01|INT490/492、双端组件新增|完成任务保留、失败展开/诊断号|PASS|
|475-02|既有双端页面/取消/INT492|区别终态与取消不续发|PASS|
|476-01|双端新增归约、既有cyber_v2_restore/stream|去重隔离及会话恢复/传输错序检查|PASS|
|476-02|INT491/492、双端恢复|失效租约/取消及迟到锁定|PASS|
|477-01|INT487/490|管理员时间线和失败位置|PASS|
|477-02|INT487、既有boundaries契约/权限|普通用户403及跨用户ACL|PASS|
|478-01|INT488/495、E2E480|图工具到NDJSON关联、游标恢复|PASS|
|478-02|INT491/494、既有取消/预算/attempt用例|租约和安全IO告警|PASS|
|479-01|UNIT480/481、INT489/490|安全原因码与步骤|PASS|
|479-02|UNIT484/485/487、INT489/494|恶意嵌套不泄漏及异常正文不写日志|PASS|
|480-01|INT487/493、E2E481|同诊断ID/旧默认及0006往返|PASS|
|480-02|INT493/494、既有boundaries|到期不可读/导出及跨用户拒绝|PASS|
|481-01|UNIT483-485/487、INT489/490、既有隐私E005|审核前零delta/原文不进过程|PASS|
|481-02|三层及双端全量|零新增失败|PASS|
|481-03|UNIT486/488、INT491/494/495、E2E481|30天/64MiB容量、终态上限、游标/清理|PASS|

位置：U在backend/tests/unit/test_cyber_observability.py，I在integration同名文件；E在e2e同名文件及两个cyber_observability_*runner。双端新增cyber_observability.spec.js及cyber_page.spec.js末尾真实挂载；其余命名指相同目录既有文件。新9unit+9integration+2E2E=20；后台基线1517→1537。Web与mini各新增2（归约+组件）。

## 故事覆盖
|US|已执行旅程/补充用例|
|---|---|
|445|INT488/489、UNIT480/481|
|446|INT487、UNIT482/483|
|447|E2E480、双端组件|
|448|E2E480、双端归约|
|449|INT490/492、双端组件|
|450|INT491/492、双端恢复/stream|
|451|INT487/490|
|452|INT488/494/495、UNIT486/488|
|453|INT489/490、UNIT484/485/487|
|454|INT487/493、E2E481|

critical path口径为替代：多步应用API/Job/图/日志旅程联合真实Vue组件与归约，并非浏览器/微信真机。10/10故事有已执行用例；完整API/Job自介、业务取数审计日志、路由失败、审核失败、取消闭合、真实Send、迁移往返7条选定旅程7/7通过。UI未做微信设备/浏览器视觉验收。

## 人工边界
真实模型质量、微信真机/麦克风与浏览器视觉未执行；离线功能证据不能替代上述人工结论。新断流带帧自动重连的网络组合仅通过既有解析/恢复及同归约验证，未声称全网络故障矩阵穷尽。最后测试修改2026-12-08T07:59:17+08:00，随后unit/integration已完整重跑；E2E测试自07:54起未改，本层实跑在后。

## 历史与边界
D001 unit334=331pass+1error方法+2skip，TCUNIT485四子错误DEF480；D002 unit335=333pass+2skip，7定向集成6pass1fail，DEF481原INT492取消未闭合任务。D002被中断未产出最终报告/XML，不冒称其已完整执行。C002/C003修复后本轮原断言不变转PASS。两处既有测试仅PM授权调整ROUTE_UNRESOLVED和过滤process，原零delta/隐私/FAILED断言保留。无产品/记忆/配置更改，无网络/真实模型/部署。
