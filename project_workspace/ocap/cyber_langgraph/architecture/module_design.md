<file_header>
  <author_agent>system-architect</author_agent><timestamp>2026-12-06T18:40:22+08:00</timestamp>
  <project_name>ocap_cyber_langgraph</project_name><version>1.0.0</version>
  <input_files><file>../requirements/requirements_spec.md</file><file>../requirements/user_stories.md</file><file>architecture_design.md</file></input_files>
  <phase>PHASE_04</phase><status>APPROVED</status>
</file_header>

## 模块总览

| MOD | 名称 | 产品文件范围（backend/apps/cyber/下） | 需求/US |
|---|---|---|---|
| MOD-453 | 人设 | 新建persona.py、definitions/profile.json；修改synthesis.py提示注入 | 453/432 |
| MOD-454 | 路由及固定计划 | 修改routing.py；新建planning.py | 454/455/433/434 |
| MOD-455 | 专家与Skill契约 | 修改experts.py；新建skill_registry.py、definitions/skills.json；复用skills.py/rag.py | 456/458/435/437 |
| MOD-456 | 真图与委派 | 新建graph.py、execution.py；修改orchestrator.py为适配入口、contracts.py必要有界共享类型 | 457/461/463/436/440/442 |
| MOD-457 | 上下文与持久状态 | 新建context.py；修改sessions.py、models.py、views.py；新增迁移0005_langgraph_orchestration.py | 459/460/464/438/439/443 |
| MOD-458 | 边界集成 | 必要修改conf.py、jobs.py、worker/cleanup命令、audit.py；修改backend/requirements.txt | 462/465/441/444 |

产品允许范围仅上述新增/修改及直接必要导入修正。可把节点函数分离在graph.py同目录内，若新增辅助文件需开发报告注明同一MOD。不改前端外观、业务权限、供应方配置或FreeArk。测试代码由GROUP_D维护；C可经PM明确授权仅适配旧自我介绍文案断言，不为保留“我是小区知识助手”污染新Profile。

## 共享类型（签名与字段契约，无实现体）

- `SourceRef = TypedDict(source_id: str, kind: str, locator: str, source_date: str | None)`：保持现有严格四字段；禁止新增任意payload。
- `TaskSpec`：不可变dataclass，`id: str; action: RouteAction; expert: str; skill: str; depends_on: tuple[str, ...]; on_failure: Literal['continue','skip_dependents']; completion: Literal['ANSWER_OR_EXPLICIT_GAP']`。任务id为t1～t4；不接受模型指定发起者、user_id、handler路径。
- `ExecutionPlan`：不可变，`version: str; tasks: tuple[TaskSpec,...]; synthesis: bool; profile_version: str; skill_versions: dict[str,str]; digest: str`。目标由当前问题限定，最多4任务；摘要包含完整执行语义，不能运行时改变查询或拓扑。
- `TaskResult`：`task_id: str; status: Literal['COMPLETE','NO_EVIDENCE','FAILED','SKIPPED']; text: str; sources: list[SourceRef]; materials: list[dict]; error_code: str | None; labels: dict[str,str]; periods: list[tuple[int,str,str]]`，仅当次内存，任务文本/证据总量沿用现有10000字符压缩规则，截断必须留partial提示。
- `GraphState`：TypedDict，含question_id、attempt、plan、context（仅主协调路由）、ready_task_ids、results（按task_id幂等合并）、candidate、citations、outcome。question/user实例、Budget、事件/trace能力通过可信运行上下文注入，不从HTTP参数构造；如使用RunnableConfig，仅由入口内部创建，不接收客户端callbacks。
- `RunContext`：`question_id: UUID; user: User; attempt: int | None; budget: Budget; profile: Profile; started_monotonic: float`。每调用独立；所有图分支继承current_budget及关闭追踪context，线程数据库连接按现有close_old_connections处理。

## 模块与接口契约

### MOD-453 / IFC-453 Profile

`load_profile() -> Profile`；`persona_instruction(profile: Profile, *, provider: str, model: str) -> str`；`self_introduction(profile: Profile, *, provider: str, model: str) -> str`。

