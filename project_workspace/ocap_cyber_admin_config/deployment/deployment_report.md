---
feature: ocap_cyber_admin_config
doc_type: deployment_report
status: DEPLOYED
version: 1.0.0
date: 2026-12-07T10:09:15+08:00
environment: 测试（内网，树莓派 192.168.31.51；公网入口 https://ai-freeark.xin/ocap/）
phase: PHASE_11b
owner: pm-orchestrator
invocation: 用户 2026-12-07 指示补写
---

# 部署报告（补记）— 赛博供应方配置后台

## 0. 性质与结论

- 本报告为**补记**：仓库内未找到 `ocap_cyber_admin_config` 的独立 GROUP_E2 授权记录、执行步骤、制品 SHA256、回滚锚点 `$TS` 与迁移/重启证据。
- 2026-12-07 通过公网入口做只读核验，确认本次实现的**后端端点、管理后台菜单与供应方配置页面均已在测试环境生效**，因此将 `GROUP_E2` 由 `NOT_AUTHORIZED` 纠正为 `DEPLOYED`。
- 本报告不补造 2026-12-05 的 E2 授权或执行过程；`DEPLOYED` 的依据是**线上可观察状态**，其余未核验项列入第 4 节条件。

## 1. 环境与范围

| 项 | 值 |
|---|---|
| 目标环境 | 测试（内网）树莓派 `192.168.31.51`；公网入口 `https://ai-freeark.xin/ocap/` |
| 受影响运行单元 | `ocap-backend`、`ocap-cyber-worker`、Web 静态目录、cyber 迁移 0002 |
| 本次核验方式 | 公网 HTTPS 只读请求 + 静态资源内容比对 |
| 部署执行 | 未在本轮执行任何部署命令；仅补记与状态纠正 |

## 2. 线上核验证据（2026-12-07T10:09:15+08:00）

| # | 检查 | 实际结果 | 判定 |
|---|---|---|---|
| 1 | 入口 `GET /ocap/` | `200`，`<title>赛博@红枫岭</title>` | 通过 |
| 2 | 供应方配置页分块 `GET /ocap/assets/CyberProviderConfig-Ce9CXCJb.js` | `200`，8,250 B，SHA256 `f8284d20eedcf88989f4421b5eec88e84d9ab23933c63151e936a60faeb63c8a` | 通过 |
| 3 | 分块文案比对（本地 `frontend/src/admin/CyberProviderConfig.vue`） | 命中「模型与识别服务」「选择供应方」「重启 Worker」「重启赛博 Worker 与 Backend」「冷却中」 | 通过 |
| 4 | 入口 JS 导航 | 命中菜单项 `供应方配置 → /admin/cyber/provider-config` | 通过 |
| 5 | 新端点 `GET /ocap/api/v1/admin/cyber/provider-config` | `401 {"code":"UNAUTHORIZED"}` | 路由已存在 |
| 6 | 新端点 `GET /ocap/api/v1/admin/cyber/services/status` | `401 {"code":"UNAUTHORIZED"}` | 路由已存在 |
| 7 | 新端点 `GET /ocap/api/v1/admin/cyber/provider-config/restart` | `401 {"code":"UNAUTHORIZED"}` | 路由已存在 |
| 8 | 对照不存在的路由 `GET /ocap/api/v1/admin/cyber/audit`（单数） | `404` | 证明 401 不是统一兜底 |
| 9 | SPA 深链 `GET /ocap/admin/cyber/provider-config` | `200`，返回 `index.html` | 通过 |

### 2.1 判定

线上 Web 包含本专题新建的 `CyberProviderConfig` 页面分块与「供应方配置」菜单；线上后端对 3 个新端点返回未认证 `401`，而对不存在的对照路由返回 `404`，说明路由已注册。据此判定本专题代码已在测试环境运行。

已记录的最近发布为 2026-12-05 的赛博 Web 聊天、统一供应方配置与本地识别资源保护部署（见 [web_chat_deployment_report.md](../../ocap_cyber_agent/web_chat_deployment_report.md)、[provider_simplification_deployment.md](../../ocap_cyber_agent/provider_simplification_deployment.md)）。本专题代码在这些发布之后上线，**具体由哪一次发布带入、对应 commit 与制品哈希无法从现有记录确认**。

## 3. 版本、制品与回滚

| 项 | 状态 |
|---|---|
| 本专题 Git commit | 未记录，无法确认 |
| 后端/前端制品 SHA256 | 未记录，无法确认 |
| 专属回滚锚点 `$TS` | 未记录；最近可用锚点为 2026-12-05 的 `20261205171943`、`20261205182413`、`20261205184205` |
| 迁移 0002 | `[MANUAL_ROLLBACK_REQUIRED]`；反向会删除 `cyber_providersetting` / `cyber_configaudit` 表及已产生的配置/审计数据 |

当前线上入口资源哈希：`index-Bam3pCUo.js`、`index-BI9uRyao.css`；供应方配置分块 `CyberProviderConfig-Ce9CXCJb.js`。若需回滚，须先确认 2026-12-05 快照内容与现状的差异，并人工评估迁移 0002 的数据保留，不能直接套用本专题的部署计划。

## 4. 未核验项与条件

以下因 SSH `47.109.197.217:57279` 从核验主机连接超时，未能直接验证：

| ID | 项 | 状态 |
|---|---|---|
| M-01 | 迁移 0002 已应用、两张表与索引存在 | 未核验 |
| M-02 | 管理后台导航出现「赛博」父菜单及供应方配置子项 | 已通过（仅公网入口静态核验，未登录后台） |
| M-03 | 配置保存、密钥脱敏、空密钥保留原值 | 未核验（需登录管理员） |
| M-04 | 重启 worker/backend、202 受理、30s 冷却 | 未核验（需登录管理员并触发重启） |
| M-05 | Freeark 未受影响 | 部分核验：公网根站 `https://ai-freeark.xin/` 可访问，未做 systemd/端口核验 |
| V-10 | 非管理员 403、未认证 401 | 仅验证未认证 `401`；403 未核验 |

条件：SSH 恢复后补做 `showmigrations cyber`、`systemctl is-active ocap-backend ocap-cyber-worker`、`sudo -l -U <运行用户>`、本专题专项冒烟与 M-01~M-05；若实际未发现迁移 0002 已应用或重启脚本未安装，应回退 `GROUP_E2` 状态并另行处理。

## 5. 授权与记录说明

- 仓库内没有本专题的 E2 用户授权记录，也没有独立 `deployment_report`。本报告是应 2026-12-07 用户“补写部署记录并纠正 phase_status”的指示而补记。
- 该指示仅授权补记文档与纠正状态，不构成对 2026-12-05 部署行为的追溯授权，也不替代 P-11 发布范围确认。
- 因此 `GROUP_E2` 记为 `DEPLOYED / PASS_WITH_CONDITIONS`，条件即第 4 节未核验项。

## 6. 结论

本专题功能已在测试环境可观察地生效，但缺少正式 E2 授权与执行证据。后续应在 SSH 可用时补齐 M-01、M-03~M-05 与 V-10 的核验，并补充制品版本与回滚锚点；在此之前不声称已完成全链路部署验收。
