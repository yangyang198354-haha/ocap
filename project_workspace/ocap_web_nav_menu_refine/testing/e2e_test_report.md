<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-04T10:28:22+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/testing/test_plan.md</file></input_files>
  <phase>PHASE_09</phase>
  <status>APPROVED</status>
</file_header>

# E2E 测试报告 — Web 用户菜单文案与导航顺序细化

## 摘要

critical path 口径：替代（vitest + jsdom 挂载真实 App + 真实路由，HTTP 层用带状态的假服务端；画像 P4 无 Playwright）

- 执行时间：2026-12-04 10:27 +08:00。
- 前端 E2E：`npx vitest run tests/layout_e2e.spec.js tests/identity_property_e2e.spec.js --reporter=basic` → `Test Files 2 passed (2)`，`Tests 7 passed (7)`。
- 小程序旅程：`npx vitest run tests/navigation_ia.spec.js --reporter=basic`（工作目录 `miniprogram/`）→ `Test Files 1 passed (1)`，`Tests 10 passed (10)`。
- 公式：`total 17 = pass 17 + fail 0 + skip 0 + blocked 0 + not_testable 0`。
- critical path 覆盖率 = 有已执行旅程用例的 Must Have 故事 5 / 5 = 100%；通过率 = 17 / 17 = 100%；**本层门控：PASSED**。

## 全量回归

| 范围 | 命令 | 计数 | 相对基线新增失败 |
|---|---|---|---|
| 前端 | `npx vitest run`（`frontend/`） | `Test Files 78 passed (78)`，`Tests 748 passed (748)` | 0（基线 744 全通过 + 新增 4 例） |
| 小程序 | `npx vitest run`（`miniprogram/`） | `Test Files 25 passed (25)`，`Tests 171 passed (171)` | 0 |
| 前端构建 | `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/` | `✓ built in 9.32s` | — |
| 小程序构建 | `npm run build:mp-weixin` | `DONE Build complete.` | — |

说明：PM 已在门控阶段复跑上述前端与小程序全量命令，结果一致。

## 用户旅程

### TC-E2E-801: 登录 → 导航顺序 → 菜单 → 身份页 → 隐私入口 → 旧地址
- 关联：US-396、US-397、US-399；环境：宽屏 jsdom。
- 步骤：登录 → 检查一级顺序 → 展开业委会决议 → 打开右上角菜单 → 进入身份页 → 访问 `/me/identity` 与旧地址 → 退出。
- 结果：PASS（含一级顺序、6 项菜单、身份页 Tab 新文案、隐私入口存在）。

### TC-E2E-802: 非业委会成员 + 窄屏总览
- 关联：US-396、US-397、US-399；环境：窄屏 jsdom。
- 结果：PASS（6 个“我的”入口、顺序与宽屏一致）。

### TC-E2E-910: 注册引导 → 身份与房屋
- 关联：US-396；环境：宽屏 jsdom。
- 结果：PASS（页面标题新文案，流程行为不变）。

### TC-E2E-1101~1104: 小程序三个身份 Tab
- 关联：US-400；环境：小程序测试运行时。
- 结果：PASS（Tab 文案为 身份与房屋 / 认证与申诉 / 同住人申请，切换与面板内容不变）。

## 缺陷

无。

## 人工验证清单

| 编号 | 对应 AC / TC | 步骤 | 期望结果 | 所需设备或环境 | 是否 critical path |
|---|---|---|---|---|---|
| MANUAL-001 | AC-398-03 | 在手机或窄屏浏览器打开 `/ocap/me/privacy`，滚动正文 | 文字自动换行，无横向滚动条 | 窄屏浏览器 / 真机 | 否 |
| MANUAL-002 | US-400 | 微信开发者工具导入 `dist/build/mp-weixin`，进入“我的”身份区域 | 三个 Tab 显示新文案，切换正常 | 微信开发者工具 | 是 |
| MANUAL-003 | US-397 | 真机登录后展开右上角菜单与窄屏“我的”页 | 隐私保护指引紧随系统设置，可进入阅读 | 真机浏览器 | 是 |