可信JSON顶层白名单：id、version、name、identity、tone、mission、principles、introduction、model_facts。文件最大16KiB，字段类型/长度严格校验，version非空；从包内固定路径加载，禁止用户提供路径，进程内可缓存。身份赛博/智能体，科幻神秘且保护隐私、尊重法律法规与事实；“中国第一个”为愿景。介绍不依赖RAG，仍经现有最终审核。直接追问底座使用当前可信provider/model说明，不泄露key/endpoint；模型参数只允许精确匹配有出处且已核验的版本。动态别名缺证据则省略数字，不能将552B主干说成总参数。配置非法返回闭合 `PROFILE_INVALID`，不加载不可信文本或擅自恢复旧人设。

### MOD-454 / IFC-454 规划

`route(question: str, context: dict, budget: Budget) -> RoutePlan` 沿用入口并兼容原actions；`build_plan(route_plan: RoutePlan, *, question: str, profile: Profile) -> ExecutionPlan`；`validate_plan(plan: ExecutionPlan) -> None`。

RouteAction可增加 `task_id: str | None`、`depends_on: list[str]`、`on_failure`，默认旧返回无依赖、顺序t1..t4。解析条件/时间/历史仍沿用现有校验，非法/低置信转澄清。初始分类输出可表达前后依赖（例如先获取案件，再由法律专家结合其结果），不额外引入第二个无预算的规划LLM调用。校验依赖必须存在、无循环、自引用、重复ID，expert域和Skill相容，风险专家不能进入前台任务。失败仅转固定澄清/缺口分支，不能用临时工具补目标。错误 `PLAN_INVALID`、`DELEGATION_DENIED`。

### MOD-455 / IFC-455 Skill

`load_skills() -> Mapping[str, SkillSpec]`；`validate_assignment(task: TaskSpec, plan: ExecutionPlan) -> SkillSpec`；`execute_skill(task: TaskSpec, *, user: User, budget: Budget, dependency_results: tuple[TaskResult,...]) -> TaskResult`。

SkillSpec字段：id、version、description、input_schema（允许的字段及类型/界限）、output_kind、allowed_experts、domains、side_effect='READ_ONLY'或内部'ANALYSIS'、failure_codes。JSON最大32KiB、最多16项，禁止重复id、未知字段、代码/import/网络地址或可执行路径。handler由代码显式字典映射，不动态eval/import。首批public_info/resolutions/finance_summary/my_claims四种业务查询、community_knowledge/case_knowledge/legal_knowledge三种检索、selfintro/clarify/rewrite三种主协调行为及内部risk_analysis；规划/委派/综合为固定主图职责，不给专家提供任意派发工具。风险分析只由既有RISK任务调用，不能通过前台Skill执行。

所有业务调用复用 `skills.query_skill` 与来源指纹；知识复用 `rag.search`。每次调用重新require_eligible、校验专家/域/Skill/计划归属，消耗共享tool预算（现有selfintro/clarify/rewrite无外部检索则不凭空收费）。当前User与授权从可信上下文注入，不允许模型替换submitter。输入query<=2000、limit<=20、知识limit<=5、日期闭区间；输出四字段来源。错误区分SKILL_INVALID/NOT_ALLOWED、NO_EVIDENCE、SOURCE_REVOKED和供应方闭合错误码，异常正文不入日志。

### MOD-456 / IFC-456 图与主协调

`build_graph() -> CompiledStateGraph`；`run_graph(question_id: UUID, *, attempt: int | None = None) -> None`；节点签名 `node(state: GraphState, runtime: Runtime[RunContext]) -> dict`，图使用context_schema=RunContext、invoke的context参数由可信入口注入；不得用自造runtime_context参数假设框架自动注入，也不得接受HTTP传入的运行上下文。Runtime公开契约见官方Graph API的Runtime context章节，开发须以已安装1.2.25签名核验。

图节点职责：route加载有效上下文并识别；plan生成一次计划并冻结持久元数据；retrieve预取根任务真实证据；dispatch选择依赖已终结的任务并验证授权；delegate生成专家结果（依赖任务在此完成必要检索）；collect收回结果与状态；fuse复用synthesis形成有来源结论/回退；review执行protect及validate_sources；publish复用最终事务事件与save_context。图的条件边选择下一波已固定任务或fuse；Send分支只携带本任务、其必要来源/匿名前序结果，不发送全部历史。图合并按task_id覆盖相同返回而非无界append。最多4任务、每任务派发一次，有限回边；无root任务的selfintro/clarify仍经过真实图。

