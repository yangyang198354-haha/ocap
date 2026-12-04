<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-04T09:58:40+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/requirements/requirements_spec.md</file><file>project_workspace/ocap_web_nav_menu_refine/requirements/user_stories.md</file><file>project_workspace/ocap_web_nav_menu_refine/architecture/architecture_design.md</file></input_files>
  <phase>PHASE_03,PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

# 模块设计 — Web 用户菜单文案与导航顺序细化

## 模块总览

| MOD | 名称 | 文件（新建/修改） | 职责 | 覆盖需求/US | 依赖 |
|---|---|---|---|---|---|
| MOD-300 | 菜单配置 | 修改 `frontend/src/layout/menus.js` | 调整一级导航顺序、3 个用户菜单文案，新增隐私保护指引入口 | REQ-FUNC-415~418、420；US-396、397、399 | — |
| MOD-301 | Web 隐私页 | 新建 `frontend/src/portal/me/MePrivacy.vue`、`frontend/src/portal/me/privacyContent.js` | 只读展示隐私保护指引（标题、版本号、6 小节） | REQ-FUNC-419、REQ-NFUNC-093；US-398 | — |
| MOD-302 | Web 路由 | 修改 `frontend/src/router/index.js` | 注册受保护的 `/me/privacy` 路由 | REQ-FUNC-418、419、REQ-NFUNC-094；US-397、398 | MOD-301 |
| MOD-303 | Web 页面文案 | 修改 `frontend/src/portal/units/UnitsIdentity.vue`、`UnitsApplications.vue`、`AppealCenter.vue`、`UnitsPick.vue` | 页面标题/Tab/正文引用去掉“我的” | REQ-FUNC-415~417；US-396 | — |
| MOD-304 | 小程序文案 | 修改 `miniprogram/utils/menu.js`、`miniprogram/pages/units/components/IdentityPane.vue`、`ResidentPane.vue` | 三个 Tab 与面板标题改名，正文引用同步 | REQ-FUNC-421；US-400 | — |

## 模块详情

### MOD-300 菜单配置
- 职责：唯一菜单来源。`PORTAL_MENU` 数组顺序改为 主页、财务公开、信息公开、业委会决议、投票/调查；`PORTAL_USER_MENU` 中 3 个标签去掉“我的”，并在“系统设置”之后追加隐私入口。
- 接口 IFC-450（类型契约）：
  ```ts
  type PortalMenuItem = {
    key: string
    label: string
    audience: 'all' | 'committee'
    match: string[]
    to?: string
    children?: PortalSubItem[]
  }
  type PortalSubItem = { key: string; label: string; to: string; audience?: 'all' | 'committee'; activeOn?: string[] }
  ```
- 接口 IFC-451（类型契约）：
  ```ts
  type PortalUserMenuItem = {
    key: string
    label: string
    to: string
    badge?: 'pendingReview'
  }
  // 新增项：{ key: 'me.privacy', label: '隐私保护指引', to: '/me/privacy' }
  // 位置：PORTAL_USER_MENU[4]，紧随 { key: 'me.settings', label: '系统设置', to: '/me/settings' }
  ```
- 鉴权方式：纯前端配置，渲染受现有登录守卫控制，无独立鉴权。
- 输入校验：无外部输入。

### MOD-301 Web 隐私页
- 职责：只读展示《隐私保护指引》。页面标题“隐私保护指引”，显示版本号与 6 个小节。
- 文件：`frontend/src/portal/me/MePrivacy.vue`（页面）、`frontend/src/portal/me/privacyContent.js`（内容常量）。
- 接口 IFC-452（类型契约）：
  ```ts
  type PrivacySection = { title: string; text: string }
  const PRIVACY_VERSION: string            // '2026-12-02'
  const PRIVACY_SECTIONS: PrivacySection[] // 6 项，与 miniprogram/utils/privacy.js 逐字一致
  ```
- 页面结构约束：复用 `PageHead`（标题“隐私保护指引”）与只读卡片；不提供任何输入、提交或保存控件。
- 鉴权方式：由 MOD-302 的路由守卫保证登录后可达。
- 输入校验：无外部输入。

### MOD-302 Web 路由
- 职责：在门户子路由中新增 `me/privacy`。
- 接口 IFC-453（路由契约）：
  ```ts
  type RouteRecord = {
    path: 'me/privacy'
    component: () => Promise<typeof import('@/portal/me/MePrivacy.vue')>
  }
  ```
- 鉴权方式：不设置 `meta.public`，沿用 `router.beforeEach` 的令牌校验；未登录跳转 `/login?redirect=/me/privacy`（`frontend/src/router/index.js:104-110`）。
- 输入校验：无路径参数与查询参数。

