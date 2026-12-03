<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-03T22:10:29+08:00</timestamp>
  <project_name>ocap_web_nav_restructure</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_restructure/requirements/requirements_spec.md</file><file>project_workspace/ocap_web_nav_restructure/architecture/module_design.md</file></input_files>
  <phase>PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

# 技术选型 — Web 导航栏菜单调整

## 技术选型表

| 类别 | 选型 | 版本（出处） | 新增/沿用 | 理由 | 关联 REQ | 风险 |
|---|---|---|---|---|---|---|
| 前端框架 | Vue 3 | `^3.5.13`（`frontend/package.json:23`） | 沿用 | 现有栈，不引入新框架 | 全部 | 低 |
| 路由 | vue-router 4 | `^4.4.5`（`frontend/package.json:24`） | 沿用 | 现有路由与 redirect 模式 | REQ-NFUNC-088 | 低 |
| UI 组件 | Element Plus | `^2.8.7`（`frontend/package.json:21`） | 沿用 | 现有 `el-tabs`、`el-badge`、`el-dropdown` 即可满足 | REQ-FUNC-408、REQ-FUNC-409、REQ-FUNC-411 | 低 |
| 状态 | Pinia | `^2.1.7`（`frontend/package.json:22`） | 沿用 | 复用 `housing` store 的角标数据 | REQ-FUNC-414 | 低 |
| HTTP | axios | `^1.7.9`（`frontend/package.json:20`） | 沿用 | 复用 `shared/api.js` 既有封装 | REQ-FUNC-409 | 低 |
| 构建 | Vite | `^6.0.1`（`frontend/package.json:30`） | 沿用 | 现有构建方式 | 部署 | 低 |
| 测试 | Vitest + @vue/test-utils | `^2.1.9` / `^2.4.6`（`frontend/package.json:31`、`:28`） | 沿用 | 现有前端测试框架 | 验证 | 低 |
| 新增第三方依赖 | 无 | — | — | 本次不需要新依赖 | — | 无 |

## 技术风险

| 等级 | 风险 | 缓解措施 |
|---|---|---|
| High | 无 | — |
| Medium | 菜单结构变更后旧地址或深链解析失败 | 保留全部旧路由（MOD-243），测试覆盖 `/claims/todo`、`/units/*`、`/reports`、`/income` 直达 |
| Medium | 子项递归过滤导致当前页无法高亮或切换条为空 | `resolveActive` 以未过滤树解析当前路径；`finance` 始终保留「财务报表」子项 |
| Low | 角标数量请求失败影响页面 | 静默按 0 处理，不弹错误（REQ-NFUNC-090） |
| Low | Tab 与 URL 状态不同步 | 统一由 `resolveClaimsTab` 读取 query，切换时 `router.replace` |
