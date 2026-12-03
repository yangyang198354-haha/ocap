<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-03T22:50:00+08:00</timestamp>
  <project_name>ocap_web_nav_restructure</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_restructure/requirements/user_stories.md</file><file>project_workspace/ocap_web_nav_restructure/architecture/module_design.md</file><file>project_workspace/ocap_web_nav_restructure/development/implementation_plan.md</file></input_files>
  <phase>PHASE_07,PHASE_08,PHASE_09</phase>
  <status>APPROVED</status>
</file_header>

# 测试计划 — Web 导航栏菜单调整（US-389~395）

## 测试策略

- 被测改动：`frontend/src/layout/menus.js`、`SideNav.vue`、`PortalUserMenu.vue`、`Claims.vue`、`router/index.js`、`Home.vue`、`BottomTabBar.vue`。
- 范围 in：导航常量与递归过滤、`/claims` 双 Tab 与角标、右上角菜单与同住人角标、首页待办快捷项、手机底栏文案、旧地址重定向；以及因信息架构变更需适配的既有用例。
- 范围 out：小程序端、后端接口语义、登录/管理登录页美术（3 个既有失败不在本 diff）。
- 环境：Node + Vitest 2.1 + jsdom；真实组件 + 真实 Pinia + 真实 `api.js`，仅 mock `@/shared/http` 与 `@/shared/confirm`。
- 判定模式：baseline（增量）— 零新增失败 + 新写用例全部通过。基线来自 `group_c` 交付时 12 个相关文件全通过 + 本文件新增；全量基线为 744 例中 3 个登录页既有失败（TC-E2E-801/803/104）。
- 分层：unit = 菜单/路由纯配置断言；integration = 组件挂载 + 路由 + store；E2E 口径为“替代”——vitest + jsdom 挂载真实 App/路由/页面（画像 P4 无 Playwright），真实浏览器见 e2e 报告人工清单。

## AC 映射