### MOD-303 Web 页面文案
- 改动点：
  - `UnitsIdentity.vue:4` `PageHead title` → “身份与房屋”；`:7` Tab `label` → “身份与房屋”。
  - `UnitsApplications.vue:4` `PageHead title` → “同住人申请”。
  - `AppealCenter.vue:4` `PageHead title` → “认证与申诉”。
  - `UnitsPick.vue:17` 正文链接文案 “我的同住人申请” → “同住人申请”。
- 鉴权方式：沿用各页面原有路由权限。
- 输入校验：无新增。

### MOD-304 小程序文案
- 改动点：
  - `miniprogram/utils/menu.js:3-5` 三个 `label` → 身份与房屋 / 认证与申诉 / 同住人申请（同时修正“申述”为“申诉”）。
  - `miniprogram/pages/units/components/IdentityPane.vue:18` 标题 → “身份与房屋”；`:45` 正文引用 → “同住人申请”。
  - `miniprogram/pages/units/components/ResidentPane.vue:5` 标题 → “同住人申请”。
  - `AppealPane.vue` 无“我的认证与申述”标题，内部“认证申诉/我的申诉”子 Tab 不改。
- 接口 IFC-454（类型契约，沿用）：
  ```ts
  type MP HousingTab = { key: 'identity' | 'appeal' | 'applications'; label: string }
  ```
- 鉴权方式：沿用小程序既有登录态；本次不改。
- 输入校验：无新增。

## 需求覆盖表

| REQ | US | MOD |
|---|---|---|
| REQ-FUNC-415 | US-396 | MOD-300、MOD-303 |
| REQ-FUNC-416 | US-396 | MOD-300、MOD-303 |
| REQ-FUNC-417 | US-396 | MOD-300、MOD-303 |
| REQ-FUNC-418 | US-397 | MOD-300、MOD-301、MOD-302 |
| REQ-FUNC-419 | US-398 | MOD-301、MOD-302 |
| REQ-FUNC-420 | US-399 | MOD-300 |
| REQ-FUNC-421 | US-400 | MOD-304 |
| REQ-NFUNC-091 | US-399 | MOD-300、MOD-302 |
| REQ-NFUNC-092 | US-396、399 | MOD-300 |
| REQ-NFUNC-093 | US-398 | MOD-301 |
| REQ-NFUNC-094 | US-397、398 | MOD-302 |

## 依赖关系

- MOD-302 → MOD-301（路由懒加载页面组件，IFC-453）
- MOD-303、MOD-304、MOD-300 相互独立
- 已检查：无循环依赖

## 数据迁移

无。本次不涉及数据库、迁移文件或数据回填。

## 受影响的运行单元 / 构建

- Web 前端：需重新构建（`frontend/`，`npm run build -- --base=/ocap/`，部署构建须带 `VITE_API_BASE=/ocap/api/v1`）并发布静态产物。
- 微信小程序：需重新构建；发布由人工在小程序平台执行。
- Django 后端：无改动，不重启。
- 定时任务 / systemd：无影响。

## 领域与外部依赖出处

| IFC / MOD | 事实 | 出处 |
|---|---|---|
| MOD-301 | 隐私指引 6 小节标题与正文、版本号 `2026-12-02` | [CODE: miniprogram/utils/privacy.js:1-11] |
| MOD-301 | 服务端校验的隐私版本号与登录流程一致 | [CODE: backend/apps/accounts/views.py:69-71] |
| MOD-302 | 门户子路由与全局登录守卫行为 | [CODE: frontend/src/router/index.js:26-32,104-110] |
| MOD-300 | 用户菜单与“我的”页同源渲染 | [CODE: frontend/src/portal/Me.vue:7; PortalUserMenu.vue:20] |

## 测试影响清单（供 GROUP_C/GROUP_D）

需同步更新断言的既有测试文件（旧文案/旧顺序）：
- `frontend/tests/layout_e2e.spec.js`（一级顺序、用户菜单标签、页面标题）
- `frontend/tests/identity_property_e2e.spec.js`
- `frontend/tests/identity_property_menu_router.spec.js`
- `frontend/tests/navigation_ia.spec.js`
- `frontend/tests/web_nav_restructure.spec.js`
- `frontend/tests/layout_menus.spec.js`
- `frontend/tests/layout_nav.spec.js`
- `frontend/tests/layout_pages.spec.js`
- `frontend/tests/product_review_ui.spec.js`
- `frontend/tests/user_menu.spec.js`
- `frontend/tests/identity_property_identity_page.spec.js`
- `frontend/tests/identity_display.spec.js`
- `frontend/tests/identity_property_match_panel.spec.js`
- `frontend/tests/batch1118_unit_pages.spec.js`
- `frontend/tests/ui_alignment.spec.js`
- `miniprogram/tests/navigation_ia.spec.js`
- `miniprogram/tests/identity_property_pages.spec.js`
- `miniprogram/tests/product_review_ui.spec.js`

新增测试建议：Web 隐私页（标题、版本号、6 小节顺序、只读）、菜单顺序（宽屏/抽屉）、隐私入口位置与登录保护；小程序三个 Tab 新文案。
