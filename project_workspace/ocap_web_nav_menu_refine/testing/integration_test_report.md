<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-04T10:28:22+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/testing/test_plan.md</file></input_files>
  <phase>PHASE_08</phase>
  <status>APPROVED</status>
</file_header>

# 集成测试报告 — Web 用户菜单文案与导航顺序细化

## 摘要

- 执行时间：2026-12-04 10:27 +08:00；环境：Vitest 2.1.9 + jsdom，HTTP 层 mock。
- 命令：`npx vitest run tests/user_menu.spec.js tests/layout_nav.spec.js tests/layout_pages.spec.js tests/navigation_ia.spec.js tests/identity_property_identity_page.spec.js tests/identity_property_menu_router.spec.js tests/web_nav_restructure.spec.js --reporter=basic`（工作目录 `frontend/`）。
- 公式：`total 116 = pass 116 + fail 0 + skip 0 + blocked 0 + not_testable 0`。
- 通过率 = 116 / (116 + 0 + 0) = 100%；判定模式 baseline；**本层门控：PASSED**。

## 执行输出

```
Test Files  7 passed (7)
     Tests  116 passed (116)
  Duration  56.00s
```

## 分项结果

| 集成边界 | 覆盖内容 | 结果 |
|---|---|---|
| 菜单配置 ↔ 右上角菜单组件 | 6 项入口顺序、隐私入口、角标数字、点击跳转 | PASS |
| 菜单配置 ↔ 侧栏组件 | 一级顺序、可展开项顺序、无二级项顺序 | PASS |
| 菜单配置 ↔ 窄屏“我的”总览 | 6 个入口与顺序、与右上角同源 | PASS |
| 页面 ↔ 路由 | `/units`/`/units/appeal`/`/units/applications` 标题、Tab、正文引用 | PASS |
| 路由守卫 | `/me/privacy` 受保护（未标记 public） | PASS |
| 菜单 ↔ 高亮解析 | 旧地址 `/claims`、`/resolutions/mine` 解析不变 | PASS |

## 与基线对比（baseline 模式）

- 改动前同范围用例在 744 例全量中全部通过；本次同组 116 例全部通过。
- 新增失败：0。

## 失败汇总（需路由给开发）

无。
