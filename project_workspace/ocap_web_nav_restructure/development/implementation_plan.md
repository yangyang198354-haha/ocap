<file_header>
  <author_agent>software-developer</author_agent>
  <timestamp>2026-12-03T22:33:54+08:00</timestamp>
  <project_name>ocap_web_nav_restructure</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_restructure/architecture/module_design.md</file><file>project_workspace/ocap_web_nav_restructure/requirements/user_stories.md</file></input_files>
  <phase>PHASE_05</phase>
  <status>APPROVED</status>
</file_header>

# 实现计划 — Web 导航栏菜单调整

## 实现概览

模块数 8（MOD-238~245），产品代码改动 7 个文件；因导航信息架构变更，同步最小调整 8 个既有前端测试文件。实现顺序按依赖拓扑：MOD-238 → MOD-239/240/241 → MOD-243 → MOD-242 → MOD-244/245。

## 改动清单（按拓扑顺序）

| 序号 | MOD | 文件 | 新建/修改 | 依赖前置 | 复杂度 | 改动要点 | 状态 |
|---|---|---|---|---|---|---|---|
| 1 | MOD-238 | `frontend/src/layout/menus.js` | 修改 | — | M | 决议更名；新增财务公开（reports/claims/income）；移除 units/tasks 一级项；`visibleMenu` 递归过滤子项；`PORTAL_USER_MENU` 扩为 5 项并带角标键 | DONE |
| 2 | MOD-239 | `frontend/src/layout/SideNav.vue` | 修改 | MOD-238 | L | 补充 `portal.finance: wallet` 图标键 | DONE |
| 3 | MOD-240 | `frontend/src/layout/SubNavBar.vue` | 不修改 | MOD-238 | L | 消费过滤后的 `children`，无需改代码 | DONE |
| 4 | MOD-241 | `frontend/src/portal/PortalUserMenu.vue` | 修改 | MOD-238 | M | 渲染 5 项；`pendingReview` → `pendingReviewCount` 角标，0 不显示 | DONE |
| 5 | MOD-243 | `frontend/src/router/index.js` | 修改 | — | L | `/claims` 默认页；`/claims/todo` 重定向 `?tab=todo` | DONE |
| 6 | MOD-242 | `frontend/src/portal/Claims.vue` | 修改 | MOD-243 | M | 双 Tab、query 同步、`props.section` 兼容、待审批角标与静默 0 | DONE |
| 7 | MOD-244 | `frontend/src/portal/Home.vue` | 修改 | — | L | 管理快捷新增「待办」入口与数量，0 隐藏数字 | DONE |
| 8 | MOD-245 | `frontend/src/portal/BottomTabBar.vue` | 修改 | — | L | 「决议」→「业委会决议」 | DONE |

## 需求追溯（Must Have 故事的全部 AC）

| US | AC | 实现位置 | 状态 | 说明 |
|---|---|---|---|---|
| US-389 | AC-389-01 | `menus.js` PORTAL_MENU `resolutions.label` | DONE | 二级项不变 |
| US-389 | AC-389-02 | `menus.js` `match: ['/resolutions']` + `SideNav.vue` active 逻辑 | DONE | 详情页一级高亮 |
| US-389 | AC-389-03 | `BottomTabBar.vue` allTabs 标签 | DONE | 仅文案变更 |
| US-390 | AC-390-01 | `menus.js` PORTAL_MENU `portal.finance.children` | DONE | 顺序 reports/claims/income |
| US-390 | AC-390-02 | `menus.js` `visibleMenu` 递归过滤 | DONE | 非业委会仅 reports |
| US-390 | AC-390-03 | `menus.js` `match: ['/reports', ...]` | DONE | 保持展开与高亮 |
| US-390 | AC-390-04 | `menus.js` `match` 含 `/income` | DONE | — |
| US-390 | AC-390-05 | 后端权限不变 | DONE | 未改后端 |
| US-391 | AC-391-01 | `Claims.vue` el-tabs + `resolveClaimsTab` 默认 mine | DONE | — |
| US-391 | AC-391-02 | `Claims.vue` `pendingTodoCount` + `loadPendingTodoCount()` | DONE | total 来自 `claimApi.list` |
| US-391 | AC-391-03 | `Claims.vue` `v-if="pendingTodoCount > 0"` | DONE | 0 不渲染 |
| US-391 | AC-391-04 | `Claims.vue` `scope` 由 `activeTab` 派生 | DONE | 内容与原 `/claims/todo` 一致 |
| US-391 | AC-391-05 | `router/index.js` `/claims/todo` redirect | DONE | — |
| US-391 | AC-391-06 | `load()` / `resetAndLoad()` 末尾 `loadPendingTodoCount()` | DONE | 处理后刷新，0 隐藏 |
| US-392 | AC-392-01 | `menus.js` 移除 units 一级项 | DONE | — |
| US-392 | AC-392-02 | `menus.js` PORTAL_USER_MENU 顺序 | DONE | — |
| US-392 | AC-392-03 | `PortalUserMenu.vue` `allowedCommands` 自动包含新路由 | DONE | — |
| US-392 | AC-392-04 | `UnitsIdentity.vue` 未改动 | DONE | 页内权限不变 |
| US-392 | AC-392-05 | `PortalUserMenu.vue` `badgeCount` | DONE | 0 不显示 |
| US-393 | AC-393-01 | `menus.js` 移除 tasks 一级项 | DONE | — |
| US-393 | AC-393-02 | `Home.vue` 管理快捷「待办」+ `tasksCount` | DONE | — |
| US-393 | AC-393-03 | `Home.vue` 链接 `/tasks` | DONE | 页面不变 |
| US-393 | AC-393-04 | `Home.vue` 现有 management 区块权限判断未改 | DONE | — |
| US-393 | AC-393-05 | `Home.vue` `v-if="tasksCount > 0"` | DONE | 0 隐藏数字 |
| US-394 | AC-394-01 | `PortalLayout.vue` 抽屉复用 `visibleMenu` 结果 | DONE | 无代码改动 |
| US-394 | AC-394-02 | `BottomTabBar.vue` 仅改文案 | DONE | — |
| US-394 | AC-394-03 | `SubNavBar.vue` 消费 finance children | DONE | 无代码改动 |
| US-395 | AC-395-01 | `router/index.js` `/claims` | DONE | 默认 mine |
| US-395 | AC-395-02 | `router/index.js` `/claims/todo` redirect | DONE | — |
| US-395 | AC-395-03 | `router/index.js` `/tasks`、`/units*` 未改动 | DONE | — |
| US-395 | AC-395-04 | `router/index.js` `/reports`、`/income` 未改动 | DONE | — |

## 迁移

无。

## 架构偏差

| 偏差 | 原 ADR/IFC | 原因 | 影响 |
|---|---|---|---|
| 财务公开父项 key 由 `finance` 改为 `portal.finance`，子项改为 `portal.finance.*` | MOD-238 | `ADMIN_MENU` 已存在 `finance` 与 `finance.claims`，测试 TC-UNIT-811 要求全菜单 key 唯一 | 仅内部 key 命名；运行行为、图标与可见性与设计一致（SideNav 新增 `portal.finance` 图标键） |

## 开放问题

- [ASSUMPTION] Tab 切换使用 `router.replace` 更新 query，不新增历史记录（遵循 ADR-215/218）。
- [ASSUMPTION] 切回「我提交的」时 URL 规范化为 `/claims`（不带 `tab=mine`），保持旧地址干净。
