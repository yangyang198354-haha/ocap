# test-engineer 项目记忆

> 文件不存在或为空时视为没有项目经验；只有 kb-curator 维护「已验证」「用户偏好与禁止项」。

## 已验证

- [M-TE-051] OCAP support.api 自动为旧审批请求补签字字段；必签负例须使用原始 APIClient 请求，并断言动作和正文快照均未产生。— conf 0.6 · 证据 support.py:51 / TC-INT-7101 / GR-GROUP_D-001（ocap_approval_signature）· 首见 2026-12-03 · 命中 1

- M-TE-042（conf 0.6）："错位泄漏"类缺陷要**双向断言**：不仅测动作被拒，还要断言主体根本不出现在错误的收件箱（`/approval/tasks` count=0），且同时出现在正确的收件箱（`/resolutions?scope=todo` 命中）。写入校验（创建/更新）与数据迁移都要有用例。`test_settings` 禁用迁移（MIGRATION_MODULES→None），所以数据迁移的清理逻辑用 `importlib` 取出函数后直接 `clean(global_apps, None)` 调用验证，不依赖 migrate。证据：tests/integration/test_half_majority_flow_approvers.py、tests/e2e/test_half_majority_no_approver_journey.py。

- [M-TE-052] 改名类跨端需求（Web + 小程序）要同时映射两层旅程用例；只改 Web 断言会漏掉小程序 Tab/面板文案。菜单改名还需同步身份页 Tab、正文引用与窄屏总览。— conf 0.6 · 证据 GR-D-001 / layout_e2e.spec.js、miniprogram/tests/navigation_ia.spec.js / privacy_page.spec.js（ocap_web_nav_menu_refine）· 首见 2026-12-04 · 命中 1

## 用户偏好与禁止项

## 待验证
