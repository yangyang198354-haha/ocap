<file_header>
  <author_agent>software-developer</author_agent>
  <timestamp>2026-12-04T10:25:44+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/architecture/module_design.md</file><file>project_workspace/ocap_web_nav_menu_refine/requirements/user_stories.md</file></input_files>
  <phase>PHASE_05,PHASE_06</phase>
  <status>APPROVED</status>
</file_header>

# 实现计划 — Web 用户菜单文案与导航顺序细化

## 实现概览

5 个 MOD，共 24 个既有文件修改 + 3 个新建文件（`privacyContent.js`、`MePrivacy.vue`、`privacy_page.spec.js`）。实现顺序按依赖：MOD-301（内容与页面）→ MOD-302（路由）→ MOD-300（菜单）→ MOD-303（Web 文案）→ MOD-304（小程序文案）→ 测试同步。

## 改动清单（按拓扑顺序）

| 序号 | MOD | 文件 | 新建/修改 | 依赖前置 | 复杂度 | 改动要点 | 状态 |
|---|---|---|---|---|---|---|---|
| 1 | MOD-301 | `frontend/src/portal/me/privacyContent.js` | 新建 | — | L | 6 小节与版本号，与小程序逐字一致 | DONE |
| 2 | MOD-301 | `frontend/src/portal/me/MePrivacy.vue` | 新建 | 1 | L | PageHead + 只读小节卡片 | DONE |
| 3 | MOD-302 | `frontend/src/router/index.js` | 修改 | 2 | L | 新增 `me/privacy` 子路由，保持登录守卫 | DONE |
| 4 | MOD-300 | `frontend/src/layout/menus.js` | 修改 | — | L | 一级顺序调整；3 个标签改名；新增隐私入口 | DONE |
| 5 | MOD-303 | `frontend/src/portal/units/UnitsIdentity.vue` | 修改 | 4 | L | 标题与身份 Tab 改名 | DONE |
| 6 | MOD-303 | `frontend/src/portal/units/UnitsApplications.vue` | 修改 | 4 | L | 页面标题改名 | DONE |
| 7 | MOD-303 | `frontend/src/portal/units/AppealCenter.vue` | 修改 | 4 | L | 页面标题改名 | DONE |
| 8 | MOD-303 | `frontend/src/portal/units/UnitsPick.vue` | 修改 | 4 | L | 正文入口引用改名 | DONE |
| 9 | MOD-304 | `miniprogram/utils/menu.js` | 修改 | — | L | 3 个 Tab 文案，修正“申述” | DONE |
| 10 | MOD-304 | `miniprogram/pages/units/components/IdentityPane.vue` | 修改 | 9 | L | 标题与正文引用 | DONE |
| 11 | MOD-304 | `miniprogram/pages/units/components/ResidentPane.vue` | 修改 | 9 | L | 标题 | DONE |
| 12 | 测试 | `frontend/tests/privacy_page.spec.js` | 新建 | 1-4 | L | 入口位置、路由保护、版本/小节、只读 | DONE |
| 13 | 测试 | frontend 11 个既有 spec | 修改 | — | L | 旧文案/旧顺序断言同步 | DONE |
| 14 | 测试 | miniprogram 3 个既有 spec | 修改 | — | L | 旧 Tab 文案断言同步 | DONE |

## 需求追溯

| US | AC | 实现位置 | 状态 |
|---|---|---|---|
| US-396 | AC-396-01 | `frontend/src/layout/menus.js` PORTAL_USER_MENU；`PortalUserMenu.vue` 渲染 | DONE |
| US-396 | AC-396-02 | 同上；`frontend/src/portal/Me.vue` 复用同一配置 | DONE |
| US-396 | AC-396-03 | `PortalUserMenu.vue:44-48` badge 逻辑未改，`me.units` 保留 `badge: 'pendingReview'` | DONE |
| US-396 | AC-396-04 | `UnitsIdentity.vue`、`AppealCenter.vue`、`UnitsApplications.vue`、`UnitsPick.vue` | DONE |
| US-396 | AC-396-05 | 路由未改，仅文案 | DONE |
| US-397 | AC-397-01 | `menus.js` 隐私入口位于系统设置之后 | DONE |
| US-397 | AC-397-02 | `Me.vue` 复用 PORTAL_USER_MENU | DONE |
| US-397 | AC-397-03 | `MePrivacy.vue` + `/me/privacy` 路由 | DONE |
| US-397 | AC-397-04 | 入口无 audience 限制，登录守卫统一控制 | DONE |
| US-397 | AC-397-05 | `router/index.js` 新路由未设 `meta.public`，复用全局守卫 | DONE |
| US-398 | AC-398-01 | `privacyContent.js` + `MePrivacy.vue` | DONE |
| US-398 | AC-398-02 | 内容逐字复制 `miniprogram/utils/privacy.js`；测试断言 6 小节与版本 | DONE |
| US-398 | AC-398-03 | `.privacy-copy { overflow-wrap: break-word }`，正常文档流换行 | DONE |
| US-398 | AC-398-04 | 页面无 input/textarea/button；测试断言 | DONE |
| US-399 | AC-399-01 | `menus.js` PORTAL_MENU 顺序 | DONE |
| US-399 | AC-399-02 | `PortalLayout.vue` 宽窄屏共用配置，未改渲染 | DONE |
| US-399 | AC-399-03 | 二级项内容与地址未改 | DONE |
| US-399 | AC-399-04 | 路由与 `match` 未改 | DONE |
| US-400 | AC-400-01 | `miniprogram/utils/menu.js` MP_HOUSING_TABS | DONE |
| US-400 | AC-400-02 | `IdentityPane.vue`、`ResidentPane.vue` 标题 | DONE |
| US-400 | AC-400-03 | `IdentityPane.vue:45` 正文引用 | DONE |
| US-400 | AC-400-04 | 仅文案变更，未改逻辑 | DONE |

## 迁移

无。

## 架构偏差

无。

## 开放问题

- `[ASSUMPTION]` `AppealPane.vue` 无“我的认证与申述”一级标题，本次不改其内部“认证申诉/我的申诉”子 Tab，与 module_design 开放问题一致。
- 隐私内容采用 Web 常量复制（ADR-230），两端同步依赖 C-100 与测试断言。
