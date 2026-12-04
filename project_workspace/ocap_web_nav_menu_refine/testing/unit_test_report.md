<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-04T10:28:22+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/testing/test_plan.md</file></input_files>
  <phase>PHASE_07</phase>
  <status>APPROVED</status>
</file_header>

# 单元测试报告 — Web 用户菜单文案与导航顺序细化

## 摘要

- 执行时间：2026-12-04 10:27 +08:00；环境：Vitest 2.1.9 + jsdom。
- 命令：`npx vitest run tests/layout_menus.spec.js tests/privacy_page.spec.js --reporter=basic`（工作目录 `frontend/`）。
- 公式：`total 25 = pass 25 + fail 0 + skip 0 + blocked 0 + not_testable 0`。
- 通过率 = 25 / (25 + 0 + 0) = 100%；判定模式 baseline；**本层门控：PASSED**。

## 执行输出

```
Test Files  2 passed (2)
     Tests  25 passed (25)
  Duration  11.15s
```

小程序单元相关（`navigation_ia.spec.js` 分层中的旅程断言并入 E2E 报告；`product_review_ui.spec.js` 已在全量回归通过）。

## 分项结果

| TC | AC | 描述 | 结果 |
|---|---|---|---|
| TC-UNIT-801 | AC-399-01 | 业委会成员一级项顺序 | PASS |
| TC-UNIT-802 | AC-399-01 | 非业委会成员一级项顺序 | PASS |
| TC-UNIT-805 | AC-397-01 | 用户菜单 6 项与顺序、隐私入口 URL | PASS |
| TC-UNIT-806 | AC-396-03 | 仅“身份与房屋”带 pendingReview 角标 | PASS |
| TC-UNIT-834 | AC-399-03 | 二级项与 `/claims` 解析不变 | PASS |
| TC-UNIT-2001 | AC-397-03、AC-397-04 | 隐私入口紧随系统设置且无 audience 限制 | PASS |
| TC-UNIT-2002 | AC-397-05 | `/me/privacy` 存在且未标记 public | PASS |
| TC-UNIT-2003 | AC-398-01、AC-398-02 | 版本 `2026-12-02` 与 6 小节标题一致 | PASS |
| TC-UNIT-2004 | AC-398-01、AC-398-04 | 页面只读渲染标题/版本/6 小节，无编辑控件 | PASS |

## 与基线对比（baseline 模式）

- 本层既有用例 21 条（`layout_menus.spec.js`）全部通过；新增 4 条（`privacy_page.spec.js`）全部通过。
- 新增失败：0。

## 失败汇总（需路由给开发）

无。
