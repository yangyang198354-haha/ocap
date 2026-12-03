<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-03T22:10:29+08:00</timestamp>
  <project_name>ocap_web_nav_restructure</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_restructure/requirements/requirements_spec.md</file><file>project_workspace/ocap_web_nav_restructure/requirements/user_stories.md</file><file>project_workspace/ocap_web_nav_restructure/architecture/architecture_design.md</file></input_files>
  <phase>PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

# 模块设计 — Web 导航栏菜单调整

## 模块总览

| MOD | 名称 | 文件（修改现有） | 职责 | 覆盖需求/US | 依赖 |
|---|---|---|---|---|---|
| MOD-238 | 导航配置与可见性 | `frontend/src/layout/menus.js` | 调整 `PORTAL_MENU` 结构；扩展 `PORTAL_USER_MENU`；递归过滤子项 | REQ-FUNC-405~411、REQ-NFUNC-089 / US-389、US-390、US-392 | — |
| MOD-239 | 左侧导航渲染 | `frontend/src/layout/SideNav.vue` | 补充 `finance` 图标键；沿用现有角标渲染 | REQ-FUNC-406、REQ-FUNC-409、REQ-FUNC-414 / US-390、US-391、US-392 | MOD-238 |
| MOD-240 | 页顶二级切换条 | `frontend/src/layout/SubNavBar.vue` | 无结构变更，消费过滤后的子项 | REQ-FUNC-413、REQ-NFUNC-089 / US-394 | MOD-238 |
| MOD-241 | 右上角用户下拉 | `frontend/src/portal/PortalUserMenu.vue` | 渲染五项用户菜单，含同住人待审批角标 | REQ-FUNC-411、REQ-FUNC-414 / US-392 | MOD-238 |
| MOD-242 | 报销/备用金双 Tab | `frontend/src/portal/Claims.vue` | 页面内双 Tab、URL 同步、待审批角标 | REQ-FUNC-408、REQ-FUNC-409、REQ-NFUNC-088、REQ-NFUNC-090 / US-391 | MOD-243 |
| MOD-243 | 路由与旧地址兼容 | `frontend/src/router/index.js` | `/claims` 与 `/claims/todo` 统一到双 Tab 页面并保持旧地址可用 | REQ-NFUNC-088 / US-395 | — |
| MOD-244 | 首页管理快捷「待办」 | `frontend/src/portal/Home.vue` | 管理快捷新增「待办」入口与数量，0 隐藏数字 | REQ-FUNC-412、REQ-NFUNC-090 / US-393 | — |
| MOD-245 | 窄屏底部 Tab 文案 | `frontend/src/portal/BottomTabBar.vue` | 仅「决议」→「业委会决议」 | REQ-FUNC-413 / US-394 | — |

## 模块详情

### MOD-238 导航配置与可见性（修改 `frontend/src/layout/menus.js`）

目标 `PORTAL_MENU` 一级项顺序（`audience` 沿用现有取值）：

1. `home` 主页 `/`
2. `resolutions` 业委会决议（子项不变：公开决议 `/resolutions`、我发起的 `/resolutions/mine`、待我表决 `/resolutions/todo`）
3. `polls` 投票/调查 `/polls`
4. `finance` 财务公开（`children` 按顺序）：
   - `finance.reports` 财务报表 `/reports`（`audience: 'all'`）
   - `finance.claims` 报销/备用金 `/claims`（`audience: 'committee'`）
   - `finance.income` 收入表 `/income`（`audience: 'committee'`）
5. `info` 信息公开 `/info`

移除：`units`（我的房屋）一级项；`tasks`（待办）一级项。原 `claims`、`income`、`reports` 三个一级项并入 `finance`。

`PORTAL_USER_MENU` 顺序（五项）：个人资料 `/me/profile`、我的身份与房屋 `/units`、我的认证与申诉 `/units/appeal`、我的同住人申请 `/units/applications`、系统设置 `/me/settings`。前三项中的「我的身份与房屋」增加 `badge: 'pendingReview'`（REQ-FUNC-414）。

