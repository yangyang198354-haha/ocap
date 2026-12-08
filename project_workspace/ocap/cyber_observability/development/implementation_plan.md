<file_header>
<author_agent>software-developer</author_agent><timestamp>2026-12-08T07:47:20+08:00</timestamp><project_name>ocap_cyber_observability</project_name><version>3.0.0</version><input_files><file>architecture/module_design.md</file></input_files><phase>PHASE_05</phase><status>APPROVED</status>
</file_header>

## 实现概览
按459观测核心→461问答纠错→460执行接入→462接口→463双端→464管理员顺序实现6模块。24AC均有实现位置，新增独立验收由D执行。未部署、安装或提交。两处旧测试由PM窄授权适配，其他测试未改。

|MOD|文件|复杂度|状态|
|---|---|---|---|
|459|observability.py、models.py、0006|H|DONE|
|461|routing.py、persona.py、privacy.py|H|DONE|
|460|orchestrator.py、graph.py、providers.py、jobs.py、worker及observation_logs.py|H|DONE|
|462|views.py|M|DONE|
|463|双端cyberProcess、stream、聊天页|H|DONE|
|464|CyberAudit.vue|M|DONE|

## 需求追溯
以下函数均在backend/apps/cyber，客户端路径为仓库真实路径。

|US|AC|实现位置|状态|说明|
|---|---|---|---|---|
|445|471-01|routing.py route/_route_once；orchestrator node_retrieve|DONE|合法查询保留业务取数|
|445|471-02|routing.py RouteValidationError/route；observability.observe|DONE|三类错误、预算内最多两次总调用|
|445|471-03|route合法clarify；node_fuse outcome|DONE|真实歧义、无证据、系统失败区别|
|446|472-01|persona.identity_terms；node_review；privacy.protect|DONE|精确自介段、两个固定非个人类型词|
|446|472-02|privacy.protect、源检查及最终safe审核|DONE|号码/其他个人实体仍拒绝或脱敏|
|447|473-01|progress/emit_process；双端cyberProcess及聊天页|DONE|真实阶段/任务状态，毫秒耗时|
|447|473-02|双端reduceProcess|DONE|无计时推进或伪造推理|
|448|474-01|node_plan/node_delegate/node_collect；双端reduceProcess|DONE|依赖、友好专家/Skill、attempt+task归属|
|448|474-02|node_collect、terminal、计划失败分支|DONE|真实跳过，不增计划|
|449|475-01|terminal；双端过程卡及管理员details|DONE|失败保留步骤和诊断UUID|
|449|475-02|双端outcome标签/cancel/reducer latch|DONE|取消不继续接收正文|
|450|476-01|双端cyberStream续传；restoreProcess|DONE|现有seq严格解码、有界重连、恢复不再POST|
|450|476-02|emit_process fencing、public_process期限；双端cancel|DONE|旧attempt/终态不回退|
|451|477-01|views Audits；admin/CyberAudit.vue|DONE|同请求trace/details/步骤和耗时|
|451|477-02|原IsAdmin/owned；details封闭校验|DONE|权限及脱敏边界继承|
|452|478-01|observability.scope/observe；worker flush_diagnostics|DONE|DB诊断由主监督者导出|
|452|478-02|safe_code；terminal；有效lease；日志投影|DONE|具体已知码，无异常原文|
|453|479-01|RouteValidationError；record_diagnostic；privacy发现计数|DONE|安全字段路径/shape/原因类别|
|453|479-02|diagnostic_details/_validate及日志导出|DONE|未知字段拒绝，未知异常INTERNAL_ERROR|
|454|480-01|public_process/diagnostic_id；双端restoreProcess|DONE|旧记录available=false，不补造任务|
|454|480-02|原owned/IsAdmin/LiveQuestions|DONE|跨用户和到期拒绝|
|全部|481-01|封闭schema、隐私保护、审核后node_publish|DONE|无raw推理/材料进入过程|
|全部|481-02|现有三端测试和客户端构建；D新增验收|DONE|运行证据见评审报告，新增关键路径由D验证|
|全部|481-03|原cleanup级联；日志prune/export|DONE|30天8×8MiB日志，问答180天|

## 迁移
手写0006_trace_details，新增单JSON字段，可逆。

## 架构偏差与开放问题

|偏差|原IFC|原因与影响|
|---|---|---|
|日志导出实现在独立observation_logs.py|463|观测持久化与文件IO隔离；由既有worker调用，不增服务|
|identity_terms增加question可选参数|460|模型身份/参数提问需匹配本次确定性文案；混合任务只承认精确段且段外不能有同名词|
|process增加派生truncated布尔值|459|事件上限保留终态，向用户明确部分细节省略；不接受自由文本|
|无事件断流不自动重试|462|没有可续传cursor时向用户报中断；已有帧的断流最多重连两次，不重复POST|

可测容量为128过程/256诊断；字段均有封闭类型或值集合。全过程还需D独立验证恶意输入、真Send并行、重连与轮转边界；真实模型风格/设备不在本轮离线自验结论内。

## C002：DEF480窄修
（以下保留C002历史；本次版本以文件头为准。）
只修改observability.py：diagnostic_details四个可选枚举字段先检查字符串类型再进行集合成员判断；同一入口的kind/status和record_diagnostic可选字段也类型前置，非法输入拒绝，不转成字符串。version排除bool。原TCUNIT485四个子断言不改；unit334通过（332pass+2既有skip）。上一批准1.0.0由PM登记SUPERSEDED，当前1.1.0/DRAFT待重新门控，既有实现和历史保留。

同类code边界补齐：非None必须非空字符串且属于封闭码；空list/dict、bool及空字符串不能绕过真值判断。最后补齐后全unit334=332pass+2skip（1.373秒），原四subtests不变。相关60集成先一轮51.521秒全过，最终补齐后再复跑，结果见评审报告。

## C003：DEF481终态闭合

MOD459/460，IFC459、AC475-01/476-02：终态事实写入统一从当前attempt持久plan/task过程与metadata合并任务，先闭合PLANNED/PENDING/WAITING/RUNNING，再发全局terminal；保留已完成及已有失败。取消映射CANCELLED，运行中失败映射FAILED，未启动任务映射SKIPPED；相同事务同步metadata。execution投影接纳CANCELLED任务状态。terminal调用方刷新metadata，避免旧对象覆盖闭合结果。

容量预留按未完成任务数动态计算：最多4个任务闭合加一个全局终态，总数仍不超过128；无未完成任务时仍允许127常规加1终态。相同attempt已有terminal不再追加过程。原Question锁、有效lease/attempt准入与期限保留，不绕过取消或预算。无新增迁移、依赖或客户端变更，未改测试。

自验证：原7个新集成、既有LangGraph/V2/context60及全unit335，合计402=400pass+2既有skip，47.968秒，output/obs-C003-final.log，exit0。原INT492断言未改。未重复客户端或后台全量；D负责独立完整新验收。
