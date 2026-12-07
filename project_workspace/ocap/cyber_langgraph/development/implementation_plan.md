<file_header>
<author_agent>software-developer</author_agent><timestamp>2026-12-06T22:23:16+08:00</timestamp><project_name>ocap_cyber_langgraph</project_name><version>3.0.0</version><input_files><file>../architecture/module_design.md</file><file>../requirements/user_stories.md</file></input_files><phase>PHASE_05</phase><status>APPROVED</status>
</file_header>

## 实现概览
6个MOD均已实现。按Profile/Skill定义→路由/固定DAG→持久元数据→上下文→图/委派→既有发布适配的顺序。保留此前未提交的时间/历史/综合优化及所有无关用户改动。

## 改动清单
| MOD | 文件 | 类型 | 复杂度 | 状态 |
|---|---|---|---|---|
|453|persona.py、definitions/profile.json、synthesis.py|新增/修改|M|DONE|
|454|planning.py、routing.py|新增/修改|M|DONE|
|455|skill_registry.py、definitions/skills.json|新增|M|DONE|
|456|graph.py、orchestrator.py|新增/修改|H|DONE|
|457|execution.py、context.py、models.py、views.py、0005迁移|新增/修改|H|DONE|
|458|backend/requirements.txt；复用既有worker/cleanup/providers|修改/沿用|M|DONE|

## 需求追溯
路径均相对backend/apps/cyber；DONE为实现具备，不冒称D的新测试已经执行。
| AC | 实现位置 | 状态 | 验证边界 |
|---|---|---|---|
|AC-457-01|persona.py:load_profile/self_introduction/persona_instruction|DONE|现有回归＋待D独立新增验收|
|AC-457-02|persona.py:load_profile/self_introduction/persona_instruction|DONE|现有回归＋待D独立新增验收|
|AC-457-03|persona.py:load_profile/self_introduction/persona_instruction|DONE|现有回归＋待D独立新增验收|
|AC-458-01|routing.py:route/validate_route|DONE|现有回归＋待D独立新增验收|
|AC-458-02|routing.py:route/validate_route|DONE|现有回归＋待D独立新增验收|
|AC-459-01|planning.py:build_plan；graph.py:build_graph；orchestrator.py:node_dispatch/node_collect|DONE|现有回归＋待D独立新增验收|
|AC-459-02|planning.py:build_plan；graph.py:build_graph；orchestrator.py:node_dispatch/node_collect|DONE|现有回归＋待D独立新增验收|
|AC-460-01|planning.py:build_plan；skill_registry.py:validate_assignment|DONE|现有回归＋待D独立新增验收|
|AC-460-02|planning.py:build_plan；skill_registry.py:validate_assignment|DONE|现有回归＋待D独立新增验收|
|AC-461-01|orchestrator.py:node_delegate/node_collect；execution.py:save_orchestration|DONE|现有回归＋待D独立新增验收|
|AC-461-02|orchestrator.py:node_delegate/node_collect；execution.py:save_orchestration|DONE|现有回归＋待D独立新增验收|
|AC-462-01|skill_registry.py:load_skills/validate_assignment/execute_skill；definitions/skills.json|DONE|现有回归＋待D独立新增验收|
|AC-462-02|skill_registry.py:load_skills/validate_assignment/execute_skill；definitions/skills.json|DONE|现有回归＋待D独立新增验收|
|AC-463-01|context.py:context_for_task；sessions.py；orchestrator.py:node_delegate|DONE|现有回归＋待D独立新增验收|
|AC-463-02|context.py:context_for_task；sessions.py；orchestrator.py:node_delegate|DONE|现有回归＋待D独立新增验收|
|AC-464-01|orchestrator.py:node_route/node_publish/terminal；execution.py|DONE|现有回归＋待D独立新增验收|
|AC-464-02|orchestrator.py:node_route/node_publish/terminal；execution.py|DONE|现有回归＋待D独立新增验收|
|AC-465-01|orchestrator.py:node_fuse/node_review；synthesis.py|DONE|现有回归＋待D独立新增验收|
|AC-465-02|orchestrator.py:node_fuse/node_review；synthesis.py|DONE|现有回归＋待D独立新增验收|
|AC-466-01|context.py/permissions.py/privacy.py；orchestrator.py:node_publish|DONE|现有回归＋待D独立新增验收|
|AC-466-02|context.py/permissions.py/privacy.py；orchestrator.py:node_publish|DONE|现有回归＋待D独立新增验收|
|AC-467-01|contracts.py；orchestrator.py:stale/charge；graph.py:run_graph|DONE|现有回归＋待D独立新增验收|
|AC-467-02|contracts.py；orchestrator.py:stale/charge；graph.py:run_graph|DONE|现有回归＋待D独立新增验收|
|AC-468-01|execution.py:diagnostic_projection；views.py:Audits；orchestrator.py:node_collect|DONE|现有回归＋待D独立新增验收|
|AC-468-02|execution.py:diagnostic_projection；views.py:Audits；orchestrator.py:node_collect|DONE|现有回归＋待D独立新增验收|
|AC-469-01|既有API/SSE/worker/cleanup；models.py:orchestration|DONE|现有回归＋待D独立新增验收|
|AC-469-02|既有API/SSE/worker/cleanup；models.py:orchestration|DONE|现有回归＋待D独立新增验收|
|AC-470-01|全链图/权限/SSE契约，需D新增独立验收|DONE|现有回归＋待D独立新增验收|
|AC-470-02|全链图/权限/SSE契约，需D新增独立验收|DONE|现有回归＋待D独立新增验收|
|AC-470-03|全链图/权限/SSE契约，需D新增独立验收|DONE|现有回归＋待D独立新增验收|

