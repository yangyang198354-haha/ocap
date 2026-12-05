<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-05T13:43:34+08:00</timestamp>
  <project_name>ocap_cyber_admin_config</project_name>
  <version>1.0.0</version>
  <input_files><file>testing/test_plan.md</file></input_files>
  <phase>PHASE_08</phase>
  <status>APPROVED</status>
</file_header>

## 摘要
- 执行时间：2026-12-05；环境：Windows 本地，`backend/`，`--settings=config.test_settings`；`ApiTestBase` 工厂提供管理员/普通用户令牌。
- 命令：`python manage.py test tests.integration.test_cyber_provider_config_api --settings=config.test_settings -v2`
- 范围：4 个新端点的 HTTP 契约、权限边界、重启冷却/失败、服务状态、前后端契约（M-TE-010 解析 `frontend/src/shared/api.js` 的 `cyberApi` ↔ Django 路由）。subprocess 全部 mock，不依赖 sudo/systemctl。
- **metrics：total = pass + fail + skip + blocked + not_testable = 15 + 0 + 0 + 0 + 0 = 15**
- 通过率 = 15/15 = 100%。
- 判定模式：baseline；阈值同上。
- **本层门控：PASSED**（15/15 通过；1 轮测试写法修正，非产品缺陷，进入 E2E 层）。

## 执行输出
```
$ python manage.py test tests.integration.test_cyber_provider_config_api --settings=config.test_settings -v2
...
Ran 15 tests in 0.057s
OK
```
<evidence>Ran 15 tests in 0.057s
OK</evidence>

> 修正记录（测试写法，非产品缺陷）：TC-INT-PC-015 初版断言 cyberApi 解析调用数 ==4，但 `cyberApi` 对象还包含基线（ocap_cyber_agent）的 documents/audits 调用；改为断言“本专题 4 个调用为子集且各自解析到正确视图类”，重跑通过。对应记忆 M-TE-010（契约测试解析客户端+路由，低成本发现漂移）。

## 分项结果（按集成边界）

| TC | AC | 描述 | 结果 | 实际输出（FAIL 时） | 根因分类 |
|---|---|---|---|---|---|
| TC-INT-PC-001 | AC-443-01, AC-448-01 | GET 未配置→200 configured=False，字段齐全 | PASS | — | — |
| TC-INT-PC-002 | AC-443-01/02, AC-446, AC-447-01 | PUT 全量→掩码回显+审计 [REDACTED] 无明文 | PASS | — | — |
| TC-INT-PC-003 | AC-443-02 | PUT 空 api_key 不擦除现有值 | PASS | — | — |
| TC-INT-PC-004 | AC-443-04 | PUT http url→400 INVALID_URL | PASS | — | — |
| TC-INT-PC-005 | AC-443-04 | PUT 越界容量→400 INVALID_CAPACITY + details | PASS | — | — |
| TC-INT-PC-006 | AC-443-04 | PUT 非对象体→400 | PASS | — | — |
| TC-INT-PC-007 | AC-447-01 | PUT 仅 hosts→审计 changed=hosts | PASS | — | — |
| TC-INT-PC-008 | AC-443-03, AC-449-02 | 普通用户四端点→403，无变更无审计 | PASS | — | — |
| TC-INT-PC-009 | AC-443-03 | 未登录→401 UNAUTHORIZED | PASS | — | — |
| TC-INT-PC-010 | AC-445-01, AC-447-02 | 重启受理→202 + ACCEPTED 审计（mock） | PASS | — | — |
| TC-INT-PC-011 | AC-445-03 | 30s 内重复→429 RESTART_COOLDOWN + retry_after | PASS | — | — |
| TC-INT-PC-012 | AC-445-02, AC-447-02 | 重启失败→500 + ACCEPTED/FAILED 双审计 | PASS | — | — |
| TC-INT-PC-013 | AC-449-03 | 非法 target→400 INVALID_TARGET，不写审计 | PASS | — | — |
| TC-INT-PC-014 | AC-445-01 | GET status→200 worker/backend（mock） | PASS | — | — |
| TC-INT-PC-015 | 契约 M-TE-010 | api.js cyberApi 4 调用↔路由+视图类 | PASS | — | — |

## 与基线对比（baseline 模式）
- 全部为新写用例，15/15 通过，无新增失败。
- 权限边界与既有 `IsAdmin`（`apps/core/permissions.py:19`）一致：普通用户→403 FORBIDDEN、未登录→401 UNAUTHORIZED，未引入新鉴权路径。

## 失败汇总（需路由给开发）
无。

## 缺陷
无。
