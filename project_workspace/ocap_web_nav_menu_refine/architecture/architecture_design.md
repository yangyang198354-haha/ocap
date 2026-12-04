<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-04T09:58:40+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/requirements/requirements_spec.md</file><file>project_workspace/ocap_web_nav_menu_refine/requirements/user_stories.md</file></input_files>
  <phase>PHASE_03,PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

# 架构设计 — Web 用户菜单文案与导航顺序细化

## 架构概览

INCREMENTAL：本次只改展示层，涉及 Web SPA（`frontend/`）与微信小程序（`miniprogram/`）两个既有客户端；不新增后端接口、不改数据库、不改鉴权模型（C-101）。改动位置在现有导航配置与页面文案层，沿用既有“单棵菜单配置 + 多处渲染”的结构。

关键质量属性：文案与顺序单一来源（REQ-NFUNC-092）、旧地址兼容（REQ-NFUNC-091）、隐私内容与小程序一致（REQ-NFUNC-093）、登录保护与窄屏可读（REQ-NFUNC-094）。

## 部署视图

| 组件 | 运行单元 | 环境（画像 P7） | 本次影响 |
|---|---|---|---|
| Web 前端 | Vite 构建的静态 SPA，由树莓派 nginx `/ocap/` 提供 | 测试（内网/外网） | 需重新构建并发布静态产物 |
| 微信小程序 | uni-app 构建产物 | 小程序平台（发布流程人工执行） | 需重新构建；本次仅文案，发布不在本流程自动执行 |
| Django 后端 | gunicorn `ocap-backend` | 测试（内网） | 不重启、不发布 |

## ADR

### ADR-230: Web 隐私指引内容的落地方式
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-419、REQ-NFUNC-093、C-101。隐私指引 6 小节目前只存在于 `miniprogram/utils/privacy.js:1-11`，Web 端没有对应内容，且本次不新增后端接口。
- Options:
  - A 在 Web 前端新增本地常量文件，内容与小程序逐字一致（优：零后端改动、构建简单、与 C-101 一致；缺：两处常量，需人工同步版本）。
  - B 跨包共享同一文件（Web 直接引用 `miniprogram/utils/privacy.js`）（优：单一内容来源；缺：Web 构建边界与小程序构建工具链不同，跨包引用会把小程序目录纳入 Web 构建，增加耦合与打包风险）。
  - C 由后端新增内容接口（优：单一来源、可服务多端；缺：违反 C-101 的“不新增后端接口”，且扩大本次范围）。
- Decision: 选 A。满足 C-101，改动最小；用 C-100 约束两端版本号与正文同步。
- Consequences: 正向——Web 可独立构建、无后端依赖；负向——同一文案存在两份，升级版本时需同时修改两端并靠测试断言 6 个小节与版本号保持一致。

### ADR-231: 隐私入口复用既有用户菜单配置
- Status: Proposed
- Type: constraint-driven
- Context: REQ-FUNC-418、D-002。窄屏“我的”页（`frontend/src/portal/Me.vue:7`）与右上角菜单（`frontend/src/portal/PortalUserMenu.vue:20`）都渲染 `PORTAL_USER_MENU`。
- Options（被排除）：B 单独为用户菜单再加一套配置（会造成两处入口不同步，违反 REQ-NFUNC-092）；C 放入系统设置页内部（用户先在 Q2 选择后又更正为“与系统设置并列”）。
- Decision: 在 `PORTAL_USER_MENU` 中“系统设置”之后追加一条入口，两处渲染自动同源。
- Consequences: 正向——一处配置、两处生效，天然一致；负向——用户菜单项数量增加 1，需确认窄屏列表仍可完整显示（内容长度短，风险低）。

### ADR-232: 隐私页使用受保护的 `/me/privacy` 路由
- Status: Proposed
- Type: constraint-driven
- Context: REQ-FUNC-419、REQ-NFUNC-094。现有门户子路由均位于 `/me/*`（`frontend/src/router/index.js:26-32`），全局守卫对非 `meta.public` 路由要求登录令牌（`frontend/src/router/index.js:104-110`）。
- Options（被排除）：B 作为系统设置页内的一个 Tab（用户已更正为与系统设置并列的独立入口）；C 公开路由（与“登录后入口”不符，且会绕过既有受保护页面行为）。
- Decision: 新增 `me/privacy` 子路由，沿用全局登录守卫，不设置 `meta.public`。
- Consequences: 正向——登录保护与现有 `/me/*` 一致，未登录会带 `redirect` 回跳；负向——需新增一个页面组件与一条路由。

### ADR-233: 名称与顺序继续由单一菜单配置驱动
- Status: Proposed
- Type: constraint-driven
- Context: REQ-FUNC-415~417、420、REQ-NFUNC-092。现有宽屏侧栏与窄屏抽屉都读取 `PORTAL_MENU`（`frontend/src/portal/PortalLayout.vue:126-127`）。
- Options（被排除）：B 在渲染层分别调整顺序或文案（会产生两套逻辑，易漂移）。
- Decision: 只改 `frontend/src/layout/menus.js` 中 `PORTAL_MENU` 的数组顺序与 `PORTAL_USER_MENU` 的文案，渲染层不动。
- Consequences: 正向——宽屏/窄屏/用户菜单/“我的”页自动一致；负向——既有测试中硬编码的旧文案与旧顺序需要同步更新（见 module_design 测试影响清单）。

## 开放问题 / ASSUMPTION

- `miniprogram/pages/units/components/AppealPane.vue` 没有“我的认证与申述”这一级标题，只有内部“认证申诉/我的申诉”子 Tab（`AppealPane.vue:10,20`）。本次按需求只改三个一级 Tab 文案与其面板标题；内部子 Tab 不属于本次改名范围，保持不变。
