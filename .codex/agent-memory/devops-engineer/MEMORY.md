# devops-engineer 项目记忆

> 文件不存在或为空时视为没有项目经验；只有 kb-curator 维护「已验证」「用户偏好与禁止项」。

## 已验证

- [M-DE-055] OCAP 部署将私有备份 umask 077 与静态发布局部 umask 022 隔离；tar 回滚保留快照 mode，以 nginx 实际 worker 验证目录遍历和文件读取，并单独核验数据库备份仍为私有。— conf 0.6 · 证据 GR-GROUP_E2-002 / deployment_report 回滚记录 / httpdiag、permdiag、restore-static-permissions、final-detail 日志（ocap_approval_signature）· 首见 2026-12-03 · 命中 1

- [M-DE-054] OCAP 小程序平铺源码通过 scripts/uni.cjs 设置 UNI_INPUT_DIR；CI 在 vitest 后运行真实 build:mp-weixin，测试通过不能替代编译验证。— conf 0.6 · 证据 uni.cjs:7 / ci.yml:112 / GR-GROUP_B-002 / GR-GROUP_C-001 / GR-GROUP_E1-001（ocap_approval_signature）· 首见 2026-12-03 · 命中 1

- M-DE-043（conf 0.6）：纯数据清理迁移（RunPython，reverse=noop）部署与回滚安全——reverse 不删表/字段，无结构损失；若部署前已在目标库做过**等价且幂等**的清理（本例删 HALF_MAJORITY 流程的 FlowApprover + 置空快照 approver_ids），`migrate` 再次运行仍安全。注意：有意新增迁移时，预检 #9"未应用=0"不适用——出现 1 条 unapplied 正是本次变更，由 DEPLOY-004 应用，不要当异常停止。证据：migrations/0002、部署锚点 TS 20261118194852、deployment_plan DEPLOY-004。

- [M-DE-056] 纯静态前端发布沿用 tar 快照锚点 + `ocap.new` 原子替换，不重启 ocap-backend、不 reload nginx；新增 SPA 路由（如 `/ocap/me/privacy`）必须在 DEPLOY-004 单独 curl 深链验证 200，并 grep 制品确认新文案已进 bundle。— conf 0.6 · 证据 GR-E1-001 / deployment_plan.md / .github/workflows/ci.yml（ocap_web_nav_menu_refine）· 首见 2026-12-04 · 命中 1

## 用户偏好与禁止项

## 待验证