**IFC-468** `visibleMenu(menu: MenuNode[], ctx: VisibilityContext): MenuNode[]`
- 入参 `MenuNode`（JSDoc typedef）：`{ key: string, label: string, audience?: 'all'|'committee', match: string[], to?: string, children?: MenuNode[], activeOn?: string[], badge?: 'pendingReview' }`
- 入参 `VisibilityContext`：`{ isCommittee: boolean }`
- 行为：对一级项按 `audience` 过滤；若该项有 `children`，对 `children` 递归应用同一规则；过滤后 `children` 为空数组时，该一级项仍保留（本需求 `finance` 至少保留 `reports`）。
- 鉴权：纯前端展示过滤，不替代后端权限；直接访问受限路由仍由后端返回 403（REQ-NFUNC-089）。
- 输入校验：非数组返回 `[]`；`ctx` 缺省时按 `isCommittee=false` 处理（沿用 `menus.js:99-102` 现状）。

**IFC-469** `resolveActive(menu: MenuNode[], path: string): { node: MenuNode|null, leaf: MenuNode|null }`
- 签名与返回结构不变；需保证 `/reports`、`/income`、`/claims` 均解析到 `finance` 一级项，`/claims` 与 `/claims/todo` 解析到 `finance.claims`。

### MOD-239 左侧导航渲染（修改 `frontend/src/layout/SideNav.vue`）

- 在 `ICONS` 映射（`SideNav.vue:54`）补充 `finance: 'wallet'`。
- 其余渲染逻辑不变；子项过滤由 MOD-238 的 `visibleMenu` 结果保证，`badgeCount`（`SideNav.vue:78`）沿用现有 `pendingReview` 角标。

### MOD-240 页顶二级切换条（修改 `frontend/src/layout/SubNavBar.vue`）

- 无模板与逻辑变更；入参 `items` 为 `resolveActive` 命中一级项的 `children`。因 `menu` 已递归过滤，窄屏切换条自动只显示当前身份可见的子项（REQ-NFUNC-089）。

### MOD-241 右上角用户下拉（修改 `frontend/src/portal/PortalUserMenu.vue`）

- 渲染 `PORTAL_USER_MENU`（五项），在 `el-dropdown-item` 内按 `item.badge` 渲染角标；角标数量取 `useHousingStore().pendingReviewCount`，为 0 时不渲染（REQ-FUNC-414）。
- `allowedCommands` 由 `PORTAL_USER_MENU.map(item => item.to)` 生成，自动包含 `/units`、`/units/appeal`、`/units/applications`；未知命令仍忽略（沿用 `PortalUserMenu.vue:38`、`:52`）。
- 退出登录项保持分隔线置底。

### MOD-242 报销/备用金双 Tab（修改 `frontend/src/portal/Claims.vue`）

**IFC-471** `resolveClaimsTab(route: RouteLocationNormalized): 'mine' | 'todo'`
- 规则：`route.query.tab === 'todo'` → `'todo'`；`route.query.tab === 'mine'` 或缺失 → `'mine'`；其他值 → `'mine'`。
- 兼容：为使旧地址 `/claims/todo` 生效，MOD-243 将其重定向到 `/claims?tab=todo`；组件同时保留对 `props.section === 'todo'` 的兼容读取。

**IFC-472** `ClaimsPendingBadgeSource`（消费现有接口，无后端变更）
- 调用 `claimApi.list({ scope: 'todo', page_size: 1 })`（`frontend/src/shared/api.js:104`）。
- 响应沿用现有分页结构，读取 `total: number`（`backend/apps/claims/views.py:251` 的 `page_response`）。
- 失败处理：静默按 0 处理，不弹错误（REQ-NFUNC-090）。

页面行为：
- 顶部使用 `el-tabs`，两个 Tab：`mine`「我提交的」、`todo`「待我审批」；`todo` 标签内渲染 `el-badge`（与 `UnitsIdentity.vue:67-75` 一致），数字为 N，N=0 不渲染。
- 切换 Tab：`router.replace({ path: '/claims', query: { tab } })`，并触发列表按 `scope` 重新加载（沿用现有 `watch(scope, resetAndLoad)`，`Claims.vue:392`）。
- 默认 Tab：`mine`。

