<file_header>
  <author_agent>software-developer</author_agent>
  <timestamp>2026-12-05T13:08:08.5923295+08:00</timestamp>
  <project_name>ocap_cyber_admin_config</project_name>
  <version>1.0.0</version>
  <input_files>
    <file>requirements/requirements_spec.md</file>
    <file>requirements/user_stories.md</file>
    <file>architecture/module_design.md</file>
    <file>architecture/architecture_design.md</file>
    <file>architecture/tech_stack.md</file>
  </input_files>
  <phase>PHASE_05</phase>
  <status>APPROVED</status>
</file_header>

## 实现概览

增量修改既有 `backend/apps/cyber/`（新增 2 模型 / 1 迁移 / 配置读取改 DB / 4 个管理端视图 / 重启服务模块）与 `frontend/src/`（新增 1 页面 + 路由/菜单/API 封装）。无新增第三方依赖。实现按依赖拓扑：MOD-407（存储与读取，被依赖）→ MOD-408（配置 API）→ MOD-409（重启/状态）→ MOD-410（前端页面与导航）。后端沿用现有 `IsAdmin`、`ApiError`、`adminHttp` 模式；前端沿用 `cyberApi` + Element Plus + `<script setup>` 风格（与 `admin/Cyber.vue` 一致）。

## 改动清单（按拓扑顺序）

| 序号 | MOD | 文件 | 新建/修改 | 依赖前置 | 复杂度 | 改动要点 | 状态 |
|---|---|---|---|---|---|---|---|
| 1 | MOD-407 | backend/apps/cyber/models.py | 修改 | — | M | 新增 `CyberProviderSetting`（单行 id=1）与 `CyberConfigAudit`（含索引）模型 | DONE |
| 2 | MOD-407 | backend/apps/cyber/migrations/0002_provider_config.py | 新建 | 1 | M | 依赖 0001_initial；CreateModel 两张表 + 索引；可逆 | DONE |
| 3 | MOD-407 | backend/apps/cyber/conf.py | 修改 | 1 | H | 新增 `get_provider_config()`（DB 单行 + 5s 缓存 + env 回退）、`mask_secret()`；改写 `provider_config(kind)` 读 IFC-422；容量常量启动时读 DB（env 回退，异常安全） | DONE |
| 4 | MOD-407 | backend/apps/cyber/providers.py | 修改 | 3 | L | `_request` 白名单主机从 `get_provider_config().hosts` 读取（env 回退），即时生效 | DONE |
| 5 | MOD-408 | backend/apps/cyber/serializers.py | 新建 | 1 | M | `ProviderConfigSerializer`：输出掩码、输入校验（URL/model/hosts/capacity 范围）、api_key 空=保持 | DONE |
| 6 | MOD-408 | backend/apps/cyber/audit.py | 修改 | 1 | L | 新增 `record_config_audit(actor, action, ...)` 写 `CyberConfigAudit`（api_key 记 [REDACTED]） | DONE |
| 7 | MOD-408 | backend/apps/cyber/views.py | 修改 | 3,5,6 | M | 新增 `ProviderConfig` 视图 GET/PUT（IsAdmin）；写审计、失效缓存 | DONE |
| 8 | MOD-409 | backend/apps/cyber/services.py | 新建 | 6 | M | `restart_service(target)`（subprocess 调白名单脚本，timeout 10）、`service_status()`（systemctl is-active）、防抖检查 | DONE |
| 9 | MOD-409 | backend/apps/cyber/views.py | 修改 | 8 | M | 新增 `Restart`（POST，防抖 30s，202）与 `ServicesStatus`（GET）视图 | DONE |
| 10 | MOD-408/409 | backend/apps/cyber/urls.py | 修改 | 7,9 | L | 注册 4 条路由：provider-config GET/PUT、restart、services/status | DONE |
| 11 | MOD-410 | frontend/src/shared/api.js | 修改 | — | L | cyberApi 新增 4 个封装（providerConfig/saveProviderConfig/restartCyber/servicesStatus） | DONE |
| 12 | MOD-410 | frontend/src/router/index.js | 修改 | 11 | L | admin 子路由新增 `cyber/provider-config` | DONE |
| 13 | MOD-410 | frontend/src/layout/menus.js | 修改 | — | L | `admin.cyber` 改父项，含 2 子项（知识与审计 / 供应方配置） | DONE |
| 14 | MOD-410 | frontend/src/admin/CyberProviderConfig.vue | 新建 | 11,12,13 | M | 配置表单（掩码展示/留空保持）、已配置状态、重启按钮 + 轮询状态、冷却倒计时 | DONE |

