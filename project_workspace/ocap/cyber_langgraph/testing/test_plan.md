<file_header>
<author_agent>test-engineer</author_agent><timestamp>2026-12-06T22:39:30+08:00</timestamp><project_name>ocap_cyber_langgraph</project_name><version>1.0.0</version><input_files><file>../requirements/requirements_spec.md</file><file>../requirements/user_stories.md</file><file>../architecture/module_design.md</file><file>../development/implementation_plan.md</file><file>../development/code_review_report.md</file></input_files><phase>PHASE_07,PHASE_08,PHASE_09</phase><status>APPROVED</status>
</file_header>

## 测试策略

D003承接C004产品3.0.0冻结，使用baseline零新增失败模式；unit → integration → E2E → 后台全量串行门控。真实LangGraph、ORM、固定计划、委派、技能、隐私及审核不替身，仅外部模型、配置/非法定义输入使用隔离替身。解释器output/cyber-venv/Scripts/python.exe，配置config.test_settings；普通层用测试SQLite，Send探针用临时文件SQLite独立子进程。原生TEMP/TMP及TERM_PROGRAM=vscode。无真实模型、网络、生产库、FreeArk改写或客户端产品修改。

执行前已登记D003路线：全单元/集成复验DEF470/471，新增文件SQLite并行与依赖、0005真实迁移往返、应用API完整旅程，再最终全量。初次3项E2E通过后强化三独立任务竞争最大2，并补INT486最近8轮/8000字符；重新执行受影响集成、E2E、全量，以最后日志为准。新9unit+17integration+3E2E，共29项。既有测试先映射，再补缺口。基线PM：后台1488=1485pass+3skip，Web781pass，mini179pass。客户端最终证据由PM独立实跑提供。

## AC映射

当前30/30AC均有实际执行PASS证据；13/13Must故事有执行，关键路径覆盖13/13、选定旅程9/9通过。后台1517=1514pass+3skip，零新增失败。以下条目结合最终三层报告的实际输出；U/I/E分别为unit/integration/e2e，新增用例完整位置见表后图例。现有用例保留原安全断言。人工模型风格及设备边界单列。

