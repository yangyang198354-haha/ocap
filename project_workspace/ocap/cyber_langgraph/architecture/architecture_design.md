<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-06T18:40:22+08:00</timestamp>
  <project_name>ocap_cyber_langgraph</project_name>
  <version>1.0.0</version>
  <input_files><file>../requirements/requirements_spec.md</file><file>../requirements/user_stories.md</file><file>../phase_status.md</file></input_files>
  <phase>PHASE_03</phase><status>APPROVED</status>
</file_header>

## 架构概览

已有 Django 赛博模块内增量迁移。入口 `orchestrator.answer` 保留为 worker 兼容适配器，实际意图、计划、任务派发、专家执行、汇总、审核与发布由编译后的 LangGraph StateGraph 节点及条件边执行。旧 `answer` 大函数拆为节点能力，不能把它整体放进单个节点。现有 `_coordinate/coordinate` 仅为旧调用兼容，不得成为新主问答执行路径。

质量目标：REQ-NFUNC-101 的零越权/未审核外发，102 的零新增失败与双端契约，103 的真实图执行、固定预算与 FreeArk 隔离。

内部控制流：START → route → plan → retrieve → dispatch → delegate → collect → dispatch，待既定任务结束后 → fuse → review → publish → END。dispatch/delegate/collect 的回边只遍历已冻结有限任务，不再生成计划。独立任务可用 Send 并行派发；有依赖任务仅在前序结果被 collect 收回之后派发。调用者是主协调，专家不能直接调其他专家。

公开 SSE 保持六个已有进度阶段及顺序 `route/plan/retrieve/expert/fuse/review` 的 STARTED/COMPLETE；内部 dispatch/collect 不扩充公开 stage。retrieve 阶段实际预取无依赖任务证据，expert 阶段执行委派生成及后续依赖任务必要查询，不把后者伪称已经在早期完成。依赖查询/专家进展可记脱敏 trace。sources/delta/done 仍在最终审核及来源复核后原子持久化。

## 部署视图

| 组件 | 运行单元 | 环境/影响 |
|---|---|---|
| API、会话及审计 | 既有 ocap-backend | 画像P7 test；更新依赖和手写0005后需重启 |
| LangGraph及资料/风险任务 | 既有 ocap-cyber-worker | 同一后端venv；更新后需重启，无新增守护进程 |
| 会话、计划与委派元数据 | 既有MySQL ocap库 | 测试用隔离SQLite；无外部检查点服务 |
| Web/小程序 | 既有构建/发布单元 | API/SSE不破坏兼容；默认不改前端，无小程序发布授权 |

本次只设计、实现和测试，不执行部署。FreeArk代码、服务、端口、库和资源保持独立。

## ADR