## 需求追溯

| US | AC | 实现位置 | 状态 | 说明 |
|---|---|---|---|---|
| US-419 | AC-443-01 | views.py ProviderConfig.get / serializers.py / CyberProviderConfig.vue | DONE | GET 返回掩码配置，页面展示 |
| US-419 | AC-443-02 | views.py ProviderConfig.put / audit.py record_config_audit / models CyberConfigAudit | DONE | 持久化 + 审计 |
| US-419 | AC-443-03 | views.py permission_classes=[IsAdmin] / menus.js visibleFor | DONE | 非管理员 403、入口不可见 |
| US-419 | AC-443-04 | serializers.py 校验（base_url/api_key 必填性在 save 时校验） | DONE | 校验失败 400 不落库 |
| US-420 | AC-444-01 | conf.py get_provider_config 5s 缓存 + 写后失效；providers.py 每请求读取 | DONE | ≤5s 生效，无需重启 |
| US-420 | AC-444-02 | conf.py 缓存失效逻辑 | DONE | 双进程各自 ≤5s 过期 |
| US-421 | AC-445-01 | services.py restart_service / views.py Restart 202 / CyberProviderConfig.vue 轮询 | DONE | 60s 内返回 + 状态展示 |
| US-421 | AC-445-02 | services.py 非0退出→抛错；views.py 记失败审计 | DONE | 失败不显示成功 |
| US-421 | AC-445-03 | services.py 防抖（30s）→ views.py 429 | DONE | 冷却提示 |
| US-422 | AC-446-01 | conf.py mask_secret；serializers.py 输出 api_key_masked；前端占位 | DONE | 掩码保留末 4 位 |
| US-422 | AC-446-02 | audit.py [REDACTED]；services.py 不记录密钥 | DONE | 日志/审计无明文 |
| US-423 | AC-447-01 | audit.py record_config_audit（SAVE_CONFIG，字段清单） | DONE | api_key 值 [REDACTED] |
| US-423 | AC-447-02 | audit.py record_config_audit（RESTART，target/result） | DONE | 含操作人/时间/目标 |
| US-423 | AC-447-03 | 所有新视图 IsAdmin；审计无独立查询接口（复用现有 Audits 不暴露 CyberConfigAudit） | DONE | 仅管理员可达 |
| US-424 | AC-448-01 | providers.py `if not all(config.values()): raise ProviderError("PROVIDER_NOT_CONFIGURED")` → 503；serializers configured 字段；页面状态标识 | DONE | 未配置降级 |
| US-424 | AC-448-02 | 同上：配置完整则不抛 503 | DONE | 正常受理 |
| US-425 | AC-449-01 | menus.js admin.cyber 整组 audience 沿用（仅 admin 渲染后台） | DONE | 非管理员无入口 |
| US-425 | AC-449-02 | views.py IsAdmin → 403 | DONE | 直链被拦 |
| US-425 | AC-449-03 | services.py / 白名单脚本仅 restart ocap-cyber-worker + ocap-backend | DONE | Freeark 不在列表 |

## 迁移

`backend/apps/cyber/migrations/0002_provider_config.py`：依赖 `0001_initial`，`CreateModel` 两张表（`CyberProviderSetting`、`CyberConfigAudit`）+ `CyberConfigAudit` 的 `(action, created_at)` 索引。可逆：`RemoveModel`（回退丢配置与审计，E 阶段回滚前先停服务）。不迁移 env→DB 明文密钥（安全，由管理员经 UI 录入；env 保留回退）。

## 架构偏差

无。实现严格遵循 ADR-405~409 与 IFC-418~425。唯一实现细化（不改变语义）：原计划“容量常量在 conf 导入时读一次 DB”，实际改为 PEP 562 `__getattr__` 懒加载，以消除 app 初始化期访问数据库的 RuntimeWarning；容量仍为进程级缓存、改后需重启生效，语义与 REQ-FUNC-442 一致。

