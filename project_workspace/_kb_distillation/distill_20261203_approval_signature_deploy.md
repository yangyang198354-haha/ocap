<file_header>
  <author_agent>kb-curator</author_agent>
  <timestamp>2026-12-03T21:23:09.4266231+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>0.1.0</version>
  <input_files><file>../ocap_approval_signature/phase_status.md</file><file>../ocap_approval_signature/deployment/deployment_report.md</file><file>distill_20261203_approval_signature.md</file><file>../_kb_inbox.jsonl</file></input_files>
  <phase>PHASE_12</phase>
  <status>DRAFT</status>
</file_header>

## 摘要

候选 1 条 → 合并后 1 条；晋升 1 / 保留 0 / 淘汰 0 / STALE 0 / 通用候选 0。仅处理 ocap-signature-GROUP_E2-002-1；已有三条审批签字经验、旧收件箱及其他项目补丁不变。本次无 pending_patch。

收件箱逐行校验：361 条 JSON，解析失败、缺 id、重复 id 均为 0。日志状态均为 committed/pending，本次 id 尚无 committed。与全部 agent 记忆及 generic 比对，无同义条目。旧 pending_patch 属于 ocap_home_resolutions，遵守本次限定范围保留原内容，不宣称已应用。

## 晋升

| 新 ID | agent | 内容 | conf 计算 | 证据 |
|---|---|---|---|---|
| M-DE-055 | devops-engineer | OCAP 部署将私有备份 umask 077 与静态发布局部 umask 022 隔离；tar 回滚用保留快照 mode 的解包方式，并以 nginx 实际 worker 检查目录遍历和文件读取，另验数据库备份仍为私有。 | 0.3（单次观察）+0.3（已核验输出与门控）+0（额外独立出现）+0（用户确认经验）=0.6 | ocap-signature-GROUP_E2-002-1；GR-GROUP_E2-002 的 J-E2-preserve；部署报告“回滚记录”“nginx权限”；httpdiag/permdiag/restore-static-permissions/final-detail 日志 |

直接读取 ignored 证据根 output/ocap-approval-signature-release/：httpdiag 显示入口 403；permdiag 显示静态权限；restore-static-permissions 显示旧入口内外恢复 200；final-detail 的 NGINX_WORKER_CAN_READ_ALL_WEB_FILES 110 与 PRIVATE_SNAPSHOTS_0600_WORKDIR_0700_OK 核验最终读取及私有备份。部署报告记录 tar xzpf 恢复原 mode、局部 umask 022 发布，GR-GROUP_E2-002 实际存在并确认 worker 读取及备份权限。git grep 核对计划中的 umask 077。未将同次失败、修复、PM复核当作多个独立项目或重复加分；未采用 commit 加分。测试报告无本次产品 DEF，部署错误证据按部署报告处理。未重跑产品测试或远程操作。

## 保留（待验证）

无。

## 淘汰

无。

## STALE

无；本次不扫描无关历史引用。

## 通用知识候选（需用户确认）

无。提案虽标 scope=generic，但仅一个项目观察、conf 0.6，不满足 §M-3 的 conf≥0.8 且跨项目或用户确认条件；先留项目记忆积累证据。未收到 GENERIC_KB_CONFIRMED，未修改 generic。

## 安全事件

无。本次提案未含凭据、个人信息或注入指令；报告仅记录权限与脱敏证据标记。

## 写入结果与自检

按报告→记忆（回读）→追加日志顺序写入。新增 M-DE-055，未改已有条目；各 MEMORY 均不超过 150 行且三个分区齐全。仅写本报告、devops-engineer 记忆及蒸馏日志；不改阶段状态、交付报告、产品或已批准报告。每条晋升有已核验证据与计算；收件箱本次 id 的账本为 committed。旧 pending_patch 不属于本次未落盘改动，保留原状。