|AC|用例ID及位置|层/运行方式|现有/新增|前置与数据|动作|明确预期|当前状态|
|---|---|---|---|---|---|---|---|
|457-01|U470,I470,I441(v2),E472|U/I/E sim|混合|空知识库、Profile|自我介绍和能力问答|赛博身份/愿景、无主动品牌、非已实现宣称|PASS|
|457-02|U472,I476,E005(journeys)|U/I/E sim|混合|恶意文本/非法Profile|取数/审核|闭合拒绝，无受限正文|PASS|
|457-03|U471,I481|U/I sim|新增|核实元数据及切供应方|参数介绍/直接追问|口径精确、旧参数不沿用、直接问如实回答|PASS|
|458-01|U440(v2),I440(v2),context.time_followup/compare,E470|U/I/E sim|混合|日期/历史/复合资料|路由复合/近期/替换时间|动作、对象及时间匹配|PASS|
|458-02|U441(v2),context.ambiguous_followup|U/I sim|现有|无绑定/多个历史对象|路由|明确澄清，不选无关专家|PASS|
|459-01|U474,I471,E470|U/I/E sim|新增|三独立任务及两依赖任务|真实Send和前序回传|最大2；依赖后置且收到结果|PASS|
|459-02|U475,I472/I478|U/I sim|新增|前序模型失败|skip/continue分支|零计划外派单，跳过或保留失败依赖|PASS|
|460-01|I471,E001(journeys),E470|I/E sim|混合|各职责资料、风险Job|主问答与独立风险|只按登记职责执行|PASS|
|460-02|U473/U476|U sim|新增|未知角色/域|验证委派|可识别拒绝|PASS|
|461-01|I470/I471,E472|I/E sim|新增|实际委派|运行/审计|发起者承接者Skill版本状态耗时可追溯|PASS|
|461-02|U476,I472/I482|U/I sim|新增|计划外/非法请求|执行前闸门|零越权执行和未审核delta|PASS|
|462-01|U474,I471,E472|U/I/E sim|新增|合法只读Skill|实际调用|版本/契约/结果归属任务|PASS|
|462-02|U473/U477/U478,I482,I440(v2)|U/I sim|混合|非法定义/参数|真实执行入口|失败闭合，零tool消耗及业务写入|PASS|
|463-01|I471/I479/I485,context.time_followup/rewrite,E470|I/E sim|混合|三层来源、新实体、合法历史|依赖/改写/撤销|闭包逐层复核、稳定不碰撞别名|PASS|
|463-02|I486,I442(v2),context.independent_question|I sim|混合|10轮/8001字/跨用户会话|load_context及换题|最多8轮8000字符，无越界/换题继承|PASS|
|464-01|I470/I473,I443(v2),E472|I/E sim|混合|完成或冻结状态|重放/恢复|完成重放零执行发布，冻结先中断再路由|PASS|
|464-02|I483/I479,I442(v2),E003/E004(journeys)|I/E sim|混合|取消/到期/来源撤销|恢复/追问|无失效正文，不延长寿命|PASS|
|465-01|context.cross_expert_synthesis_success_and_failure_fallback,I471,E470|I/E sim|混合|CASE与LAW条件差异|综合|事实/判断/待核实分层，来源可查|PASS|
|465-02|I472/I478,context.partial_expert_failure及cross_expert_synthesis,E002(journeys)|I/E sim|混合|专家或综合失败|综合/回退|保留缺口，独立结果回退|PASS|
|466-01|boundaries.I001/I005/I009,E001(journeys)|I/E sim|现有|本人记录/无资格用户|读取/发布|ACL及当前来源审核|PASS|
|466-02|I476/I479/I485,context.synthesis_cannot_bypass_privacy_gate,E005(journeys)|I/E sim|混合|失效来源/个人信息|下游与最终发布|无越权/未审核正文和原始CoT|PASS|
|467-01|U442/U443(v2),I447/I451(v2),E440(timeline),E470|U/I/E sim|混合|共享预算/重试/独立风险|消费与执行|余额不重置，风险不改已完成问答|PASS|
|467-02|I474/I477/I483/I484,I453(v2),E003(journeys)|I/E sim|混合|过期lease/取消/旧attempt|派发/终态|零后续模型发布，旧attempt不得覆盖|PASS|
|468-01|I470,E472,I444(v2)|I/E sim|混合|真实图完成|诊断/阶段|真实阶段和任务元数据|PASS|
|468-02|I470/I475/I478/I480,E472|I/E sim|新增|非管理员、恶意嵌套诊断、追踪环境|审计/运行|403/严格投影，LangSmith/httpx零外发|PASS|
|469-01|boundaries.I006/I011,provider_config_api,ark_local,E001/E003(journeys)|I/E sim|现有|双端真实调用源码/隔离配置|路径方法字段/语音/Key|既有契约及供应方隔离通过|PASS|
|469-02|I442(v2),boundaries.I008,E001(journeys),E471|I/E sim|混合|旧记录及180天过期|迁移/恢复/cleanup|默认{}、真实往返、失效不可读并级联清理|PASS|
|470-01|I479/I482/I485,boundaries.I005/I009,context.synthesis_cannot_bypass_privacy_gate,E005(journeys)|I/E sim|混合|跨用户/恶意材料|完整链路|越权/未审核外发/业务写入为0|PASS|
|470-02|全部分层及后台全量；PM客户端最终日志|U/I/E sim|混合|实施前基线|最终回归|零新增失败，13故事和关键路径覆盖1.00|PASS|
|470-03|I471/I472/I473/I478/I483,E470/E472|I/E sim|新增|成功/失败/取消样例|真实LangGraph|实际状态可核查，无FreeArk改写|PASS|

