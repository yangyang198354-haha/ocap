# 赛博提示词与跨库检索维护说明

## 修改入口

[prompts.py](../backend/apps/cyber/prompts.py) 维护模型指令及统一版本。角色注册和执行诊断共用 VERSION。修改生成协议时同步更新版本和契约测试。运行时的证据、用户问题、权限和预算由调用方提供，不能从模型指令获得权限。

| 要修改的行为 | 提示词入口 | 调用和校验 |
|---|---|---|
| 路由与任务依赖 | route | routing.py、planning.py |
| 角色边界与通常输出 | COMMON、ROLES、expert | expert_request.py、expert_contract.py |
| 法条、公告、案件短回答 | document_lookup、case_records | expert_request.py |
| 跨库条件意见 | conditional_opinion、CONDITIONAL_RETRY | expert_contract.py |
| 公开与查阅权利范围 | DISCLOSURE、DISCLOSURE_RETRY | expert_request.py、expert_contract.py |
| 补查 | EVIDENCE_PLANNER | react.py |
| 综合、人设与直接回答 | SYNTHESIS、persona、direct | synthesis.py、persona.py、orchestrator.py |
| 隐私与事实审核 | ENTITY_DISCOVERY、STATUTE_REVIEW、FACT_REVIEW | privacy.py |
| 交付后风险分析 | RISK | audit.py |

角色人设数据继续使用 definitions/profile.json。能力清单和可用工具由 experts.py 与 skill_registry.py 控制。修改提示词不能取消服务端的访问检查、证据验证或输出审核。

## 请求与调度

- retrieval.py 执行单项读操作并构造来源快照。主协调程序在调用时解析当前计划，以兼容动态补查。
- retrieval_schedule.py 按依赖调度根任务。双任务 Worker 仅在公告、案件均为取证任务且法规查询已确定时允许额外读线程。进程内共用一个额外名额，忙时直接串行。SQLite 和并发上限为 1 的环境也走串行。
- 只有法规查询与原问题相同、依赖恰好是两个根任务、失败策略允许继续、工具及时间预算充足时才预取。预取不产生法律意见。补查完成后才允许使用材料分析，仍须重新验证来源。监测 law_prefetched 时应同时检查各 query 起止时间，单有标记不足以说明操作实际重叠。
- expert_request.py 构造模型消息、引文短编号、模式与重试空间。跨库回答使用 public_record、case_record、rule、analysis 四个可空段落。每个非空段落只含 text 和 quote_refs。服务端生成编号与类型，再走原有的来源、结构、日期和审核校验。旧版 claims 仍可解析。

## cyber-contract-4 的边界

- 对完整的四段式条件意见，严格解析失败后只允许补回固定标记、解开单对象数组、把单个引文编号包装成列表。保留原文、未核实事项和检查结果，再执行完整解析。重复键、矛盾标记、额外字段、未知引文或无效检查均不能通过局部修复。审计事件 expert_local_repair 记录原规则和首次或重试阶段，不记模型正文。
- 仅对满足披露类简答条件且明确询问业主权利的问题检查完整答案。只复述披露义务可能触发 disclosure_scope_missing，允许有依据的否定和不确定结论。措辞检查不能替代事实审核和人工语义评审。
- 在单次执行内按嵌入模型指纹和输入文本合并相同请求。不同输入可在既有并发限制内独立查询。只有取证任务均已结束且仅剩依赖它们的法律任务时，才将取证结果与下一次协调器调用的扣费一起保存。没有发起调用时，扩展计划之前保存原版本。
- 对比时保留历轮的免重试成功率，另报扣除首次局部修复后的原始成功率。重试后的修复不能计作首次成功。

## 回归

在 backend 目录使用项目 Python 环境执行下列本地测试。测试使用 config.test_settings 和本地替身。

```powershell
python manage.py test tests.unit.test_cyber_schedule tests.unit.test_cyber_expert_contract tests.unit.test_cyber_react --settings=config.test_settings --noinput
python manage.py test tests.unit tests.integration tests.e2e --pattern="test_cyber*.py" --settings=config.test_settings --noinput
python -m tests.e2e.cyber_quality_runner --check
```

对真实批次分开统计完整作答、证据覆盖、澄清、固定回复和审核前失败。提前检索会移动计时边界，应同时比较检索加专家、模型时间与后端总执行时间。
