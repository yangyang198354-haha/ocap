<file_header>
<author_agent>system-architect</author_agent><timestamp>2026-12-07T22:16:36+08:00</timestamp><project_name>ocap_cyber_observability</project_name><version>1.0.0</version><input_files><file>requirements/requirements_spec.md</file><file>requirements/user_stories.md</file><file>architecture/architecture_design.md</file></input_files><phase>PHASE_04</phase><status>APPROVED</status>
</file_header>

## 模块总览

|MOD|名称及文件|职责|需求|
|---|---|---|---|
|MOD-459|观测核心；新增backend/apps/cyber/observability.py；修改models.py、execution.py|受限事件、诊断、投影、原因映射及统一关联|468～475、NFUNC104～106|
|MOD-460|执行接入；修改graph.py/orchestrator.py/jobs.py/providers.py/privacy.py、management/commands/run_cyber_worker.py|真实阶段/委派/工具/终态打点与主进程日志导出|468～475|
|MOD-461|问答纠错；修改routing.py/persona.py/privacy.py|有限路由纠正及受限身份审核|466/467/474|
|MOD-462|投影接口；修改views.py|SSE、会话恢复及管理员审计向后兼容|470～472/475|
|MOD-463|双端过程；新增frontend/src/shared/cyberProcess.js、miniprogram/utils/cyberProcess.js；修改双端cyberStream及聊天页|同语义reducer、过程卡、诊断ID、恢复和取消|468～471/475|
|MOD-464|管理员视图；修改frontend/src/admin/CyberAudit.vue|请求/任务时间线及脱敏详情|472/474/475|

修改均在既有代码树，不改变本项目外业务。模块可调用现有permissions/skills/contracts；观测核心不得反向导入orchestrator、routing、privacy或providers，闭环原因码/友好标签集中在observability，避免循环。

## 类型及接口契约

### IFC-459：统一事实事件与持久化

Python公开签名：
- `emit_process(question_id: UUID, *, attempt: int | None, event: ProcessInput, supervisor: bool = False) -> int | None`
- `record_diagnostic(question_id: UUID, *, attempt: int | None, detail: DiagnosticInput, supervisor: bool = False) -> int | None`
- `public_process(question: CyberQuestion) -> ProcessSnapshot`
- `admin_diagnostics(question: CyberQuestion) -> list[DiagnosticView]`

ProcessInput固定字段：`kind: Literal['request','stage','plan','task','tool','terminal']`，`stage: Literal['route','plan','retrieve','expert','fuse','review'] | None`，`task_id: Literal['t1','t2','t3','t4'] | None`，`status: Literal['PENDING','WAITING','RUNNING','COMPLETE','SKIPPED','FAILED','CANCELLED','NO_EVIDENCE']`，`expert/skill: 注册枚举或None`，`depends_on: list[TaskId]`最大3，`elapsed_ms/hit_count: int`范围0～1000000，`code: 封闭原因码或None`。计划最多4任务。进度摘要由kind/stage/code查固定中文文案，不接收自由summary、query、entity、模型正文或任意dict。

持久CyberEvent.type='process'，payload增加`version:1, request_id:UUID, attempt:int, occurred_at:ISO8601`与上述受限字段；seq为原有事务锁下分配的全请求序号。单payload≤4096字节，每轮process≤128。旧progress继续保留六阶段，不对process重置seq。拒绝未知键/非法枚举，记内部OBSERVABILITY_SCHEMA_INVALID，不把原输入写日志。达到上限只保留必要终态并记录截断标识，不静默编造完整过程。

每次写入锁Question，验证当前资格/期限与RUNNING及attempt有效lease；任务并发各线程独立task上下文，经ContextVar或显式参数传播。锁顺序Question→Job，沿用既有fencing。`supervisor=True`只供现有取消/硬超时/耗尽监督分支，仍拒绝过期Question；不能让旧attempt覆盖新尝试。状态和process/diagnostic原子一致；事务提交后才对外可见。终态关闭未完成任务为取消/跳过/失败但不改变已完成任务，禁止终态后再写运行进度。旧attempt的迟到更新不发布，运维可由主监督者记录其拒绝类别而非旧实体正文。

DiagnosticInput通过CyberTrace现有stage/expert/tool/count/elapsed及新增details：`version:1, kind, attempt, task_id, code, field_path, output_shape, entity_count, exception_class, location, status`。只允许固定路径如actions[].confidence，不记录任意未知字段名或模型值；shape仅object/array/string/invalid_json等枚举；exception_class/location为代码内已登记标识。每details≤2048字节，每Question新诊断≤256。原metrics保持数值验证。request_id来自FK，trace_id来自DB；source文本和CoT从不进入details。