### ADR-453：LangGraph驱动有限主图
- Status: Proposed
- Type: constraint-driven
- Context: REQ-FUNC-454～457、REQ-NFUNC-103，用户明确LangGraph及固定计划。
- 排除：仅给旧编排加图名称；开放式ReAct/执行中自主重规划；引入托管Agent服务。
- Decision: pin `langgraph==1.2.25`，用 StateGraph、条件边及 Send 调度真实工作。现有provider HTTP调用直接复用，无需改为LangChain模型包装。图递归上限按最多4任务推导固定安全上界（建议32），max_concurrency不超过当前配置（默认2）。图编译可进程缓存，单次状态不可共享。
- Consequences: 控制流与实际节点可验证；引入传递依赖和图框架升级成本。官方接口依据：[Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)；版本及Python要求：[PyPI 1.2.25](https://pypi.org/project/langgraph/1.2.25/) [WEB，2026-12-06]。

### ADR-454：开始时生成并冻结可执行计划
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-455/457，US-434/436。
- Options: A 仅动作数组，无法表达结果依赖；B 有界任务DAG，冻结专家、Skill、依赖和失败分支；C 允许执行中重规划，被用户排除。
- Decision: B。延展现有结构化路由可选任务ID/depends_on/on_failure字段，兼容旧仅actions的返回。最多4个任务；拒绝重复ID、未知依赖、循环、自依赖、权限不匹配。既有分类提示起始与基本JSON形状保留，方便既有替身/回归兼容。确定性路由同样生成合法计划。计划生成一次，落库后摘要校验不可变。
- Consequences: 顺序依赖与并行分组明确；分类失败仍需澄清。前序结果正文运行前未知，计划只声明使用哪些前序任务；后序只接收相关且匿名化后的结果/来源。失败分支仅 `continue`（带缺口继续）或 `skip_dependents`（依赖后继标SKIPPED并回传缺口）；取消/预算终止全链。默认独立任务continue、依赖前序失败skip_dependents。

### ADR-455：业务库保存计划元数据，关闭通用检查点
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-459/460/465，既有来源撤销、180天和不得持久化额外原始未审核文本。
- Options: A MemorySaver，仅内存且重启丢状态；B 新建完整通用数据库checkpointer，增加序列化、PII复制与清理路径；C 在CyberQuestion保存有界计划/任务状态，专家文本仅当次图内存，最终审核后复用现有事件存储。
- Decision: C。增加 `CyberQuestion.orchestration` JSON（默认空），只保存严格白名单的计划拓扑、动作/域、版本、摘要、时间范围和委派状态元数据，最大32KiB。不保存原文问题、查询字符串、任意工具参数、实体映射、证据正文、模型原始答案、CoT或Key。可执行查询仅存在当次图内存，普通问答原问题仍只保留既有question字段。无checkpointer、无远程持久化。完成答案与orchestration发布状态在同一事务提交。
- 恢复语义：浏览器恢复、重放已有完成结果及相同client_request_id继续沿用现有行为。新租约attempt若已存在其他attempt冻结的计划、却无完整审核发布结果，终止 `EXECUTION_INTERRUPTED`；不重建计划、不重跑已完成委派、不假装可任意节点续算。计划落盘前发生的失败可沿用既有有限租约重试和剩余预算。若question已COMPLETE直接返回，不能重复publish。旧记录orchestration={}保持原有读取逻辑，不能因无图状态失效。
- Consequences: 不复制未审核正文，清理与业务生命周期一致；不提供任意中断点继续推理，需用户新请求重试。此边界满足REQ460不承诺任意位置续算；诊断须明确“中断”，不伪装供应方故障。

### ADR-456：版本化Profile/Skill与强制安全层
- Status: Proposed
- Type: constraint-driven
- Context: REQ-FUNC-453/456/458/462及已确认三项建议。
- Decision: Profile/Skill使用仓库内可信JSON定义，专家注册为唯一角色清单，固定handler映射执行；JSON不允许任意import、代码或文件路径。主协调统一派发，Skill只能承接其已批准任务。权限从可信User和当前Membership重读，不由模型/计划提供user_id授予。隐私、来源、资格检查不属于可禁用Skill。Profile注入专家/综合提示以及确定性自我介绍/澄清；不能修改安全层。
- 参数：仅在本地版本化元数据的供应方与精确模型ID匹配且有官方来源时介绍对应口径。`deepseek-flash`这类可变别名不自动匹配开源模型卡；未匹配时不报具体规模，直接问底座如实按当前配置说明，不否认供应方。默认介绍不说供应方，不宣称“第一”已经实现。沿用统一人设，没有个人偏好写工具。
- Consequences: 可审查可复现，无动态安装或热更新；变更需发布。故障时不使用未经校验定义，未知/重复Skill拒绝执行。

### ADR-457：保留现有边界并阻断隐式追踪
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-461～465、REQ-NFUNC-101/102。
- Options: A 改SSE暴露图原始消息；B 适配既有SSE并保留本地脱敏审计。
- Decision: B。图调用不接受外部callbacks/config或任意thread_id；调用范围强制 `langsmith.tracing_context(enabled=False)`，config callbacks空、无远程checkpointer/store，显式覆盖宿主追踪环境；任何线程/子图继承同样上下文。沿用现有provider，不增加真实模型调用的默认额度。官方关闭追踪依据：[tracing_context](https://reference.langchain.com/python/langsmith/run_helpers/tracing_context) [WEB，2026-12-06]。测试在LANGSMITH_TRACING=true及伪Key环境断言不存在外发追踪网络请求。
- Consequences: 客户端兼容且材料不外传至新服务；失去远程可视化，使用本地计划/委派投影和trace排障。

## 开放问题 / ASSUMPTION

- 目标test机器Python精确版本未知；发布前必须核验>=3.10及依赖安装/导入，不能自动升级系统Python。本地3.14/CI3.13不能代替目标验证。
- 无新增业务推断需求。图递归上限32、定义容量等为实现安全上界 [ASSUMPTION]，不作为用户性能承诺。实际供应方模型质量和设备真机保持人工验证边界。
