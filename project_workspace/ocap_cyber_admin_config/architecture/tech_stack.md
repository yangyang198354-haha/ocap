<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-05T12:15:39.0763155+08:00</timestamp>
  <project_name>ocap_cyber_admin_config</project_name>
  <version>1.0.0</version>
  <input_files>
    <file>architecture/architecture_design.md</file>
    <file>architecture/module_design.md</file>
    <file>../ocap_cyber_agent/architecture/tech_stack.md</file>
    <file>../../backend/requirements.txt</file>
  </input_files>
  <phase>PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

## 技术选型表

本专题为 INCREMENTAL，沿用 `ocap_cyber_agent` 已批准技术栈（画像 P1），**不新增任何第三方依赖**；重启能力用 Python 标准库 `subprocess` 调用目标机白名单脚本实现。

| 类别 | 选型 | 版本（出处） | 新增/沿用 | 理由 | 关联 REQ | 风险 |
|---|---|---|---|---|---|---|
| 后端框架 | Django + DRF | 目标 5.2.x（已部署基线）；本机 6.0 仅测试，不参与部署（画像 P1、P7） | 沿用 | 既有 cyber app 已运行于该栈 | 全部 | 本机/目标版本差异已在基线评估，本次不改依赖 |
| 数据存储 | MySQL（ocap 库） | 沿用现有连接 | 沿用（新增 2 张表） | 供应方配置与审计持久化，与 Freeark 库隔离（C-431） | 440/442/445/100 | DB 成为配置权威源，DB 不可用时须回退 env/503（ADR-405） |
| 进程管理 | systemd（ocap-cyber-worker、ocap-backend） | 沿用既有 unit | 沿用 | 重启目标；通过限定命令触发（C-432） | 443/448/100 | 后端自重启可能丢响应——用脚本后台化缓解（ADR-407） |
| 权限 | `IsAdmin`（core/permissions.py） | 沿用 | 沿用 | 与现有赛博管理页一致（REQ-FUNC-447） | 447/98 | 所有管理员均可配密钥——按用户 Q3 决策接受；密钥脱敏降低风险 |
| 前端 | Vue 3 + Vite + 既有 AdminLayout/菜单 | 沿用（新增 1 页面 + 路由/菜单项） | 沿用 | 与现有后台一致，最小改动 | 440/441 | 路由+菜单+权限三处须闭环（ADR-408） |
| 重启触发 | 目标机白名单脚本 + sudoers 免密 | 新增（基础设施，非库） | 新增 | 满足 Q2“免密 sudo 限定命令”且防任意执行 | 443/448/98 | sudoers 配置错误可致重启失败——E2 部署时核验；回滚可移除 |
| 进程内缓存 | dict + TTL（标准库） | 新增 | 新增 | 供应方配置 5 秒缓存，平衡即时生效与 DB 压力（ADR-405） | 442/99 | 多进程缓存各自失效 ≤5 秒，可接受 |

无新增第三方包，故无许可证/维护风险增量；`requirements.txt` 不变。

## 技术风险

| 级别 | 风险 | 缓解 |
|---|---|---|
| High | 后端在请求内自重启导致 HTTP 响应丢失（ADR-407） | 白名单脚本把 `systemctl restart` 后台化（`sleep 1` 后执行）并立即退出，view 先返回 202；前端轮询服务状态直到恢复 |
| High | 供应方 api_key 明文存数据库（module_design 数据迁移） | 本专题不做静态加密（[ASSUMPTION]）；缓解=IsAdmin 才可读写、GET 掩码、日志/审计 `[REDACTED]`、DB 访问仅限 ocap 服务账户；如要求加密须另开专题评估 |
| Medium | sudoers/脚本配置不当导致重启 429 或失败 | E2 部署步骤包含写入脚本 + sudoers + `sudo -n` 验证 + 一次真实重启核验；失败回滚移除规则 |
| Medium | 容量上限与 nginx `client_max_body_size`（实际 60m）不一致导致 413 | ADR-409 把 max_file_bytes 上限设为 60MiB 与 nginx 对齐；部署偏差 D-03 在 E1/E2 注明 |
| Low | 供应方即时生效依赖 5 秒缓存，worker/backend 双进程最长 5 秒延迟 | 写入后主动失效本进程缓存；对端 ≤TTL 后生效，满足 REQ-NFUNC-99“下一个请求即生效”的工程近似 |
| Low | “清空已存密钥”不支持（仅替换） | 如用户需要，C 阶段可加“重置为未配置”动作；当前不实现，记入开放问题 A-04 |
