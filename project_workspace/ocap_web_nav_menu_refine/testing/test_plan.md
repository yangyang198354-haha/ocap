<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-04T10:28:22+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/requirements/user_stories.md</file><file>project_workspace/ocap_web_nav_menu_refine/development/implementation_plan.md</file></input_files>
  <phase>PHASE_07,PHASE_08,PHASE_09</phase>
  <status>APPROVED</status>
</file_header>

# 测试计划 — Web 用户菜单文案与导航顺序细化

## 测试策略

- 被测改动：Web 菜单配置、隐私页与路由、Web 页面文案、小程序三个 Tab 与面板标题。
- 范围：US-396~400 共 22 条 AC；不含小程序隐私页内容、登录页隐私勾选与底部 Tab 栏调整（超出范围）。
- 环境：前端 Vitest 2.1.9 + jsdom（HTTP 层 mock，无真实后端）；小程序 Vitest 2.1.9；Node 当前版本。不连接生产数据库或服务。
- 判定模式：baseline（INCREMENTAL，零新增失败）。基线为改动前前端 744 例全通过、小程序 171 例全通过；本次新增 4 个 Web 隐私页用例。
- 分层：unit = 纯配置/常量/单组件；integration = 组件 + 路由/Store；e2e = 多步用户旅程（替代口径：vitest + jsdom 挂载真实 App + 真实路由）。

## AC 映射

| AC | 用例 ID | 级别 | 现有/新写 | 位置 | 前置 | 动作 | 预期 | 测试数据 |
|---|---|---|---|---|---|---|---|---|
| AC-396-01 | TC-INT-841 | 集成 | 现有 | `user_menu.spec.js` | 已登录 | 展开用户菜单 | 6 项业务入口，文案无“我的” | mock `/me` |
| AC-396-02 | TC-E2E-802 | E2E | 现有 | `layout_e2e.spec.js` | 窄屏已登录 | 打开“我的”总览 | 入口文案与顺序同右上角 | mock 本地存储 |
| AC-396-03 | TC-E2E-801 | E2E | 现有 | `layout_e2e.spec.js` | 2 条待审批 | 展开菜单 | “身份与房屋”显示 2 | 假服务端 pending=2 |
| AC-396-04 | TC-INT-898 | 集成 | 现有 | `layout_pages.spec.js` | 已登录 | 打开 `/units` 等 | 标题/Tab/正文为新名称 | mock `/me/housing` |
| AC-396-05 | TC-UNIT-930 | 单元 | 现有 | `identity_property_menu_router.spec.js` | — | 解析路由 | 地址与高亮不变 | 无 |
| AC-397-01 | TC-INT-935 | 集成 | 现有 | `web_nav_restructure.spec.js` | 已登录 | 展开菜单 | 隐私入口紧跟系统设置 | mock housing |
| AC-397-02 | TC-E2E-802 | E2E | 现有 | `layout_e2e.spec.js` | 窄屏已登录 | 打开总览 | 6 个入口含隐私入口 | mock 本地存储 |
| AC-397-03 | TC-UNIT-2001 | 单元 | 新写 | `privacy_page.spec.js` | — | 读取菜单配置 | 入口指向 `/me/privacy` | 无 |
| AC-397-04 | TC-UNIT-2001 | 单元 | 新写 | `privacy_page.spec.js` | — | 检查入口配置 | 无 audience 限制 | 无 |
| AC-397-05 | TC-UNIT-2002 | 单元 | 新写 | `privacy_page.spec.js` | — | 解析 `/me/privacy` | 路由存在且未标 public | 无 |
| AC-398-01 | TC-UNIT-2003 / TC-UNIT-2004 | 单元 | 新写 | `privacy_page.spec.js` | — | 渲染页面 | 标题、版本、6 小节顺序正确 | 常量 |
| AC-398-02 | TC-UNIT-2003 | 单元 | 新写 | `privacy_page.spec.js` | — | 对比常量 | 版本与 6 小节标题与小程序一致 | 小程序常量 |
| AC-398-03 | MANUAL-001 | 人工 | — | 真机/浏览器窄屏 | 已登录 | 打开隐私页 | 无横向滚动 | — |
| AC-398-04 | TC-UNIT-2004 | 单元 | 新写 | `privacy_page.spec.js` | — | 渲染页面 | 无 input/textarea/button | 常量 |
| AC-399-01 | TC-UNIT-801 / TC-INT-801 / TC-E2E-801 | 单元+集成+E2E | 现有 | `layout_menus.spec.js`、`layout_nav.spec.js`、`layout_e2e.spec.js` | 已登录 | 查看导航 | 顺序为 主页、财务公开、信息公开、业委会决议、投票/调查 | 无 |
| AC-399-02 | TC-E2E-802 | E2E | 现有 | `layout_e2e.spec.js` | 窄屏已登录 | 打开抽屉/总览 | 顺序与宽屏一致 | 无 |
| AC-399-03 | TC-UNIT-834 | 单元 | 现有 | `web_nav_restructure.spec.js` | — | 检查二级配置 | 二级项与地址不变 | 无 |
| AC-399-04 | TC-E2E-801 | E2E | 现有 | `layout_e2e.spec.js` | 已登录 | 访问旧地址 | 页面正常且高亮正确 | 假服务端 |
| AC-400-01 | TC-E2E-1101 | E2E | 现有 | `miniprogram/tests/navigation_ia.spec.js` | 小程序已登录 | 查看 Tab | 三个新文案 | mock 登录态 |
| AC-400-02 | TC-E2E-1102 / TC-E2E-1104 | E2E | 现有 | `miniprogram/tests/navigation_ia.spec.js` | 小程序已登录 | 切换 Tab | 面板标题与 Tab 一致 | mock |
| AC-400-03 | TC-UNIT-551 | 单元 | 现有 | `miniprogram/tests/product_review_ui.spec.js` | 小程序已登录 | 查看提示文案 | 使用“同住人申请” | mock |
| AC-400-04 | TC-E2E-1101~1104 | E2E | 现有 | `miniprogram/tests/navigation_ia.spec.js` | 小程序已登录 | 各 Tab 操作 | 功能行为不变 | mock |

## 测试数据需求

- 前端：mock `/me`、`/me/housing`、`/auth/login/password`；无真实网络。
- 小程序：mock 登录态与业务接口。
- 无 `[DATA_REQUIRED]`。

## 不可测项

| AC | 原因 |
|---|---|
| AC-398-03 | jsdom 无真实排版与滚动条，无法断言“无横向滚动”；列入人工验证清单 MANUAL-001。 |

## 故事覆盖核对

| Must Have US | 用例 ID（已执行） | 层 |
|---|---|---|
| US-396 | TC-INT-841、TC-INT-898、TC-E2E-801、TC-E2E-802 | 集成 + E2E |
| US-397 | TC-INT-935、TC-E2E-802、TC-UNIT-2001、TC-UNIT-2002 | 单元 + 集成 + E2E |
| US-398 | TC-UNIT-2003、TC-UNIT-2004（AC-398-03 人工） | 单元 |
| US-399 | TC-UNIT-801、TC-INT-801、TC-E2E-801、TC-E2E-802、TC-UNIT-834 | 单元 + 集成 + E2E |
| US-400 | TC-E2E-1101~1104、TC-UNIT-551 | 单元 + E2E |
