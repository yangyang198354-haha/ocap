<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-11-29T16:33:02.1218428+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>1.0.0</version>
  <input_files><file>testing/test_plan.md</file><file>architecture/module_design.md</file></input_files>
  <phase>PHASE_07</phase>
  <status>APPROVED</status>
</file_header>

# 单元测试报告

## 摘要

2026-11-29，Windows、Vitest 2.1.9 和 jsdom，weather fetch 和 geolocation 替身。七项通过，零新增失败，本层门控 PASSED。

本层 total = pass + fail + skip + blocked + not_testable = 7 + 0 + 0 + 0 + 0 = 7。通过率 7 / 7 = 100%。分层过滤跳过的 11 条属于其他层，未计入本层。

## 执行输出

`frontend` 目录运行 `npx --no-install vitest run tests/home_resolutions.spec.js -t 'unit' --silent`。沙箱中的 esbuild 子进程启动受限，实跑使用本轮获批的本地运行权限。

```
Test Files  1 passed (1)
     Tests  7 passed | 11 skipped (18)
```

修正 E2E 夹具与路径后，最终再次运行 `npx --no-install vitest run tests/home_resolutions.spec.js --silent`。

```
Test Files  1 passed (1)
     Tests  18 passed (18)
```

## 分项结果

| 用例 | AC | 结果 |
|---|---|---|
| TC-UNIT-4200 | AC-374-01 | PASS。跨年周、默认地点温度状况、首次无定位 |
| TC-UNIT-4201 | AC-374-02 | PASS。用户授权、低精度坐标、正确数据及地点 |
| TC-UNIT-4202 至 4205 | AC-374-03 | PASS。拒绝、无支持、超时、无效坐标保留默认天气 |
| TC-UNIT-4206 | AC-374-03 | PASS。无效温度不破坏日期 |

## 基线与失败汇总

本次新增天气组件对应 7 个专项目标，7 项实跑通过。回流仅修改首页深色样式，PM 用回流后的代码复跑 `home_resolutions.spec.js` 等 5 个文件，60 项通过，含本报告的 7 项。无单元缺陷。
