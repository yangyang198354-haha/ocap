<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-11-29T16:33:02.1218428+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>1.0.0</version>
  <input_files><file>testing/test_plan.md</file><file>architecture/module_design.md</file><file>development/implementation_plan.md</file></input_files>
  <phase>PHASE_08</phase>
  <status>APPROVED</status>
</file_header>

# 集成测试报告

## 摘要

2026-11-29，Windows、Vitest 2.1.9 和 Django 内存 SQLite。Web 5 项、Django 70 项通过，零相关失败，本层门控 PASSED。total = 75 + 0 + 0 + 0 + 0 = 75，通过率 75 / 75 = 100%。分层过滤跳过的 13 条属于其他层，未计入本层。

## 执行输出

在 `frontend` 运行 `npx --no-install vitest run tests/home_resolutions.spec.js -t 'integration' --silent`。

```
Test Files  1 passed (1)
     Tests  5 passed | 13 skipped (18)
```

修正 E2E 夹具和路径后，最终 `npx --no-install vitest run tests/home_resolutions.spec.js --silent` 得到 `Tests  18 passed (18)`。

在 `backend` 运行：

```
python manage.py test tests.integration.test_frontend_contract.RouteContractTests tests.integration.test_frontend_contract.ProductReviewFieldContractTests tests.integration.test_multi_account_ux_contract tests.integration.test_batch1118_resolutions tests.integration.test_finance_accounts_api tests.integration.test_residency_api --settings=config.test_settings
```

```
Found 70 test(s).
Ran 70 tests in 3.403s
OK
```

## 契约和结果

客户端真实 api.js 收集 GET 的地址、方法和参数，Django 套件解析同一 Web 与小程序 API 路由，实测关键字段与端点权限。路径涵盖 `/me`、`/me/housing`、`/resident-applications/to-review`、`/ledger/accounts/summary`、`/ledger/reports` 及其明细、`/resolutions`。列表实测 public/mine 的 page 对象和 todo 原数组契约。Open-Meteo 请求由测试替身响应。

| 用例 | AC | 结果 |
|---|---|---|
| TC-INT-4200 | AC-376-01/02、AC-377-01 | PASS。正常账号、缺号、余额与路由一致 |
| TC-INT-4201 | AC-376-02、AC-378-02、AC-379-02 | PASS。游客不显示无权明细，无待审请求 |
| TC-INT-4202/4203 | AC-377-02 | PASS。入口回落有效默认；空数据不发报表请求 |
| TC-INT-4204 | AC-377-01 | PASS。新账户结果不会被旧请求覆盖 |
| 既有 RouteContractTests、ProductReviewFieldContractTests、MultiAccount、决议、账务、居住接口 | AC-376 至 AC-381 | 70 项 PASS，确认路由、字段和响应 |

## 基线与失败汇总

上述 75 项无失败。回流后的 PM 5 文件复跑 60 项通过，含本报告的 5 项 Web 集成用例。PM 的完整后端基线在 UTF-8 模式下 1268 项中 1265 通过、1 失败、2 跳过。唯一失败为既有 TC-INT-485 历史需求文档检查。无本阶段新增的集成缺陷。
