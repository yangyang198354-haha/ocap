<file_header>
<author_agent>system-architect</author_agent><timestamp>2026-12-07T22:16:36+08:00</timestamp><project_name>ocap_cyber_observability</project_name><version>1.0.0</version><input_files><file>requirements/requirements_spec.md</file><file>requirements/user_stories.md</file></input_files><phase>PHASE_03</phase><status>APPROVED</status>
</file_header>

## 架构概览

在真实LangGraph固定计划外围增加统一的受限观测边界，不替换图、不开放原始推理。执行动作产生事实事件；同一事件投影为用户安全过程、管理员诊断和运维NDJSON。以Question UUID作诊断编号，task_id及attempt标记子任务归属，既有CyberEvent.seq作重放顺序。正文仍经完整审核后发布。关键质量为REQ-NFUNC-104隐私、105一致性和106生命周期。

现有依据：orchestrator.py的progress/trace/terminal和node_delegate、execution.py的32KiB白名单；views.py Stream/ Sessions/Audits；jobs.py execute_job将错误归并ANSWER_FAILED；run_cyber_worker.py子进程stdout/stderr丢弃。Web Cyber.vue已有details过程，mini仅阶段状态，CyberAudit.vue已有trace列表。因此本次是增强，不另建聊天或监控系统。

## 部署视图

既有Pi测试环境：backend源码同时由ocap-backend（backend/venv）和ocap-cyber-worker（cyber/venv）运行；Web构建发布至既有静态目录，小程序构建后由既有发布流程处理。无新服务、外部遥测或容器。worker主进程写CYBER_PRIVATE_ROOT/observability下专用日志，沿用已有可写私有根；不让Web服务获得新的私有目录写权。迁移0006仅增加CyberTrace.details JSON字段。真正部署另需用户授权。

## ADR

### ADR-459：复用持久SSE事件
- Status: Proposed；Type: decision。
- Context: REQ-FUNC-468～472、475；NFUNC104/105。
- Options: A复用CyberEvent并添加process类型，具备现有权限、seq及到期级联，代价是事件量增加；B独立WebSocket/追踪表，需要新鉴权和双端传输，增加重复一致性成本。
- Decision: A；process仅静态标签/封闭枚举，不使用模型自由文本。现progress继续发送以兼容旧客户端，新客户端以process为准、缺失时退回旧progress。
- Consequences: 正向是恢复与诊断共用事实源；负向是必须严格限制每轮事件数量并处理终态后迟到事件。

### ADR-460：细分路由失败并有限修正
- Status: Proposed；Type: decision。
- Context: REQ-FUNC-466/474。
- Options: A任意失败直接clarify，调用少但错误语义失真；B验证错误类别后在预算内最多一次纠正，再给识别失败，保留真正clarify。
- Decision: B；纠正发生在冻结计划之前，不属于运行中重规划。格式允许去除完整单层JSON代码围栏，禁止提取任意散文中的猜测JSON。不得硬编码“中房”的业务答案。
- Consequences: 正向是用户歧义与系统错误可分；负向是一次额外模型调用消耗现有预算，超限立即按原边界终止。

### ADR-461：限制身份词作用域
- Status: Proposed；Type: decision。
- Context: REQ-FUNC-467、NFUNC104。
- Options: A将整个Profile作为可信隐私豁免，可能放过被写入Profile的个人信息；B仅在精确selfintro分支承认受控类型的身份词，其他实体仍按原规则审核。
- Decision: B。本轮仅允许明确固定的非个人标识“赛博”（AGENT_NAME）和“红枫岭”（COMMUNITY_NAME）；不从Profile任意字符串自动抽取。只有有效Profile、自介动作及确定性self_introduction输出适用；公共词出现在不可信查询/资料时不因此免审。protect仍检查号码/证件、其他个人实体、引用和最后safe判定。不得仅把Profile全文拼进source_text作为修复。
- Consequences: 正向是自介可发布且无全局放行；负向是将来修改名称必须显式更新身份策略及测试，无法仅热改文案。

### ADR-462：DB诊断为源，主worker单写日志
- Status: Proposed；Type: decision。
- Context: REQ-FUNC-473/474、NFUNC106。
- Options: A子进程直接多进程轮转文件，容易竞争且抑制stdout后不可见；B子执行者写受限CyberTrace，现有worker主进程按trace主键导出NDJSON。
- Decision: B。复用现有监督循环，不增加常驻进程；异常仅封闭code/class/location，禁止str(exc)/traceback局部变量。专用目录最多8文件、单文件8MiB（含当前，共64MiB），文件年龄最多30天；每60秒和启动时清理，越限先轮转/删旧，日志目录权限0700文件0600。数据库故障不得伪造事件成功：以主监督者记录OBSERVABILITY_WRITE_FAILED安全告警并闭合该请求；磁盘日志失败不改已审核问答终态，DB诊断仍可查。
- Consequences: 正向是子进程硬退出前的已落盘事件仍可查；负向是日志导出存在最多一个监督轮询延迟，重启可能重复导出，需以trace_id去重核对。

### ADR-463：继承权限与审核发布
- Status: Accepted；Type: constraint-driven。
- Context: NFUNC104/106，画像P6/P8及既有180天、只读、固定计划约束。
- Decision: 沿用IsMember+require_eligible+owned和管理员权限；不选托管LangSmith、原始reasoning流、通用checkpoint或免审正文。FreeArk adapter.py:174/220-228及ChatView.vue:73-81仅参考阶段及折叠；adapter.py:199-204原生reasoning透传明确排除。
- Consequences: 正向是既有安全边界保留；负向是用户只能看到真实步骤与安全摘要，不能看到模型内部推理。

## 开放问题 / ASSUMPTION

无阻断问题。30天/64MiB和每请求最多256条诊断、128条process是本次容量设计选择[ESTIMATE]，不是已测性能结论，D须验证边界；不得通过增加日志取消预算、租约或期限检查。