| AC | 用例 ID | 级别 | 运行方式 | 现有/新写 | 位置 | 前置 | 动作 | 预期 | 测试数据 |
|---|---|---|---|---|---|---|---|---|---|
| AC-389-01 | TC-UNIT-801、TC-UNIT-830 | unit | sim | 现有+新写 | layout_menus.spec.js；web_nav_restructure.spec.js | 菜单常量 | 读取一级项 | 5 项且第二项为“业委会决议” | 无 |
| AC-389-02 | TC-UNIT-813 | unit | sim | 现有 | layout_menus.spec.js | — | resolveActive('/resolutions/12') | 一级/二级均命中 | 无 |
| AC-389-03 | TC-INT-939、theme.spec 底栏用例 | integration | sim | 新写+现有 | web_nav_restructure.spec.js；theme.spec.js | 挂载 BottomTabBar | 读标签 | 含“业委会决议”、无“决议” | ME |
| AC-390-01 | TC-UNIT-831、TC-UNIT-804 | unit | sim | 新写+现有 | 同上 | 菜单常量 | 读 finance.children | 三项按序 | 无 |
| AC-390-02 | TC-UNIT-832、TC-UNIT-802 | unit | sim | 新写+现有 | 同上 | ctx.isCommittee=false | visibleMenu | 仅财务报表 | 无 |
| AC-390-03 | TC-UNIT-814 | unit | sim | 现有 | layout_menus.spec.js | — | resolveActive('/reports') | leaf=财务报表 | 无 |
| AC-390-04 | TC-UNIT-814 | unit | sim | 现有 | layout_menus.spec.js | — | resolveActive('/income') | leaf=收入表 | 无 |
| AC-390-05 | TC-INT-896 | integration | sim | 现有 | layout_pages.spec.js | 非委员会 | 直接访问 /claims | 不白屏、无新建/核销按钮（权限仍由后端） | ME |
| AC-391-01 | TC-INT-930、TC-INT-896 | integration | sim | 新写+现有 | web_nav_restructure.spec.js；layout_pages.spec.js | 委员 + /claims | 挂载 | 两个 Tab，默认“我提交的”，scope=mine | ME/claims 列表 |
| AC-391-02 | TC-INT-931、TC-INT-933 | integration | sim | 新写 | web_nav_restructure.spec.js | total=3 | ?tab=todo / 看角标 | 选中待审批；角标 3 | claims total=3 |
| AC-391-03 | TC-INT-933 | integration | sim | 新写 | 同上 | total=0 | 看角标 | 不渲染 el-badge | claims total=0 |
| AC-391-04 | TC-INT-931、TC-INT-897 | integration | sim | 新写+现有 | 同上 | 待审批列表 | 切换 Tab | scope=todo 列表；无“撤回” | claims 列表 |
| AC-391-05 | TC-INT-931、TC-UNIT-835 | integration/unit | sim | 新写 | 同上 | /claims/todo | 路由 | redirect 到 ?tab=todo 且选中待审批 | 无 |
| AC-391-06 | TC-INT-933 | integration | sim | 新写 | 同上 | total=0 | 看角标 | 无“0” | claims total=0 |
| AC-392-01 | TC-UNIT-830、TC-INT-935 | unit/integration | sim | 新写 | 同上 | 委员 | 读菜单/用户菜单 | 左侧无“我的房屋”；用户菜单 5 项 | ME |
| AC-392-02 | TC-INT-935、TC-INT-841 | integration | sim | 新写+现有 | 同上；user_menu.spec.js | 打开下拉 | 读项顺序 | 个人资料→三项房屋→系统设置→退出 | ME |
| AC-392-03 | TC-INT-845、TC-INT-970/973 | integration | sim | 现有 | user_menu.spec.js；identity_property_menu_router.spec.js | 点击项 | 路由 | /units、/units/appeal、/units/applications | token |
| AC-392-04 | TC-INT-890、TC-INT-913 | integration | sim | 现有 | layout_pages.spec.js；identity_property_e2e.spec.js | 游客/同住人 | 打开身份页 | Tab 条件与调整前一致 | 假服务端 |
| AC-392-05 | TC-INT-936、TC-INT-885/886/887 | integration | sim | 新写+现有 | web_nav_restructure.spec.js；layout_pages.spec.js | pending=2 与 0 | 打开下拉 | 2 显示；0 不显示 | housing=2/0 |
| AC-393-01 | TC-UNIT-830 | unit | sim | 新写 | web_nav_restructure.spec.js | 委员 | 读一级项 | 无“待办” | 无 |
| AC-393-02 | TC-INT-937 | integration | sim | 新写 | 同上 | 委员 + tasks=4 | 挂载首页 | 管理快捷含“待办”且显示 4 | tasks 4 条 |
| AC-393-03 | TC-INT-937 | integration | sim | 新写 | 同上 | — | 读链接 | href=/tasks | 无 |
| AC-393-04 | TC-WEB-601 | integration | sim | 现有 | home_role.spec.js | 游客 | 挂载首页 | 无管理快捷 | 游客 ME |
| AC-393-05 | TC-INT-938 | integration | sim | 新写 | 同上 | tasks=0 | 挂载首页 | 待办仍在、无数字 | tasks 0 条 |
| AC-394-01 | TC-INT-888、TC-INT-911 | integration | sim | 现有 | layout_pages.spec.js | 窄屏 | 抽屉 | 结构与宽屏一致 | ME |
| AC-394-02 | TC-INT-939、theme.spec 底栏用例 | integration | sim | 新写+现有 | web_nav_restructure.spec.js；theme.spec.js | 窄屏 | 读底栏 | 仅文案改名，数量/目标不变 | ME |
| AC-394-03 | TC-INT-888 | integration | sim | 现有 | layout_pages.spec.js | 窄屏 | 二级切换条 | 按身份显示三项 | ME |
| AC-395-01 | TC-INT-930、TC-UNIT-835 | integration/unit | sim | 新写 | web_nav_restructure.spec.js | /claims | 路由/挂载 | 选中“我提交的” | 无 |
| AC-395-02 | TC-UNIT-834/835、TC-INT-931、TC-INT-934 | unit/integration | sim | 新写 | 同上 | /claims/todo 或 props.section=todo | 路由/挂载 | 打开待审批 | 无 |
| AC-395-03 | TC-INT-973、TC-INT-970、TC-INT-974 | integration | sim | 现有 | identity_property_menu_router.spec.js | token/无 token | 直接访问 /units* | 页面或登录跳转，无 404 | 无 |
| AC-395-04 | TC-UNIT-813/814 | unit | sim | 现有 | layout_menus.spec.js | — | resolveActive | 高亮财务公开对应子项 | 无 |

## 测试数据需求

- `claims total`：mock HTTP 返回 `{total: 3}` 与 `{total: 0}` 两组；主列表 `{count:0, results:[]}`。
- `housing.pending_review_count`：2 与 0 两组。
- 首页 `/approval/tasks`：4 条与 0 条两组。
- 无需真实数据库；不写持久存储。
- 无 `[DATA_REQUIRED]`。

## 不可测项

| AC | 原因 |
|---|---|
| AC-390-05 的后端 403 执行路径 | 后端权限语义未变更、本次无后端 diff；前端仅验证不白屏且隐藏入口，权限由既有后端集成用例覆盖 |
| AC-394-01/03 的 CSS 响应式显隐 | jsdom 不计算媒体查询布局；DOM 结构已断言，真实断点见 e2e 人工清单 M-01 |

## 故事覆盖核对

| Must Have US | 用例 ID（已执行） | 层 |
|---|---|---|
| US-389 | TC-UNIT-830、TC-UNIT-801、TC-INT-939 | unit / integration |
| US-390 | TC-UNIT-831、TC-UNIT-832、TC-UNIT-814 | unit |
| US-391 | TC-INT-930、TC-INT-931、TC-INT-932、TC-INT-933、TC-INT-934 | integration |
| US-392 | TC-INT-935、TC-INT-936、TC-INT-885 | integration |
| US-393 | TC-INT-937、TC-INT-938、TC-WEB-601 | integration |
| US-394 | TC-INT-939、TC-INT-888 | integration |
| US-395 | TC-UNIT-835、TC-INT-930、TC-INT-931、TC-INT-973 | unit / integration |
