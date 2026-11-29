<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-11-29T16:33:02.1218428+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>1.0.0</version>
  <input_files><file>testing/test_plan.md</file><file>testing/unit_test_report.md</file><file>testing/integration_test_report.md</file></input_files>
  <phase>PHASE_09</phase>
  <status>APPROVED</status>
</file_header>

# 端到端测试报告

## 摘要

critical path 口径：替代（Vitest + jsdom 挂载真实 Vue 应用和路由，HTTP 使用本地替身，PM 用 Chromium 补充验证真实布局）。
6 条新增旅程全通过，覆盖率 8/8，通过率 6/6。对新增可执行旅程，total = pass + fail + skip + blocked + not_testable = 6 + 0 + 0 + 0 + 0 = 6。DEF-4200 已修复并由 PM 和测试组通过真实 Chromium 复验。Web 全量零新增失败，D 自动化门控 PASSED，真实定位和天气服务仍待现场验证。

## 执行输出及全量回归

`frontend` 运行 `npx --no-install vitest run tests/home_resolutions.spec.js --silent`。第一次 E2E 验证定位到测试夹具及文件路径问题，修正后最终集中执行记录如下。

```
Test Files  1 passed (1)
     Tests  18 passed (18)
```

补跑调整后的旧旅程 `npx --no-install vitest run tests/identity_property_e2e.spec.js -t 'TC-E2E-913' --silent`，验证首页真实链接、旧地址重定向、通过审批及同住人权限。

```
Test Files  1 passed (1)
     Tests  1 passed | 3 skipped (4)
```

本轮 Web 全量使用 `npx --no-install vitest run --passWithNoTests --silent`，改动前归档隔离基线为 66 文件、652 项全部通过。PM 已跑小程序 23 文件、158 项全部通过。后端 UTF-8 全量 1268 项中 1265 通过，唯一失败是既有 TC-INT-485 历史需求文档回归，另 2 跳过。该历史检查由 PM 单独复跑 1/1 通过，保留全量中的原始结果。

```
Test Files  67 passed (67)
     Tests  670 passed (670)
```

Web 全量 670 = 670 + 0 + 0 + 0 + 0，比 652 项隔离基线新增 18 项通过、零新增失败。全量用的是已调整待审批断言的测试。全量进程启动于仅影响首页深色布局的 DEF-4200 修复之前，最终样式用下列 PM 专项与真实 Chromium 复验覆盖。

PM 在修复 DEF-4200 后重新构建 Web，耗时 23.45 秒，再运行 `npx --no-install vitest run --silent tests/home_resolutions.spec.js tests/brand.spec.js tests/identity_property_e2e.spec.js tests/ui_blocks.spec.js tests/layout_css.spec.js`。

```
Test Files  5 passed (5)
     Tests  60 passed (60)
```

## 用户旅程

| TC | 关联 | 操作与实测结果 | 结论 |
|---|---|---|---|
| TC-E2E-4200 | AC-374-01、AC-375-01/02、AC-376-01、AC-377-01 | 首页显示成华区和当天，账户行能键盘聚焦；分别点击账号及余额后真实路由进入账户 8，两次只请求账户 8。PM Chromium 中只有被指向账户行的背景改变 | PASS |
| TC-E2E-4201 | AC-378-01、AC-379-01 | 4 套房屋和 4 项待审批均预览前三条；点待审批条目后进入真实审批 Tab，并能看到第 4 条 | PASS |
| TC-E2E-4202 至 4204 | AC-380-01、AC-381-01 | 三分区各 110 条，点击前后与页码，改为 50 和 100 条后回首页，断言服务端 scope/page/page_size | PASS |
| TC-E2E-4205 | AC-380-02、AC-381-02 | 从 110 条分区第 6 页切为 2 条再切 0 条，页码均为 1；空态保留条数选择且声明 16px 分隔 | PASS |

PM 独立以已构建前端及本地 HTTP 替身启动 Chromium。在 1280px 和 390px 三分区真实间距均为 16px，页面无水平溢出，实点 1→2→1 及 50 条/页。在浏览器中模拟定位，欢迎卡从成华区切换到当前定位天气；同住人待办进入实际审批 Tab。自动化未连接真实天气服务。

GROUP_D 另以 PM 临时 Chromium 探针独立复验，仓库根执行 `node $probe frontend/dist --dark-only --assert-dark`，退出码 0。

```
neon [{"display":"grid","titleWhiteSpace":"normal"},{"display":"grid","titleWhiteSpace":"normal"}]
terminal [{"display":"grid","titleWhiteSpace":"normal"},{"display":"grid","titleWhiteSpace":"normal"}]
```

## 缺陷

| DEF | 级别 | 现象 | 复现步骤及位置 |
|---|---|---|---|
| DEF-4200 | MINOR | 深色主题首页长决议与公告标题由原有折行退化为单行截断，原有三列布局被局部样式覆盖 | CLOSED。回流调整 Home.vue:553 和 dark-surfaces.css:229-240 后，PM Chromium 在 Neon、Terminal 的决议和公告行均实测 `display: grid`、`white-space: normal`。源码规则提供 `overflow-wrap: anywhere`。 |

## 人工验证清单

| 编号 | AC | 操作 | 期望 | 环境 | 是否 critical path |
|---|---|---|---|---|---|
| MAN-01 | AC-374-02/03 | 在授权的 HTTPS 目标环境分别允许与拒绝定位 | 允许显示当前位置天气，拒绝保持成华区，服务异常时卡片其余信息可见 | 浏览器、设备定位与目标环境网络 | 是，真实外部环境项 |