### MOD-243 路由与旧地址兼容（修改 `frontend/src/router/index.js`）

| 旧/新路径 | 处理 | 说明 |
|---|---|---|
| `/claims` | `component: ClaimsPage`，不再固定 `props.section` | 默认「我提交的」 |
| `/claims/todo` | `redirect: { path: '/claims', query: { tab: 'todo' } }` | REQ-NFUNC-088、US-395 |
| `/units`、`/units/appeal`、`/units/applications`、`/units/pick` | 保持不变 | 从右上角下拉进入 |
| `/units/review`、`/units/appeals` | 保持现有 redirect | 不改动 |
| `/tasks`、`/reports`、`/income` | 保持不变 | `/reports`、`/income` 由 `finance` 子项进入 |

### MOD-244 首页管理快捷「待办」（修改 `frontend/src/portal/Home.vue`）

- 在 `management` 区块（`Home.vue:136-160`）的快捷项列表中新增「待办」入口，跳转 `/tasks`。
- 数量取现有 `tasksCount`（`Home.vue:261`）；`tasksCount > 0` 时显示数字，为 0 时隐藏数字（REQ-FUNC-412、CL-006）。
- 仅业委会成员看到该区块，沿用现有 `CONTENT_ORDER`/权限判断，不改动。

### MOD-245 窄屏底部 Tab 文案（修改 `frontend/src/portal/BottomTabBar.vue`）

- `allTabs` 中 `{ label: '决议', to: '/resolutions' }` 的 `label` 改为 `业委会决议`（`BottomTabBar.vue:23`）。
- 其余 Tab 数量、文案、跳转不变（CL-002）。

## 需求覆盖表

| REQ | US | MOD |
|---|---|---|
| REQ-FUNC-405 | US-389 | MOD-238、MOD-245 |
| REQ-FUNC-406 | US-390 | MOD-238、MOD-239 |
| REQ-FUNC-407 | US-390 | MOD-238、MOD-243 |
| REQ-FUNC-408 | US-391 | MOD-238、MOD-242、MOD-243 |
| REQ-FUNC-409 | US-391 | MOD-239、MOD-242 |
| REQ-FUNC-410 | US-390 | MOD-238、MOD-243 |
| REQ-FUNC-411 | US-392 | MOD-238、MOD-241 |
| REQ-FUNC-412 | US-393 | MOD-238、MOD-244 |
| REQ-FUNC-413 | US-394 | MOD-238、MOD-240、MOD-245 |
| REQ-FUNC-414 | US-392 | MOD-238、MOD-241 |
| REQ-NFUNC-088 | US-395 | MOD-242、MOD-243 |
| REQ-NFUNC-089 | US-390 | MOD-238、MOD-240 |
| REQ-NFUNC-090 | US-391、US-393 | MOD-242、MOD-244 |

## 依赖关系

- MOD-239 → MOD-238（消费 `visibleMenu` / `PORTAL_MENU`）
- MOD-240 → MOD-238（消费 `resolveActive`）
- MOD-241 → MOD-238（消费 `PORTAL_USER_MENU`）
- MOD-242 → MOD-243（依赖路由 query 映射）
- MOD-244、MOD-245 独立

已检查：无循环依赖。

## 数据迁移

无（无数据库字段、表或索引变更；无后端接口变更）。

## 受影响的运行单元 / 构建

- Web 前端：需重新构建（`npm run build -- --base=/ocap/`）并发布静态产物；`VITE_API_BASE=/ocap/api/v1`。
- 后端：无接口、无迁移、无配置变更，无需重启。
- 小程序：不涉及。

## 领域与外部依赖出处

不适用（本次不涉及画像 P11-3 的微信登录、短信或邮件 API；所有数据来自现有 `claimApi` 与 `/me` 身份缓存）。