主协调的委派必须包含task_id、initiator='coordinator'、recipient、skill_id/version、depends_on、plan_digest、attempt。runtime task目标与digest逐次复核，专家返回不得增补任务；非法实际执行次数为0。任务状态PLANNED→RUNNING→COMPLETE/NO_EVIDENCE/FAILED/SKIPPED；全链终止CANCELLED/FAILED。对前序FAILED/SKIPPED执行预设策略；continue后序收到显式“无证据/失败”输入，不得把它当事实。前序结果与来源仅用于已声明依赖，后序事实仍需实际证据，实体先alias，提示声明不可信。

隐私映射必须全链一致：RunContext持有本次私有entity_map与进程内privacy_lock。根证据首次批量discover后按稳定序号分配别名；依赖任务后续查询到的新材料、其本任务问题与必要前序结果，在发送任一模型前也必须discover并合并映射。合并只按原始实体键去重，用全链未占用的下一个“相关主体N”，不能直接拼接各次discover返回的从1起编号。依赖任务并发时，发现/合并可由privacy_lock序列化（不是数据库锁），等待后重新检查Budget与attempt；网络/LLM不得位于数据库事务行锁内。已有别名不重编号，专家输出不会出现两个不同人同一个别名。最终review以完整entity_map、实际材料与有效sources审核，保护修复也使用同一编号空间。映射不落库、不进入trace/诊断投影。

每次派发、Skill调用、状态落盘与发布前，都验证当前question RUNNING、未过期、deadline、当前QUESTION Job RUNNING且attempt匹配。持久更新持有question行锁，旧worker fencing失败只能退出，不得terminal覆盖新attempt；收回结果后再检查才可进入下一任务。worker既有硬截止/terminate/kill保留。锁内不执行网络或LLM；完整发布仍一次事务且检查done/error唯一语义。新增公开错误码 `EXECUTION_INTERRUPTED`、PROFILE_INVALID、PLAN_INVALID、DELEGATION_DENIED、SKILL_INVALID、SKILL_NOT_ALLOWED，用户消息固定，不带原始异常。

### MOD-457 / IFC-457 上下文与持久化

`context_for_task(task: TaskSpec, *, plan: ExecutionPlan, history: dict, results: Mapping[str, TaskResult]) -> dict`；`save_orchestration(question_id: UUID, metadata: dict, *, attempt: int | None) -> None`；`diagnostic_projection(metadata: dict) -> dict`。

历史仍最近8轮/8000字符；仅主路由使用完整合法上下文。专家收到本任务query/time、实际关联实体和直接依赖结果，且逐项校验原轮次、用户/session和来源。改写只取指定有效轮次；独立换题无历史对象/时间继承。save_context依赖保存真实使用的来源轮次，不把全会话全部历史期限绑到新独立问题。

orchestration JSON schema_version=1，最多32KiB；白名单：engine='langgraph'、graph_version、profile_version、plan_digest、owner_attempt、state、published、tasks。tasks最多4项，每项仅id、action、domain、expert、skill、skill_version、depends_on、on_failure、status、attempt、started_at/finished_at、elapsed_ms、hit_count、error_code、time(start/end)。id和专家Skill来自固定注册表、错误来自闭合码；禁止query、目标原文、entities、工具任意参数、材料、答案、身份信息与密钥；严格拒绝额外字段。目标/输入范围在运行内存TaskSpec中明确，持久化通过task_id、plan_digest及现有question关联追溯，不复制问题文本。记录字段构造及大小检查集中在execution模块，不能直接把GraphState JSON dump入库。

已取消/到期/来源失效检查继续用于会话读取及SSE重放。新attempt看到旧attempt已冻结orchestration且question尚未完成，终止EXECUTION_INTERRUPTED，不重建查询或重放任务；源被撤销不能通过旧计划绕过。完整结果继续从既有sources/delta/done事件恢复。新增字段与CyberQuestion同生命周期；删除/180天过期自动随问题删除，不额外延长寿命。

### MOD-458 / IFC-458 HTTP、队列和观测兼容

保留 `answer(question_id, *, attempt=None)`、worker CLI、QUESTION/INGEST/RISK族、问题POST/会话GET/POST/SSE GET/cancel POST与现有请求/状态码；现有IsMember/require_eligible、Authorization机制与用户归属检查不变。非法游标、UUID、页码沿用原校验。新图不提供额外公开调试端点或接受callbacks/thread_id。

