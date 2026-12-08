<file_header>
<author_agent>system-architect</author_agent><timestamp>2026-12-07T22:16:36+08:00</timestamp><project_name>ocap_cyber_observability</project_name><version>1.0.0</version><input_files><file>requirements/requirements_spec.md</file><file>architecture/module_design.md</file></input_files><phase>PHASE_03,PHASE_04</phase><status>APPROVED</status>
</file_header>

## 技术选型表

|类别|选型与版本出处|新增/沿用|理由/关联REQ|风险|
|---|---|---|---|---|
|后端|Python现有环境；Django>=5.2,<6.0、DRF>=3.15,<4，backend/requirements.txt|沿用|事务权限及事件生命周期，466～475|目标实际版本需部署前核实|
|编排|langgraph==1.2.25，requirements.txt|沿用|固定计划及实际Send，469|不升级依赖，不将事件变重规划|
|存储|既有MySQL测试机/SQLite测试，profile P4/P7|沿用|CyberEvent和CyberTrace持久化，471～475|并行写入必须Question锁及有效lease|
|传输|既有授权HTTP SSE，views.py Stream及双端cyberStream.js|沿用|恢复和去重，468～471|旧error抛出前须保留过程；流中gap需重连|
|Web|Vue^3.5.13、Vite^6.0.1，frontend/package.json|沿用|过程卡与后台时间线|新组件保留既有主题和无障碍交互|
|小程序|uni-app^3.0.0-4060620250520001、Vue^3.5.13；miniprogram/package.json|沿用|与Web同语义，468～471|真机未验证不可冒称通过|
|日志|标准库JSON/文件轮转，版本随Python；数据库诊断由既有worker主进程单写导出|新增代码、无第三方依赖|473/474/NFUNC106|文件失败不能影响已完成答复，容量硬上限64MiB/30天|
|测试|Django test runner；Vitest^2.1.9，双端package.json|沿用|24AC实跑、baseline零新增失败|mock外部服务不能mock真实图来冒充委派|
|部署|Pi tar/scp/systemd，画像P7及现有worker单元|沿用|仅既有环境|双venv、新0006、双端重新构建需纳入E1|

无新增第三方依赖、许可证或维护关系；本轮不联网核查版本，不声称上表范围版本即目标精确安装版本。FreeArk为本地源码参考，不引入其依赖或远程服务。

## 技术风险

- High：任意动态query/异常文本作为进度可能审核前泄露。只允许枚举/固定文案和数字，reject未知键；日志不记录原始模型输出或CoT。D须注入隐私/凭据字符串验证三个投影零泄漏。
- High：Profile免审扩大导致个人信息通行。精确自介作用域、两个受控类型词，电话号码/证件与其他实体仍审查，恶意Profile回归必测。
- High：迟到并行任务/旧attempt覆盖终态。事务内Question→Job锁、state/lease fencing，client terminal latch；必须真实并行和取消/重试组合测试。
- Medium：日志轮转/重复导出。仅监督主进程写、trace_id关联、flush后推进、硬64MiB/30天，重启幂等核对；不新增共享多进程文件handler。
- Medium：观测事件过量或DB故障。128过程/256诊断上限、2KiB/4KiB字段限制，保留终态并标截断；持久化失效闭合请求，日志导出失败仅安全告警。
- Medium：模型分类错误的纠正消耗预算。冻结前最多一次，在现有预算内；不能通过创建新Budget绕过限额。
- Low：旧历史没有新字段。{}默认及available=false，保留旧trace并明确详情缺失，不推导虚假子任务。

以上容量值为可测设计上限而非已测量性能；D需实跑后台三层/双端契约与两端完整过程展示，记录人工真实模型/设备边界。