### IFC-460：路由与身份

- `route(question: str, context: dict, budget: Budget) -> RoutePlan`保留签名；新增`RouteValidationError(code: str, field_path: str | None, shape: str)`及`RouteResolutionError(code: str)`，不携带raw。
- 原JSON校验逐处分为ROUTE_FORMAT_INVALID、ROUTE_CONTRACT_INVALID；低置信分为ROUTE_LOW_CONFIDENCE；模型真正clarify记ROUTE_AMBIGUOUS；合法计划无证据记NO_EVIDENCE。首次失败以安全类型/字段路径要求重输出一次，原始问题与合法上下文沿原边界使用；不拼接错误原文，不另开预算。低置信也最多一次；仍失败由终态ROUTE_UNRESOLVED安全提示“暂未理解本次问题，请换一种表述”，不生成clarify动作。后续固定计划一经冻结不得改。
- `identity_terms(profile: dict, *, action: str, candidate: str) -> frozenset[str]`：仅有效Profile且候选等于本次确定性self_introduction输出时返回已登记AGENT_NAME/COMMUNITY_NAME；混合任务仅自介段可获得该类型信息，其他段不继承。
- `protect(text: str, entity_map: dict[str,str], citations: list[dict], *, source_text: str | None = None, identity_terms: frozenset[str] = frozenset()) -> str`：身份词从个人实体检查结果中排除只针对精确自介段；不得按子串从任意实体裁剪或扩展（“红枫岭某某人”不是身份词）。号码、证件、其他实体与最终safe审核始终执行。混入Profile的个人名字仍拒绝/脱敏；Profile全文不构成隐私白名单。最终审核提示明确数字智能体/小区类型且不泄露新材料。

原因全集由既有PROVIDER_CODES/PRIVACY_CODES/PUBLIC_CODES加本节封闭新码构成；未知异常仅INTERNAL_ERROR+受限类/位置。Job.error_code保留具体合法终态码而非无条件ANSWER_FAILED；公共文案与管理员原因独立映射。先分类再落盘，不调用str(exception)作为码或摘要。

### IFC-461：HTTP/SSE和恢复

沿用全部既有路径、Authorization Bearer token及状态码；不新增传token查询串，不新增公开诊断端点。
- `POST /api/v1/cyber/questions`：IsMember+require_eligible，既有question1～2000、UUID client_request_id/session_id校验；201原字段增加`diagnostic_id:UUID`（同question_id），幂等重放相同。非法输入400、无资格403、冲突409、容量429不变。
- `GET /api/v1/cyber/questions/{id}/stream?after=N`：owned+每轮重新权限/期限/来源检查。N非负int≤2147483647，未知查询参数400。process沿现`{seq,type,data}`帧增量发送，无正文；错误终态增加安全`stage/task_id/diagnostic_id`及固定提示。旧error/done类型保留。取消/过期/来源撤销不放宽delta校验，未知id或他人id404。
- `GET /api/v1/cyber/sessions/{id}`：沿既有会话权限与分页校验；每message增加`process:ProcessSnapshot`、`diagnostic_id`。Snapshot为version、last_seq、state/outcome、最多128条安全process事件、`available:bool`。旧记录version缺失明确available=false，不从旧阶段列表虚构子任务；来源失效可保留无业务内容过程标签，但正文仍空，过期整个请求不可恢复。
- `GET /api/v1/admin/cyber/audits/{id}`：沿现IsAdmin与require_admin，200保留trace/orchestration，trace行增加受限details及diagnostic_id/process投影。无权403，id非法/不存在依既有404，不把管理员权限等同原始模型材料访问权。

### IFC-462：双端归约

JS签名：`createProcessState(requestId: string): ProcessState`；`reduceProcess(state: ProcessState, event: StreamEvent): ProcessState`；`restoreProcess(snapshot: ProcessSnapshot): ProcessState`。

按请求UUID隔离；seq去重、保序，gap触发带最后连续seq重连，不能跳过漏掉的终态；task_id+attempt区分状态，并行任务不共用单一状态槽。只维护当前已知attempt，旧attempt不覆盖。终态锁定，迟到RUNNING不回退；更新耗时可基于真实started时间显示等待，但不可计时伪造完成。传输异常保留已接收过程并提示连接中断，恢复只拉既有请求不重新POST执行。error仍为终止帧，解析器先更新过程再报错，避免catch清空步骤。成功/澄清/无证据/失败/取消独立标签。

Web与mini分别使用等价reducer并以相同夹具验证契约；不跨项目目录导入不被uni构建支持的源码。处理中默认展开，成功终态默认收起、失败保持展开；用户主动切换后本轮尊重手选状态。显示友好专家/Skill名、依赖等待和诊断编号，技术细节仅管理员。