## 迁移
手写0005_langgraph_orchestration，仅CyberQuestion JSONField(default=dict)，可逆删除字段；旧记录保持空字典，计划与问答同生命周期。

## 架构偏差
[DEVIATION: IFC-456] 复用现有安全链的节点能力保留为answer内每次调用独立闭包，通过Runtime[RunContext]注入。真实GraphState承载plan/ready_task_ids/results/candidate/citations/outcome，条件边以state选择Send；delegate返回各自局部结果、collect统一收回，未把旧answer放进单节点。此选择减少对既有审核与事务发布的改动。
[DEVIATION: IFC-455] execute_skill增加plan及可信fallback_question关键字，执行时必须重新验证计划归属/摘要与当前定义版本；返回原生只读适配结果，来源格式化仍在主协调取证节点，保持既有来源契约。
[DEVIATION: IFC-456/457] TaskResult目前为节点内部有界字典，包含本任务材料、来源、文本及结果状态，由delegate返回分支局部结果、collect按固定task_id统一合并；未单独定义架构中的TaskResult dataclass。GraphState为TypedDict，RunContext为dataclass，计划及任务为frozen dataclass。原始材料与答案只在本次内存，不落元数据。类型封装与闭包拆分可后续整理，但其运行时隔离及独立新用例必须由D实际验证。

## 开放问题
[ASSUMPTION] 同一专家的独立任务亦可按预算并行；内存SQLite每波一个Send，不设框架step_timeout；其他库受max_parallel限制。
目标Pi Python/轮子兼容、真实模型质量与真机尚未验证。没有任意中断点续算承诺。新增独立AC验证与迁移往返由D负责。

## C-003 / DEF-470修复

- orchestrator.terminal：显式attempt必须仍持有效租约；无attempt的主管取消/超时清理权限保留。
- answer：在QUEUED改RUNNING前校验同attempt和租约，拒绝过期子进程提前改变问题状态。
- jobs.execute_job：入口、完成、失败与异常出版均匹配RUNNING+attempt+有效lease；异常QUESTION先锁Question再锁Job，和主图发布/取消顺序一致。风险和资料任务的最终出版也复核有效租约。
- backend/tests/integration/test_cyber_lifecycle.py第81、123行仅按PM额外窄授权为手工RUNNING风险夹具补100秒有效租约；所有风险/用户状态断言保留，D的新INT474/477不改动。
- 影响US-442、AC-467-02、IFC456；无新依赖、迁移或架构偏差。旧1.0.0报告需PM登记SUPERSEDED。

## C-004 / DEF-471修复

- MOD-457 / IFC456/457：context.merge_sources只接受严格四字段SourceRef，按source_id和locator去重；context_for_task传递并复核每个直接依赖的完整provenance_sources闭包。
- node_delegate先复核依赖闭包，再取本任务材料；自有sources仍与materials、labels、periods对应，另用provenance_sources保存自有与实际依赖祖先的完整来源。新材料截断不会按祖先来源误删或错配。
- 生成前再次检查完整来源；成功结果的引用和sections采用完整闭包，供下一层检查和最终save_context来源保存。独立任务只包含自身来源，不继承同轮无关任务。
- 综合模型调用前、最终审核模型调用前也复核当前引用，保留原最终事务校验、用户权限及隐私别名处理。
- [DEVIATION: IFC456 TaskResult] 在现有内部有界字典中新增provenance_sources，仅来源元数据，不进入orchestration诊断，不改变SourceRef四字段，不新增迁移或持久化原文。
- 不修改原INT479或其他测试。旧2.0.0两报告需PM登记SUPERSEDED，当前2.1.0/DRAFT等待复核。