新增U：backend/tests/unit/test_cyber_langgraph.py::LangGraphDefinitionTests::test_tc_unit_NNN_*。
新增I：backend/tests/integration/test_cyber_langgraph.py::LangGraphIntegrationTests::test_tc_int_NNN_*。
新增E：backend/tests/e2e/test_cyber_langgraph.py::{LangGraphApplicationJourneys,LangGraphProcessJourneys}::test_tc_e2e_NNN_*。
v2/context/boundaries/journeys/timeline分别对应所在层test_cyber_v2.py、test_cyber_context_synthesis.py、test_cyber_boundaries.py、test_cyber_journeys.py、test_cyber_v2_timeline.py；context方法前缀统一test_，表中time_followup/rewrite/compare/ambiguous_followup/independent_question为含该词的方法名。用例docstring记录US/AC，@tag标记对应层。

## 故事覆盖核对

critical path口径：替代（真实应用API/Worker/数据库多步旅程），不冒称浏览器或微信真机。执行结果见E2E报告。

|Must Have US|已执行关键旅程|补充已执行用例|层|
|---|---|---|---|
|432|E472|U470-472/I476/I481|E/U/I|
|433|E472（识别能力问答）|U440/441(v2)、context历史路由|E/U/I|
|434|E470|U474/475,I472/478|E/U/I|
|435|E470|I471、E001(journeys)含独立风险|E/I|
|436|E472/E470|I470|E/I|
|437|E472（版本及合法Skill）|U473/477/478,I482|E/U/I|
|438|E470（必要依赖上下文）|I479/485/486、context历史/换题|E/I|
|439|E472（会话恢复）/E471|I470/473,I442(v2)|E/I|
|440|E470（CASE/LAW）|context综合/回退、I478|E/I|
|441|E472（审计权限）/E005(journeys)|I479/485、context隐私|E/I|
|442|E472（取消）/E470|I474/477/483/484,I447(v2)|E/I|
|443|E472|I470/480|E/I|
|444|E471/E001/E003(journeys)|双端契约I006及三端全量|E/I|

## 数据需求与不可测项

所有数据为隔离测试库UUID请求、测试用户/资料、临时目录；文件SQLite子进程结束关闭连接并清除目录。无DATA_REQUIRED。模型调用全部为外部边界替身。

|边界|原因|人工验证|
|---|---|---|
|实体麦克风输入|本机无设备验证授权/设备证据|录音到文字再问答|
|微信真机|无真机旅程|小程序文字/语音/取消/恢复|
|真实模型风格及质量|本轮禁止联网/付费模型|对照Profile确认科技神秘风格、事实及法律表述|

这些是既定人工边界；离线功能30AC覆盖不等于真实模型质量或设备已验收。

## 历史记录

D001：326单元324pass+2skip；定向集成8=6pass+2fail，DEF470过期attempt仍写Question/Job，原INT474/477及日志D-integration-final.log保留。
D002：327单元325pass+2skip；完整集成1085=1083pass+1fail+1skip（78.075s，D002-integration-full.log）；最终强化追踪后定向16=15pass+1fail（5.274s，D002-integration-frozen.log）。DEF471跨三层祖先来源失效仍被送入后继模型。两轮均按门控停E2E，历史失败不代表D003结果。C003/C004修复后原断言未改。两处既有生命周期RISK夹具仅补有效100秒lease，经diff复核，未删改断言。

## 最终冻结核对

最后测试修改2026-12-06 22:32:19；其后完整集成1086（83.058s）、完整E2E98（62.069s）、后台1517（161.418s）均通过。unit327+integration1086+e2e98+smoke6=1517；原基线1488，新29项全部通过。全部测试具有对应分层tag；未改产品、客户端、依赖或其他阶段文档。报告在测试运行完成后冻结。

