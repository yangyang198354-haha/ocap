<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-03T22:10:29+08:00</timestamp>
  <project_name>ocap_web_nav_restructure</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_restructure/requirements/requirements_spec.md</file><file>project_workspace/ocap_web_nav_restructure/requirements/user_stories.md</file></input_files>
  <phase>PHASE_03</phase>
  <status>APPROVED</status>
</file_header>

# 架构设计 — Web 导航栏菜单调整

## 架构概览

本次改动位于现有系统前端 SPA 的导航与页面组织层（INCREMENTAL），不涉及后端、数据库与小程序端。改动集中在 `frontend/src/layout/`、`frontend/src/portal/`、`frontend/src/router/` 三处现有目录，不新增运行时组件。

关键质量属性：
- REQ-NFUNC-088：旧地址与深链保持可访问。
- REQ-NFUNC-089：一级菜单全员可见、子项按业委会身份过滤，权限仍以后端为准。
- REQ-NFUNC-090：数量角标静默刷新，失败不阻断，数量为 0 不显示。

## 部署视图

| 组件 | 运行单元 | 环境 |
|---|---|---|
| Web 前端（Vue SPA） | `frontend/` 构建为静态产物（`npm run build -- --base=/ocap/`） | 测试（内网 192.168.31.51:8090 / 外网 ai-freeark.xin/ocap/） |
| 后端 API | Django/gunicorn（`ocap-backend`） | 本次无代码变更、无迁移、无需重新部署 |
| 小程序 | 不涉及 | — |

## ADR

### ADR-214: 导航配置采用单棵菜单树 + 递归子项过滤
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-406、REQ-FUNC-407、REQ-FUNC-410、REQ-NFUNC-089。现有 `visibleMenu` 仅过滤一级项（`frontend/src/layout/menus.js:99-102`），而「财务公开」需要一级全员可见、三个子项按身份部分可见。
- Options:
  - A：保持单棵 `PORTAL_MENU`，把 `visibleMenu` 改为递归过滤 `children`（优：单一数据源，SideNav/SubNavBar/抽屉自动一致；缺：需确认过滤后空子项的处理）。
  - B：按角色预生成多棵菜单树（优：渲染简单；缺：角色组合变化需维护多份配置，易漂移）。
  - C：渲染层各自过滤（优：改动局部；缺：SideNav、SubNavBar、抽屉三处重复逻辑，易不一致）。
- Decision: 选择 A。单一配置源可同时满足宽屏侧栏、窄屏抽屉与页顶切换条的一致性（REQ-FUNC-413）。
- Consequences: 正向——子项可见性规则集中在一处；负向——`visibleMenu` 需递归，且需定义"过滤后无可见子项时一级项如何处理"（本需求中「财务公开」始终至少保留「财务报表」，故一级项始终保留）。

### ADR-215: 报销/备用金合并为单页面双 Tab，URL 用 query 参数
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-408、REQ-NFUNC-088、需求开放问题 Q3。现有 `/claims` 与 `/claims/todo` 是两个路由指向同一组件、由 `section` prop 切换（`frontend/src/router/index.js:58-59`、`frontend/src/portal/Claims.vue:191-197`）。
- Options:
  - A：单页面内 `el-tabs` + `?tab=mine|todo`，旧 `/claims/todo` 重定向到 `/claims?tab=todo`（优：与「我的身份与房屋」的 `?tab=review` 兼容模式一致（`router/index.js:47`），刷新/前进后退可保持 Tab；缺：需处理无效 tab 值）。
  - B：保留两个路由，仅在同一页面内视觉上合并 Tab（优：路由改动最小；缺：Tab 与 URL 双源，刷新后仍靠路径决定，切换 Tab 时 URL 不更新，分享链接行为不一致）。
  - C：新建包装页统一两个路由（优：旧路由零改动；缺：多一层无收益的包装组件）。
- Decision: 选择 A。query 参数让 Tab 可分享与刷新保持，同时保留旧地址兼容（REQ-NFUNC-088）。
- Consequences: 正向——Tab 状态可深链；负向——需把非法 `tab` 值回落为 `mine`。

### ADR-216: 角标数量复用现有只读列表/首页计数，不新增后端接口
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-409、REQ-FUNC-412、REQ-NFUNC-090、C-428。
- Options:
  - A：报销/备用金「待我审批」角标复用 `claimApi.list({ scope: 'todo', page_size: 1 })` 返回的 `total`（`frontend/src/shared/api.js:104`、`backend/apps/claims/views.py:235-251`）；首页「待办」数量复用现有 `tasksCount`（`frontend/src/portal/Home.vue:261`，来自 `/me` 身份缓存 counts）（优：零后端变更、口径与列表一致；缺：多一次轻量请求）。
  - B：新增后端 count 端点（优：请求更小；缺：违反 C-428，且需迁移与测试，成本大于收益）。
- Decision: 选择 A。
- Consequences: 正向——不加后端接口、不改权限语义；负向——角标刷新依赖前端一次列表请求，失败时按 0 处理（REQ-NFUNC-090）。

### ADR-217: 右上角用户下拉承载「我的房屋」三项
- Status: Proposed
- Type: constraint-driven
- Context: REQ-FUNC-411、REQ-FUNC-414、CL-001。
- 约束来源：用户明确要求三项位于「个人资料」与「系统设置」之间（用户原话第 4 点、CL-001）；现有下拉由 `el-dropdown` + `PORTAL_USER_MENU` 配置驱动（`frontend/src/portal/PortalUserMenu.vue:19-22`、`frontend/src/layout/menus.js:39-42`）。
- 被排除方案：保留左侧「我的房屋」入口（违反 CL-001）；自建 popover 替代 `el-dropdown`（无收益且改变现有交互与样式）。
- Decision: 扩展 `PORTAL_USER_MENU` 为五项，并支持可选 `badge` 字段渲染数量角标；`allowedCommands` 集合自动包含新路由。
- Consequences: 正向——复用现有下拉交互与权限校验白名单；负向——下拉项需承载角标，需在 `el-dropdown-item` 内渲染。

### ADR-218: 旧地址兼容策略
- Status: Proposed
- Type: constraint-driven
- Context: REQ-NFUNC-088。
- 约束来源：现有兼容惯例（`frontend/src/router/index.js:46-49` 已用 redirect/query 处理 `/units/review`、`/units/appeals` 旧地址）；用户未要求删除任何旧入口。
- 被排除方案：直接删除 `/claims/todo` 等旧路由（违反 REQ-NFUNC-088）；保留旧页面同时复制新页面（重复实现）。
- Decision: 保留全部旧路径，其中 `/claims/todo` 重定向到 `/claims?tab=todo`，其余路径继续指向原页面。
- Consequences: 正向——旧收藏/分享链接不失效；负向——路由表需保留兼容条目并加注释。

## 开放问题 / ASSUMPTION

- [ASSUMPTION] 过滤后若一级项无任何可见子项则不渲染该一级项；本需求中「财务公开」始终保留「财务报表」，不触发该分支。
- [ASSUMPTION] 报销/备用金 Tab 切换使用 `router.replace` 更新 query，不新增历史记录，避免前进/后退在 Tab 间来回跳转。
