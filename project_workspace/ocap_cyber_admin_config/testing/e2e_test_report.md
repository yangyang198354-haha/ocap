<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-05T13:43:34+08:00</timestamp>
  <project_name>ocap_cyber_admin_config</project_name>
  <version>1.0.0</version>
  <input_files><file>testing/test_plan.md</file></input_files>
  <phase>PHASE_09</phase>
  <status>APPROVED</status>
</file_header>

## 摘要
critical path 口径：替代（多步 API 旅程；项目无浏览器 E2E 框架，按 M-TE-043 以最高层可执行端到端级用例替代，真实浏览器视觉见人工验证清单 M-05）。
- 执行时间：2026-12-05；环境：Windows 本地 `backend/`，`--settings=config.test_settings`。
- 命令：`python manage.py test tests.e2e.test_cyber_admin_config_journey --settings=config.test_settings -v2`
- **metrics：total = pass + fail + skip + blocked + not_testable = 3 + 0 + 0 + 0 + 0 = 3**
- 通过率 = 3/3 = 100%。
- critical path 覆盖率 = 有 E2E 用例的 Must Have 故事 / Must Have 故事总数 = 6/6 = 100%（US-419/420/421/423/424/425 均由 TC-E2E-PC-001 覆盖，US-419-03/US-425 由 TC-E2E-PC-003 覆盖）。
- critical path 通过率 = 6/6 = 100%。
- 判定模式：baseline；**本层门控：PASSED**（3/3 通过，无产品缺陷）。

## 全量回归
- **本地（完整 repo，同环境前后对比）：**
  - 命令：`python manage.py test --settings=config.test_settings`
  - 本专题后：`Ran 1401 tests in 41.590s` / `FAILED (failures=1, errors=1, skipped=2)`
  - 基线（本专题前，同机）：`Ran 1367 ... FAILED (failures=1, errors=1, skipped=2)`
  - 差值：+34（16 单元 + 15 集成 + 3 E2E，全部通过）；**新增失败 = 0**。
  - 残留 2 项与基线完全一致，均为环境性、非本专题引入：
    1. `ERROR: tests.integration.test_cyber_failures...test_tc_int_018_real_pdf_spawn_ingest` → `ModuleNotFoundError: No module named 'pypdfium2'`（本地未装；测试机已装）。
    2. `FAIL: tests.e2e.test_cyber_journeys...test_tc_e2e_001_...` → `AssertionError: None not found in ['2026-12-01','2026-12-01']`（Windows `multiprocessing spawn` 不继承父进程 monkeypatch；Linux `fork` 继承）。本专题不涉及 parsers/jobs/multiprocessing，该测试 providers 全 mock 且不设容量 env，无因果关系。
- **Linux 复核（192.168.31.51，免密 SSH，`backend/venv` 含 pypdfium2）：** 仅运行上述 2 个异常所在模块 → `Ran 11 tests in 1.137s` / `OK` / `EXIT=0`，证明 2 项本地异常为环境性（Windows-only），在 Linux 通过。
  <evidence>Ran 11 tests in 1.137s
OK
EXIT=0</evidence>
- **Linux 全量套件（同机 baseline，不含本专题代码）：** `Ran 1367 ... FAILED (failures=18, errors=68, skipped=1)`。该 86 项失败**全部为部署树环境产物**：该机 `backend/` 为 backend-only 部署，缺少 `frontend/` 源码（导致 `test_*_contract` / `RouteContract` / `test_frontend_contract` 等约 50 项契约测试因读不到 api.js/页面而 ERROR）与 `project_workspace/` 文档（导致 `test_requirements_numbering` 等 ERROR），以及 content 媒体/封面测试依赖前端或媒体目录。这些失败存在于 baseline（本专题代码未上该机），与本专题无关；该机是运行时部署目标，非完整 repo 测试 runner。完整 repo 的 Linux（D4）全量为 0 失败（ocap_cyber_agent 报告）。本专题回归判定以**本地同环境前后对比**（+34、0 新增）为准，E2 部署后将在该机补跑本专题专项用例做最终确认。
- **前端：** GROUP_C 已全量 `npx vitest run` → 80 files / 753 tests passed / exit 0，基线 753 维持零回归；本专题未新增前端用例，4 个既有断言随菜单/页面契约演进同步更新（非弱化），已在 code_review_report 说明。

## 用户旅程

### TC-E2E-PC-001：管理员配置赛博供应方并重启生效（critical path）
- 关联：US-419 / US-420 / US-421 / US-423 / US-424 / US-425；AC-443~449（除纯前端视觉与真实 sudo）；环境：SQLite 内存，mock `restart_service`/`service_status`。