### IFC-463：本地运维日志

`export_diagnostics(*, after_id: int, limit: int = 100) -> int`；`prune_observability_logs(now: datetime) -> None`。仅现有run_cyber_worker监督主进程调用，内部CLI --job-id子分支不启动导出器；进程无需公开鉴权，依赖OS服务账号及目录权限。输入after_id≥0、limit1～100；路径固定于既有CYBER_PRIVATE_ROOT/observability，拒绝未知symlink越界路径。

按CyberTrace主键导出已提交安全行，NDJSON字段trace_id/question_id/stage/task_id/attempt/status/code/time/elapsed/hits及白名单detail；不导出问答文本或raw模型字段。主进程每循环有界批次导出，--once退出前flush；检查点只在文件flush成功后前移，并原子保存到受控目录小文件。每次查询同时限定Question尚未过期、trace距当前不超过30天；Question级联清理后的行不重建。重启读取检查点，缺失/损坏时从当前最大trace主键建立新检查点并记录EXPORT_CURSOR_RESET，不能从零无界补导。只允许flush后检查点落盘之间崩溃导致的最近一个批次重复，以trace_id可判别；轮转或容量淘汰不重置检查点。8MiB单文件、8文件共64MiB，30天清理含当前文件；轮转文件名记录真实时间，独写进程避免竞争。权限0700/0600；禁止交由共享journald保留策略替代本目录明确上限。磁盘不足/写失败发固定无敏感告警并在后续可写时记录EXPORT_IO_FAILED/恢复状态；主进程stderr输出仅这类固定健康码供systemd可见，不输出异常原文，不能替换既有业务失败原因或把已成功问答改失败。清理问答级联删除trace；日志不含正文且不超30天，上限低于180天。

## 需求与验收覆盖

|REQ|US|MOD|AC|
|---|---|---|---|
|466|445|461/459|471-01～03|
|467|446|461/460|472-01～02|
|468|447|459/460/462/463|473-01～02|
|469|448|459/460/463|474-01～02|
|470|449|459/462/463|475-01～02|
|471|450|462/463|476-01～02|
|472|451|459/462/464|477-01～02|
|473|452|459/460|478-01～02|
|474|453|459/460/461/464|479-01～02|
|475|454|459/462/463/464|480-01～02|
|NFUNC104～106|全部|全部|481-01～03|

## 依赖关系

MOD460→459(IFC459/463)、461(IFC460)；MOD461→459（安全原因记录）；MOD462→459(IFC459)；MOD463/464→462(IFC461)，MOD463使用IFC462。本地身份策略不依赖编排器，观测模块不调用模型/路由/隐私模块。已检查无循环。

## 数据迁移

新增手写backend/apps/cyber/migrations/0006_trace_details.py，依赖0005_langgraph_orchestration，仅CyberTrace.details JSONField(default=dict)，不回填历史、不存raw；反向删除仅损失新诊断字段。CyberEvent新type无需schema迁移，旧记录details={}时明确缺少详情。Question到期清理级联覆盖事件/trace；不增加独立长寿命业务副本。迁移前备份，旧代码可忽略新列，新代码不能先于迁移服务启用。

## 受影响的运行单元 / 构建

重启既有ocap-backend与ocap-cyber-worker，两venv同源码、无新依赖；Web重新测试构建发布，小程序重新测试及build:mp-weixin并按原发布边界处理。worker私有目录增observability无需systemd新写路径。无新timer，不改FreeArk、nginx端口及生产环境。E1须提供0006与日志目录容量/权限预检及回滚；本阶段不执行。

## 领域与外部依赖出处

|IFC|事实|出处|
|---|---|---|
|459|Question锁、attempt lease和有界JSON|[CODE: backend/apps/cyber/execution.py:save_orchestration]；models.py:CyberEvent/CyberTrace|
|460|route校验与模型调用、protect终审|[CODE: backend/apps/cyber/routing.py:route/validate_route]；privacy.py:protect；persona.py:self_introduction|
|461|现有认证/会话/游标/审计契约|[CODE: backend/apps/cyber/views.py:Questions/Stream/Sessions/Audits]；urls.py|
|462|双端解析与阶段展示|[CODE: frontend/src/shared/cyberStream.js:eventDecoder]；miniprogram/utils/cyberStream.js:streamAnswer；双端Cyber页面|
|463|现worker主监督/子进程抑制与定时清理|[CODE: backend/apps/cyber/management/commands/run_cyber_worker.py:Command.handle]|

P11闭源API签名无新增：本轮仅包裹已有providers调用边界，不发明厂商参数。
