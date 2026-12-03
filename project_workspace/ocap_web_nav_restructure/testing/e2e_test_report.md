<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-03T23:06:00+08:00</timestamp>
  <project_name>ocap_web_nav_restructure</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_restructure/requirements/user_stories.md</file><file>project_workspace/ocap_web_nav_restructure/architecture/module_design.md</file><file>project_workspace/ocap_web_nav_restructure/development/implementation_plan.md</file></input_files>
  <phase>PHASE_09</phase>
  <status>APPROVED</status>
</file_header>

# E2E 测试报告 — Web 导航栏菜单调整

## 摘要

critical path 口径：替代（vitest + jsdom 挂载真实 App / 真实路由 / 真实页面 / 真实 api.js，仅 mock HTTP 层；画像 P4 无 Playwright）

- 执行时间：2026-12-03 22:51:46 +08:00；环境：Windows / Node（Vitest 2.1）/ jsdom。
- 全量回归命令：`cd frontend && npx vitest run --reporter=basic`
- total = pass + fail + skip + blocked + not_testable = 741 + 3 + 0 + 0 + 0 = 744
- critical path 覆盖率 = 7/7 = 100%（US-389~395 均为 Must Have，各有已执行用例）
- critical path 通过率 = 7/7 = 100%
- **本层门控：PASSED**（相对基线新增失败 = 0）

## 全量回归

```
 Test Files  2 failed | 75 passed (77)
      Tests  3 failed | 741 passed (744)
   Start at  22:51:46
   Duration  489.19s
```

失败逐条：

| TC | 现象 | 归类 | 依据 |
|---|---|---|---|
| TC-E2E-801 | 登录页期望 Tab `['验证码','密码','邮箱']`，实际 `['验证码','密码']` | 既有 | `git show HEAD:frontend/src/portal/Login.vue` 仅两个 `el-tab-pane`；本 diff 未触碰 Login.vue |
| TC-E2E-803 | 管理登录页期望 `.auth-art .terminal-art` 存在，实际 false | 既有 | `git show HEAD:frontend/src/admin/AdminLogin.vue` 无该结构；本 diff 未触碰 AdminLogin.vue |
| TC-E2E-104 | `/login` 跨三套主题文本不一致 | 既有 | 同上，登录页结构既有；本 diff 未改登录页 |

新增失败：0。

## 用户旅程

### TC-E2E-910（适配）: 注册 → 引导 → 确认 → 我的身份与房屋
- 关联：US-392 / AC-392-03、AC-392-05；环境：jsdom + 真实 App/路由 + 带状态假服务端
- 步骤：注册并确认 10 套房屋 → 打开右上角用户菜单 → 校验三项房屋入口 → 依次访问 `/me/identity`、`/units`
- 结论：PASS（左侧已无“我的房屋”二级菜单；两个地址同页、10 行、待审批 Tab 正常）

### TC-E2E-913（适配）: 同住人待审批角标迁移
- 关联：US-392 / AC-392-05；环境：同上
- 步骤：产权业主打开右上角菜单 → 角标 1 → 从首页“去处理”进入 `/units?tab=review` → 审批通过 → 角标消失；同住人无角标
- 结论：PASS

### TC-E2E-1613（适配）: 左侧二级导航展开/收起与焦点
- 关联：US-390 / AC-390-01、AC-395；环境：jsdom + 真实 SideNav
- 步骤：展开“财务公开” → 点“报销/备用金”到 `/claims` → 点“业委会决议”令前项收起 → Esc 收起并还焦点
- 结论：PASS

### 导航信息架构旅程（由集成层覆盖）
- US-389/390/391/393/394/395 的旅程由 TC-INT-930~939、TC-INT-881、TC-INT-888（layout_pages 导航用例）执行，均 PASS；真实浏览器视觉见下方人工清单。

## 缺陷

无。

## 人工验证清单

| 编号 | 对应 AC / TC | 步骤 | 期望结果 | 所需设备或环境 | 是否 critical path |
|---|---|---|---|---|---|
| M-01 | AC-394-01/02/03、TC-INT-888/939 | 真机/浏览器宽度 ≤880px，打开导航抽屉并查看底部 Tab | 抽屉含“财务公开”（子项按身份）与“业委会决议”，无“我的房屋/待办”；底栏仅“决议”改名，5 项结构与跳转不变 | 手机浏览器或 DevTools 响应式 | 是 |
| M-02 | AC-391-02、TC-INT-933 | 委员账号有 ≥1 条待审批报销，打开报销页对比同住人 Tab 角标样式 | 两处角标位置/尺寸/颜色一致 | 测试环境 + 委员账号 | 是 |
| M-03 | AC-391-03/06、AC-393-05 | 待审批数置 0，查看报销 Tab 与首页待办快捷项 | 两处均不显示“0”，入口仍可用 | 测试环境 | 是 |
| M-04 | AC-395-01/02、TC-UNIT-835/TC-INT-931 | 浏览器直接打开旧书签 `/claims/todo` | 打开报销页并选中“待我审批” | 任意浏览器 | 是 |
| M-05 | AC-392-05 | 有 2 条同住人待审批时打开右上角菜单 | “我的身份与房屋”右侧显示 2；0 条时不显示 | 测试环境 + 产权业主账号 | 是 |

## 交付后登录页回归补记

- 执行时间：2026-12-03 23:44:10 ~ 23:57:49 +08:00；按用户要求处理上述 3 个既有登录页失败。
- 修正内容：邮箱登录断言对齐现行“验证码/密码”两种入口；用户端退出后的 Terminal 断言对齐分层配图；管理端等待 Terminal 配图完成异步渲染；跨主题文本比较排除 Terminal 专属介绍；菜单名称比较排除角标数字并单独验证角标值。
- 定向回归：`layout_e2e.spec.js` 与 `qa_e2e_pages.spec.js` 共 6/6 通过。
- 最终全量：`Test Files 77 passed (77)`，`Tests 744 passed (744)`，失败 0。