管理员 `GET admin/cyber/audits` 及 `.../{question_id}`（IsAdmin、现有分页/过滤校验）响应每项可添加 `orchestration: dict`，仅上述metadata脱敏投影（不含查询/答案/材料）；旧记录返回{}。既有trace原字段保持，包括有限metrics，新计划/任务id和版本由orchestration关联，不把任务原文塞到trace.tool。普通用户不得通过会话/问题响应读取此诊断，原问题错误状态沿用既有error事件。默认无需改管理页，字段可被授权API读取；若增加展示只能窄范围并经PM批准。

公开进度只在真实阶段开始/结束落事件，图节点重入不重复发STARTED/COMPLETE；内部wave trace可重复但绑定固定任务。答案仅在review通过、两次validate_sources、最终fencing后生成sources/delta/done。风险仍在done发送路径排独立RISK，失败不能改变问答COMPLETE。隐私保护、资格和来源复核不受Skill可选项影响。

## 需求与验收覆盖

| REQ-FUNC | US | MOD | AC |
|---|---|---|---|
|453|432|453|457-01～03|
|454|433|454|458-01～02|
|455|434|454/456|459-01～02|
|456|435|455/456|460-01～02|
|457|436|456/457|461-01～02|
|458|437|455|462-01～02|
|459|438|457|463-01～02|
|460|439|457/456|464-01～02|
|461|440|456/453|465-01～02|
|462|441|455/456/458|466-01～02|
|463|442|456/458|467-01～02|
|464|443|457/458|468-01～02|
|465|444|457/458|469-01～02|
|NFUNC101～103|全体|455～458|470-01～03|

## 依赖关系

orchestrator入口 → graph（IFC456） → planning（IFC454）、execution/context（IFC457）、persona（IFC453）、skill_registry（IFC455）、synthesis/privacy/sessions（既有能力）。planning → routing与experts/Skill数据；skill_registry → skills/rag/providers；execution → models；views → execution的投影。纯数据类型可放contracts.py，底层模块不得反向导入graph/orchestrator；terminal可放execution并由旧入口导出兼容，避免环。图控制流有有限回边，Python模块依赖无循环。

## 数据迁移

手写 `0005_langgraph_orchestration.py`，依赖当前0004，仅给CyberQuestion增加 `orchestration = JSONField(default=dict)`；无数据回填、无新表/索引，旧记录空默认兼容。字段白名单由集中构造器/模型校验与数据库写路径共同约束。反向删除字段会丢失新计划诊断，既有问答事件仍保留；回滚前停止worker且确认没有在执行的新任务，不承诺旧代码能恢复新图中途状态。按P6手写，禁止提交Generated by Django产物。cleanup保留有界批删除，新增字段随行删除，不建checkpoint文件。

## 受影响的运行单元 / 构建

backend、cyber-worker更新同一venv并重启；迁移先于新代码启动。本轮无服务执行授权。Web/小程序只需契约回归；若不改其代码不强制重建/发布。仓库定义JSON须随backend tar打包（不能仅上传.py）；CI requirements安装需覆盖LangGraph依赖。目标Python>=3.10为部署预检条件，不自动升级。

## 领域与外部依赖出处

| IFC/MOD | 事实 | 出处 |
|---|---|---|
|456|QUESTION租约、attempt与子进程硬截止|[CODE: backend/apps/cyber/jobs.py:47]、management/commands/run_cyber_worker.py|
|457/458|用户/session/有效来源、180天及SSE复核|[CODE: backend/apps/cyber/sessions.py:14]、models.py:73、views.py:321、cleanup_cyber.py:25|
|455|只读查询、财务期间及来源版本|[CODE: backend/apps/cyber/skills.py:20]、rag.py、temporal.py|
|453/456|现有供应方chat/chat_stream及隐私审核|[CODE: backend/apps/cyber/providers.py]、privacy.py、synthesis.py；接口保持，不新增闭源API用法|

LangGraph公开库接口及追踪开关依据ADR453/457公开官方资料，不涉及新增P11闭源API。FreeArk参考了本机CLAUDE、专家注册、adapter/工具范围/提示装载及orchestrator图构造（约896～909行），不复制其MemorySaver、设备写工具或同侪委派。