| 步骤 | 操作 | 期望响应 | 实际响应 | 结果 |
|---|---|---|---|---|
| 1 | 管理员 GET /admin/cyber/provider-config | 200，configured=False | 200 configured=False | PASS |
| 2 | PUT 全量配置 FULL_CFG | 200，configured=True | 200 configured=True | PASS |
| 3 | 检查响应体 | 无 api_key 明文，掩码正确 | 无明文，掩码末 4 | PASS |
| 4 | 同进程读 conf.provider_config("llm")（未重启） | 读到新密钥（即时生效 AC-444） | base_url/api_key 为新值 | PASS |
| 5 | conf.is_configured() | True（不再 503，AC-448-02） | True | PASS |
| 6 | POST /restart {target:worker}（mock） | 202 {accepted:true} | 202，mock 被调用 worker | PASS |
| 7 | GET /services/status（mock active） | 200 worker.active=true | 200 active | PASS |
| 8 | 查 CyberConfigAudit | SAVE_CONFIG+RESTART；无明文；保存含 [REDACTED] | 符合 | PASS |

- 结论：PASS

### TC-E2E-PC-002：容量参数改动需重启生效（AC-445-01）
- 关联：US-421 / AC-445-01；证明容量为进程生命周期缓存，PUT 不失效该缓存。

| 步骤 | 操作 | 期望响应 | 实际响应 | 结果 |
|---|---|---|---|---|
| 1 | 清缓存，访问 conf.MAX_CHUNKS（无 DB 行） | 缓存默认 5000 | 5000，已入缓存 | PASS |
| 2 | PUT {capacity:{max_chunks:9999}} | 200 | 200 | PASS |
| 3 | 查 DB 行 max_chunks | 9999（已持久化） | 9999 | PASS |
| 4 | 查 conf._capacity_cache["max_chunks"]（未重启） | 仍 5000（PUT 未失效容量缓存） | 5000 | PASS |
| 5 | conf.MAX_CHUNKS（未重启） | 5000 | 5000 | PASS |
| 6 | 清缓存（模拟重启）后 conf.MAX_CHUNKS | 9999（新值生效） | 9999 | PASS |

- 结论：PASS（容量改后持久化但进程内不即时生效，须重启；与 REQ/ADR-409 一致）

### TC-E2E-PC-003：非管理员旅程被拒（AC-443-03 / AC-449-02）
- 关联：US-419 / US-425；管理员先建立基线配置，普通用户随后全端点尝试。

| 步骤 | 操作 | 期望响应 | 实际响应 | 结果 |
|---|---|---|---|---|
| 1 | 管理员 PUT 建立配置 | 200 | 200 | PASS |
| 2 | 普通用户 GET/PUT/restart/status | 全部 403 | 全部 403 | PASS |
| 3 | 查 DB 行 / 审计计数 | 未变更、无新增审计 | 未变更、计数不变 | PASS |

- 结论：PASS

## 缺陷
无（`<defects>` 为空）。本专题未发现产品缺陷；集成层 1 轮修正为测试写法（契约子集断言），非产品问题。

## 人工验证清单
（自动化不可覆盖项；E2 部署测试环境后执行）

| 编号 | 对应 AC / TC | 步骤 | 期望结果 | 所需设备或环境 | 是否 critical path |
|---|---|---|---|---|---|
| M-01 | 迁移 0002（M-TE-047） | 测试机 MySQL 执行 `python manage.py migrate cyber` | 生成 cyber_cyberprovidersetting、cyber_cyberconfigaudit 两表及索引 cyber_cfg_audit_idx | 测试机 192.168.31.51 + MySQL ocap 库 | 否 |
| M-02 | AC-445-01 | 部署 `/usr/local/sbin/ocap-cyber-restart` + sudoers NOPASSWD（仅该脚本）；以 gunicorn 运行用户 `sudo ocap-cyber-restart worker` | 退出 0；ocap-cyber-worker 重启成功 | 测试机 + sudo 权限 | 是 |
| M-03 | AC-449-03 | 触发重启后 `systemctl is-active ocap-cyber-worker ocap-backend`，并查 Freeark uvicorn/nginx/frpc | cyber 两服务 active；Freeark 三服务仍 active（未受波及） | 测试机共存服务 | 是 |
| M-04 | AC-444-01/02, AC-445-01 | UI 改 api_key 保存后 ≤5s，用真实 worker 发起一次问答 | 新请求使用新密钥；worker/backend 未重启；改容量后重启生效 | 测试机 + 可达供应方（或 mock 供应方） | 是 |
| M-05 | AC-443-01, AC-446-01, AC-445-03（视觉） | 管理员浏览器打开“赛博→供应方配置” | 父菜单含子项；密钥框显示掩码；容量以 MiB 显示；重启按钮 30s 冷却倒计时；未配置时显示“未配置”标识 | 浏览器（Chrome/Edge） | 否 |
