<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-03T23:05:00+08:00</timestamp>
  <project_name>ocap_web_nav_restructure</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_restructure/requirements/user_stories.md</file><file>project_workspace/ocap_web_nav_restructure/architecture/module_design.md</file><file>project_workspace/ocap_web_nav_restructure/development/implementation_plan.md</file></input_files>
  <phase>PHASE_08</phase>
  <status>APPROVED</status>
</file_header>

# 集成测试报告 — Web 导航栏菜单调整

## 摘要

- 执行时间：2026-12-03 23:02:14 +08:00；环境：Windows / Node（Vitest 2.1）/ jsdom。
- 命令：`cd frontend && npx vitest run tests/web_nav_restructure.spec.js tests/layout_pages.spec.js tests/user_menu.spec.js tests/batch1118_e2e.spec.js tests/batch1118_resolution_nav.spec.js tests/identity_property_e2e.spec.js tests/qa_int_theme.spec.js tests/theme.spec.js tests/qa_unit_theme.spec.js --reporter=basic`
- total = pass + fail + skip + blocked + not_testable = 156 + 0 + 0 + 0 + 0 = 156
- 通过率 = pass/(pass+fail+blocked) = 156/156 = 100%
- 判定模式：baseline（增量）— 相关集成用例零新增失败。**本层门控：PASSED**

## 执行输出

```
 Test Files  9 passed (9)
      Tests  156 passed (156)
   Start at  23:02:14
   Duration  65.64s
```

## 分项结果

按集成边界分组：

| TC | AC | 描述 | 结果 | 实际输出（FAIL 时） | 根因分类 |
|---|---|---|---|---|---|
| TC-INT-930 | AC-391-01、AC-395-01 | /claims 默认“我提交的”，scope=mine | PASS | — | — |
| TC-INT-931 | AC-391-02/04/05、AC-395-02 | ?tab=todo 打开待审批，scope=todo | PASS | — | — |
| TC-INT-932 | AC-391-04 | 切换 Tab 写/清 URL query | PASS | — | — |
| TC-INT-933 | AC-391-02/03/06 | 角标 3 显示、0 隐藏 | PASS | — | — |
| TC-INT-934 | AC-391-05 | 旧 props.section=todo 兜底 | PASS | — | — |
| TC-INT-935 | AC-392-01/02 | 用户菜单 5 项顺序（含退出第 6 项） | PASS | — | — |
| TC-INT-936 | AC-392-05 | 同住人角标 2 显示、0 隐藏 | PASS | — | — |
| TC-INT-937 | AC-393-02/03 | 首页管理快捷“待办”链接 /tasks，数量 4 | PASS | — | — |
| TC-INT-938 | AC-393-05 | 待办数 0 时不显示数字 | PASS | — | — |
| TC-INT-939 | AC-389-03、AC-394-02 | 底栏“业委会决议”，无单独“决议” | PASS | — | — |
| TC-INT-885/886/887/914 | AC-392-05 | 布局层右上角角标（既有） | PASS | — | — |
| TC-INT-896/897 | AC-391-01/04、AC-395 | 报销页 Tab 呈现与按钮（既有，已适配） | PASS | — | — |
| TC-INT-888 | AC-394-01/03 | 窄屏底栏 5 项与二级切换条（既有） | PASS | — | — |
| TC-E2E-1613 | US-253 | SideNav 展开/收起/焦点（改写为财务公开+业委会决议） | PASS | — | — |
| TC-E2E-910/913 | AC-392-03/05 | 注册/审批旅程，走右上角菜单与角标 | PASS | — | — |
| theme/qa_int/qa_unit 相关 | AC-389-03、AC-394-02 | 底栏与侧栏文案（既有，已适配） | PASS | — | — |

## 与基线对比（baseline 模式）

- 本层无失败。
- 因导航信息架构变更，以下既有用例做了断言适配（产品行为符合已批准 AC）：
  - `batch1118_resolution_nav.spec.js`：二级菜单载体由“我的房屋”改为“业委会决议/财务公开”。
  - `batch1118_e2e.spec.js` TC-E2E-1613：同上。
  - `identity_property_e2e.spec.js` TC-E2E-910/913：房屋三项改从右上角用户菜单进入，角标位置随迁移。
  - `theme.spec.js`、`qa_int_theme.spec.js`、`qa_unit_theme.spec.js`：底栏文案改“业委会决议”；路由组件计数 19→20（Claims 现只引用一次）。
  - `navigation_ia.spec.js`、`identity_property_menu_router.spec.js`：用户菜单 2 项→5 项，左侧不再有“我的房屋”。

## 失败汇总（需路由给开发）

无。
