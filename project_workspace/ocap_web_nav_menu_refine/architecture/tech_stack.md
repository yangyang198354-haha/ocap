<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-04T09:58:40+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/requirements/requirements_spec.md</file><file>project_workspace/ocap_web_nav_menu_refine/architecture/architecture_design.md</file></input_files>
  <phase>PHASE_03,PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

# 技术栈 — Web 用户菜单文案与导航顺序细化

## 技术选型表

| 类别 | 选型 | 版本（出处） | 新增/沿用 | 理由 | 关联 REQ | 风险 |
|---|---|---|---|---|---|---|
| 前端框架 | Vue 3 | ^3.5.13（`frontend/package.json:23`） | 沿用 | 现有 SPA 框架 | REQ-FUNC-415~420 | 无 |
| 前端路由 | vue-router 4 | ^4.4.5（`frontend/package.json:24`） | 沿用 | 复用现有门户子路由与全局守卫 | REQ-FUNC-418、419 | 无 |
| 前端 UI | Element Plus | ^2.8.7（`frontend/package.json:21`） | 沿用 | 页面标题/卡片等沿用现有组件风格 | REQ-FUNC-419 | 无 |
| 构建 | Vite | ^6.0.1（`frontend/package.json:30`） | 沿用 | 现有构建链 | REQ-FUNC-419 | 无 |
| 前端测试 | Vitest | ^2.1.9（`frontend/package.json:31`） | 沿用 | 现有测试基线 | 全部 | 无 |
| 小程序框架 | uni-app | ^3.0.0-4060620250520001（`miniprogram/package.json:13`） | 沿用 | 现有小程序工程 | REQ-FUNC-421 | 无 |
| 小程序 Vue | Vue 3 | ^3.5.13（`miniprogram/package.json:17`） | 沿用 | 现有运行时 | REQ-FUNC-421 | 无 |
| 小程序测试 | Vitest | ^2.1.9（`miniprogram/package.json:25`） | 沿用 | 现有测试基线 | REQ-FUNC-421 | 无 |
| 后端 | Django + DRF | 画像 P1；本次不改 | 沿用 | 无后端改动（C-101） | — | 无 |
| 部署 | tar + scp + nginx 静态目录 | 画像 P7 | 沿用 | 与既有测试环境一致 | — | 无 |
| 新增依赖 | 无 | — | — | 本次仅文案与只读页面 | — | 无 |

## 技术风险

| 级别 | 风险 | 缓解措施 |
|---|---|---|
| Medium | Web 与小程序隐私文案为两份常量，升级时可能不同步 | C-100 约束 + 测试断言 6 小节标题与版本号一致；后续可考虑由后端统一提供（本次按 C-101 不做） |
| Low | 既有测试大量硬编码旧文案与旧顺序，更新不完整会导致回归失败 | module_design 已列测试影响清单；GROUP_C 更新后由 GROUP_D 全量复跑核对 |
| Low | 用户菜单新增一项后窄屏列表变长 | 入口文案短、列表可滚动，测试覆盖窄屏“我的”页顺序 |