## 自验证（实际执行，2026-12-05）

环境：Windows 本地，仓库根 Python，Django 命令 `--settings=config.test_settings`（内存 SQLite，禁用迁移）；前端 `npm.cmd`（PowerShell 5）。无真实供应方调用；`restart_service` 本地因无 sudo/包装脚本会抛错→500（符合预期，目标机部署后由 E2 验证）。

| 命令（工作目录） | 实际结果 |
|---|---|
| `python manage.py check --settings=config.test_settings`（backend） | System check identified no issues (0 silenced). 退出0 |
| import 冒烟（`apps.cyber` conf/models/serializers/services/views） | 无 `RuntimeWarning: Accessing the database during app initialization`（容量常量懒加载，导入期不查库） |
| `python manage.py test tests.unit.test_cyber_safety --settings=config.test_settings` | Ran 8 tests, OK，退出0 |
| `python manage.py test tests.integration.test_requirements_numbering --settings=config.test_settings` | Ran 8 tests, OK，退出0（新批次编号与全仓无冲突） |
| `python manage.py test --settings=config.test_settings`（后端全量） | Ran 1367 tests / 81.2s / FAILED(failures=1, errors=1, skipped=2)；2 个异常均为环境性、非本专题引入（见下） |
| `npm.cmd run build`（frontend） | ✓ built in ~10s，退出0；stderr chunk-size 警告为既有构建噪声 |
| `npx.cmd vitest run`（frontend 全量） | 80 files / 753 tests passed / 608s，退出0（基线 753 维持，零回归） |

后端全量 2 个异常归因（均非本专题引入）：
- **errors=1** `tests.integration.test_cyber_failures.test_tc_int_018_real_pdf_spawn_ingest` → `ModuleNotFoundError: No module named 'pypdfium2'`。本地缺依赖；测试机 D4 已装，`ocap_cyber_agent` 报告记录该环境后端 1367 OK（skip2）。
- **failures=1** `tests.e2e.test_cyber_journeys.test_tc_e2e_001` → `AssertionError: None not found in ['2026-12-01', '2026-12-01']`。该用例是 5 个 journey 测试中唯一使用 `multiprocessing 'spawn'` + CASE pdf 子进程的（views 测试 line 96 patch `apps.cyber.parsers.multiprocessing.get_context`）。Windows 下 `spawn` 启动全新解释器，**不继承父进程的 monkeypatch**，子进程回退到真实 parsers 并触发 pypdfium2 缺失 → CASE 文档未入库 → 缺 None-dated source。Linux（`fork`，D4）下 patch 被继承，`ocap_cyber_agent` 报告记录 5/5 通过。本专题改动（conf/providers/新端点）不涉及 parsers/jobs/multiprocessing；该测试不设任何容量 env、providers 被完全 mock，已论证与本专题无因果。**GROUP_D 须在 Linux 测试机复跑确认。**

未验证（不伪称通过）：4 个新端点 + conf 懒加载 + services 的专项用例（GROUP_D 负责）、真实供应方 HTTPS 兼容、sudo 包装脚本与 systemctl 在目标机的实际行为（E2 部署后验证）、Freeark 隔离的运行时验证。

## 开放问题（[ASSUMPTION]，已由用户在 B 门控后确认）

- A-01：api_key GET 掩码、PUT 空=保持；本轮不提供“清空密钥”按钮（A-04）。
- A-02：重启 POST 近瞬时返回 202（脚本后台化），前端轮询最长 60s。
- A-03：“相应业主”=“相应服务”，重启目标 ocap-cyber-worker + ocap-backend。
- A-04：容量上下限 max_file_bytes [1MiB,60MiB] 默认 10MiB；max_chunks [100,20000] 默认 5000；max_queued [1,100] 默认 20。
- 容量常量经 conf 模块 `__getattr__`（PEP 562）懒加载：首次访问读 DB（无效→env→默认），进程生命周期内缓存，故容量改后需重启才生效（符合 REQ-FUNC-442）；不在模块导入期查库，避免 app 初始化期访问数据库的 RuntimeWarning。
- `CyberConfigAudit` 为 cyber 独立审计表，不接入核心 `AUDIT_ACTIONS`（与现有 `audit.py` 仅含 `analyse_risk` 一致）；无需登记全局动作注册表。
