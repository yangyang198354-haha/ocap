<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-03T23:05:00+08:00</timestamp>
  <project_name>ocap_web_nav_restructure</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_restructure/requirements/user_stories.md</file><file>project_workspace/ocap_web_nav_restructure/architecture/module_design.md</file><file>project_workspace/ocap_web_nav_restructure/development/implementation_plan.md</file></input_files>
  <phase>PHASE_07</phase>
  <status>APPROVED</status>
</file_header>

# 单元测试报告 — Web 导航栏菜单调整

## 摘要

- 执行时间：2026-12-03 23:01:34 +08:00；环境：Windows / Node（Vitest 2.1）/ jsdom。
- 命令：`cd frontend && npx vitest run tests/layout_menus.spec.js tests/navigation_ia.spec.js tests/identity_property_menu_router.spec.js tests/web_nav_restructure.spec.js --reporter=basic`
- total = pass + fail + skip + blocked + not_testable = 54 + 0 + 0 + 0 + 0 = 54
- 通过率 = pass/(pass+fail+blocked) = 54/54 = 100%
- 判定模式：baseline（增量）— 新写用例全部通过且相关既有 unit 用例零新增失败。**本层门控：PASSED**

## 执行输出

```
 ✓ tests/layout_menus.spec.js (21 tests) 7ms
 ✓ tests/web_nav_restructure.spec.js (16 tests) 381ms
 ✓ tests/navigation_ia.spec.js (8 tests) 260ms
 ✓ tests/identity_property_menu_router.spec.js (9 tests) 3624ms
 Test Files  4 passed (4)
      Tests  54 passed (54)
```

## 分项结果

| TC | AC | 描述 | 结果 | 实际输出（FAIL 时） | 根因分类 |
|---|---|---|---|---|---|
| TC-UNIT-830 | AC-389-01、AC-392-01、AC-393-01 | 一级 5 项、决议改名、无待办 | PASS | — | — |
| TC-UNIT-831 | AC-390-01 | 财务公开三子项顺序与路由 | PASS | — | — |
| TC-UNIT-832 | AC-390-02 | 非委员会仅财务报表；过滤不改原树 | PASS | — | — |
| TC-UNIT-833 | AC-390-04 | 门户/用户/管理 key 全局唯一 | PASS | — | — |
| TC-UNIT-834 | AC-395-01/02 | /claims、/claims/todo 命中财务公开；用户菜单顺序与角标键 | PASS | — | — |
| TC-UNIT-835 | AC-395-02 | 路由 redirect 与 /claims 无 section prop | PASS | — | — |
| TC-UNIT-801/802/804/814 | AC-390-01/02/03/04 | 既有菜单结构与高亮 | PASS | — | — |
| TC-UNIT-1101 | AC-392-02 | 右上角 5 项顺序（改写自旧 2 项断言） | PASS | — | — |
| TC-UNIT-930~933 | AC-392-01/05 | 左侧无我的房屋、用户菜单角标键（改写自旧 IA） | PASS | — | — |
| TC-UNIT-811 | IFC-316 | 全菜单 key 唯一（含新增 portal.finance 子树） | PASS | — | — |

## 与基线对比（baseline 模式）

- 本层无失败，无新增失败。
- 既有 unit 用例仅做信息架构断言适配（TC-UNIT-1101、TC-UNIT-930~933），未降低断言强度。

## 失败汇总（需路由给开发）

无。
