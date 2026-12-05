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
    <file>development/implementation_plan.md</file>
  </input_files>
  <phase>PHASE_05,PHASE_06</phase>
  <status>APPROVED</status>
</file_header>

## 摘要

本专题在已部署的 `ocap_cyber_agent`（未提交工作树）之上做增量：把 cyber 供应方配置（hosts/LLM/EMBED/ASR/OCR 的 base_url·api_key·model + 容量参数）从手动改 `worker.env` 迁到管理后台 UI，新增“赛博”导航子项“供应方配置”，并提供“重启生效”动作。

本专题改动文件共 **14 个**（后端 9：1 迁移新建 + 2 文件新建 + 6 文件修改；前端 5：1 页面新建 + 4 文件修改），另 **4 个前端既有测试断言**随菜单/页面契约演进而调整（见“现有测试调整”）。工作树中尚存在大量未提交的 `ocap_cyber_agent` 既有文件（`backend/apps/cyber/` 整体未跟踪、`miniprogram/*`、`backend/config/*` 等），**均不在本专题范围，未修改**；`git diff --stat` 因不含未跟踪文件而不能完整呈现本专题清单，故以下以 implementation_plan 改动表为准逐一核对。

五维模块平均分 **7.9/10**。CRITICAL 0；MAJOR 0；MINOR 3（均为设计取舍或低价值，状态 BY_DESIGN/ACCEPTED，不阻断）。新增专项用例由 GROUP_D 负责；既有回归通过不能替代这些用例。

## 文件 → MOD/IFC 映射

| MOD | 文件与接口 |
|---|---|
| 407 | `backend/apps/cyber/models.py`（新增 `CyberProviderSetting` 单行 id=1、`CyberConfigAudit` + 索引）、`migrations/0002_provider_config.py`、`conf.py`（`get_provider_config`/`mask_secret`/`is_configured`/懒加载容量）、`providers.py`（`_request` 白名单读配置）；IFC-422/423 |
| 408 | `backend/apps/cyber/serializers.py`（新建，掩码输出 + 输入校验）、`audit.py`（`record_config_audit`）、`views.py`（`ProviderConfig` GET/PUT）、`urls.py`；IFC-418/419/424 |
| 409 | `backend/apps/cyber/services.py`（新建，`restart_service`/`service_status`/冷却）、`views.py`（`Restart` POST、`ServicesStatus` GET）、`urls.py`；IFC-420/421/425 |
| 410 | `frontend/src/shared/api.js`（cyberApi +4 封装）、`router/index.js`（+1 子路由）、`layout/menus.js`（`admin.cyber` 改父项 +2 子项）、`admin/CyberProviderConfig.vue`（新建）；IFC-418~421 前端侧 |

## 自验证结果

环境：Windows 本地，仓库根 Python，Django 命令 `--settings=config.test_settings`（内存 SQLite，禁用迁移）；前端 `npm.cmd`（PowerShell 5）。无真实供应方调用；`restart_service` 本地无 sudo/包装脚本→抛错→500（预期内，E2 目标机验证）。

| 命令（工作目录） | 实际结果 |
|---|---|
| `python manage.py check --settings=config.test_settings`（backend） | System check identified no issues (0 silenced). 退出0 |
| import 冒烟 `apps.cyber` | 无 app 初始化期访问数据库的 RuntimeWarning（容量常量 PEP 562 懒加载） |
| `python manage.py test tests.unit.test_cyber_safety --settings=config.test_settings` | Ran 8 tests, OK，退出0 |
| `python manage.py test tests.integration.test_requirements_numbering --settings=config.test_settings` | Ran 8 tests, OK，退出0 |
| `python manage.py test --settings=config.test_settings`（后端全量） | Ran 1367 / 81.2s / FAILED(failures=1, errors=1, skipped=2)；2 异常均为环境性（见“环境异常”），非本专题引入 |
| `npm.cmd run build`（frontend） | ✓ built in ~10s，退出0 |
| `npx.cmd vitest run`（frontend 全量） | 80 files / **753 tests passed** / 608s，退出0（基线 753 维持，零回归） |

## 按模块评审

### MOD-407 存储与配置读取
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 8/10 | 8/10 | 8/10 | 8/10 | 7/10 |

- `CyberProviderSetting` 单行（pk=1 固定），`get_or_create(pk=1)` 保证 PUT 幂等；`CyberConfigAudit` 带 `(action, created_at)` 索引支撑冷却查询与时间线。models.py:102-135。
- `get_provider_config` 5s TTL 进程缓存 + DB 空行→env 回退（conf.py:66-80），写后 `invalidate_provider_config_cache` 使写进程立即可见（views.py:413）。双进程各自 ≤5s 过期（AC-444-02）。
- 容量常量经模块 `__getattr__` 懒加载（conf.py:114-143），首次访问读 DB→env→默认，进程内缓存；不在导入期查库，避免 `RuntimeWarning`（apps/cyber/apps.py ready() 导入 conf）。容量改后需重启生效（REQ-FUNC-442）。
- `_env_capacity` 对超范围 env 钳制到默认值（conf.py:36-42），与 ADR-409 边界一致；测试不设容量 env 时取值与原 conf 默认一致（已核对 model/migration 默认 5000/10MiB/20）。

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| — | — | — | 无 | — |

### MOD-408 配置 API（读写 + 校验 + 掩码）
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 8/10 | 9/10 | 8/10 | 8/10 | 7/10 |

- 输入校验（serializers.py:34-85）：`base_url` 须 https 且不含 userinfo/query/fragment（`_validate_url` serializers.py:10-18）；`api_key`/`model`/`hosts` 长度上限；capacity 越界→400 带 `details {field,min,max}`（AC-443-04）。`api_key` 空串=保持现有（views.py:402，永不擦除）。
- 输出掩码：`serialize_config` 永不返回明文 api_key，仅 `api_key_masked`（serializers.py:21-31，`mask_secret` conf.py:96-102）。
- 安全：3 个新视图均 `permission_classes=[IsAdmin]`（views.py:375/422/449）；审计 `detail` 把 `.api_key` 替换为 `.api_key[REDACTED]`（views.py:415），不落明文。
- 事务：PUT 在 `transaction.atomic()` 内更新单行，缓存失放在提交之后（views.py:389-413），无脏读。

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| CR-003 | MINOR | views.py:410-416 | 无变更的 PUT（`changed_fields` 为空）仍写一条 `no_change` 审计并失效缓存。功能无害，仅产生冗余审计行；可跳过但价值低。 | ACCEPTED |

### MOD-409 重启与状态
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 8/10 | 8/10 | 7/10 | 8/10 | 7/10 |

- `restart_service` 用 argv 列表调用（无 shell 注入），目标限定 `VALID_TARGETS=("worker","all")`（services.py:24-35），逾时 10s/非0退出→`ApiError 500`。
- 冷却 30s 基于最近一条 `result="ACCEPTED"` 的审计行（services.py:17-21），未到冷却→429 带 `details.retry_after`（views.py:430-435）。
- 审计时序：先写 ACCEPTED，再执行；失败补写 FAILED 并重抛（views.py:436-443），成功 202。
- `service_status` 探活 `systemctl is-active`，永不抛异常（services.py:38-49）；本地无 systemd 时返回 `active:false`，前端据此展示。

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| CR-001 | MINOR | services.py:17-21 + views.py:430-437 | 冷却为“读最近 ACCEPTED → 写 ACCEPTED”的非原子序列，两个并发 POST 可能同时越过冷却检查。仅管理员可达、30s 窗口、重启代价低，风险可接受。 | BY_DESIGN |
| CR-002 | MINOR | views.py:436-443 | ACCEPTED 审计先于执行写入；若执行失败，冷却仍以该 ACCEPTED 计时，管理员需等 30s 才能重试失败的重启。为 A-02“近瞬时返回 + 先受理”设计的取舍，可接受。 | BY_DESIGN |

### MOD-410 前端页面与导航
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 8/10 | 8/10 | 8/10 | 8/10 | 8/10 |

- `admin/CyberProviderConfig.vue`：掩码展示密钥、留空保持、容量 MiB↔bytes 换算、已配置状态标识、重启按钮 + 30s 冷却倒计时、最长 60s 状态轮询。
- 主题合规：使用 `el-input`（无自定义 border CSS），状态色用 `var(--el-color-success)`/`var(--el-color-warning)`，`<style scoped>` 无 `border/color/background` 等被 `admin_theme.spec.js` 禁止的声明，无 hex/rgb 字面量——已通过全量主题扫描（753 全绿）。
- 导航闭环：`menus.js` 把 `admin.cyber` 从叶子改为父项“赛博”，含“知识与审计”“供应方配置”两子项；`router/index.js` 注册 `cyber/provider-config`；非管理员不可见（沿用 admin audience）。

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| — | — | — | 无 | — |

## 现有测试调整（feature-required，非弱化基线）

因菜单/页面契约演进（REQ-FUNC-441：新增“赛博”导航组与配置子页），4 个前端既有测试断言需同步更新，均为**跟随新契约的等值断言调整**，未放宽任何阈值：

| 文件 | 调整 | 原因 |
|---|---|---|
| `frontend/tests/layout_menus.spec.js:73` | 末项菜单标签 `赛博知识与审计`→`赛博` | `admin.cyber` 由叶子改为父项“赛博” |
| `frontend/tests/layout_pages.spec.js:679` | 同上 | 同上 |
| `frontend/tests/layout_e2e.spec.js:368` | 同上 | 同上 |
| `frontend/tests/qa_unit_theme.spec.js:278` | 管理端页面计数 19→20，并更新注释 | 新增 `CyberProviderConfig.vue` 使管理端页面组件数 +1 |

调整后前端全量 753/753 通过，无新增失败。

## 未解决 / 遗留

- **未解决 CRITICAL：0**；**遗留 MAJOR：0**；**MINOR：3**（CR-001/002 BY_DESIGN，CR-003 ACCEPTED），均不阻断 C 门控。
- 后端全量 2 个异常为**环境性**，非本专题引入，已在 implementation_plan 自验证节详述归因：
  1. `test_cyber_failures.test_tc_int_018` 本地缺 `pypdfium2`（测试机 D4 已装，`ocap_cyber_agent` 报告记录该环境 1367 OK）。
  2. `test_cyber_journeys.test_tc_e2e_001` Windows `spawn` 不继承 monkeypatch 导致 CASE 文档未入库；Linux `fork`（D4）下 5/5 通过。本专题不涉及 parsers/jobs/multiprocessing，且该测试 providers 全 mock、不设容量 env，无因果。**GROUP_D 须在 Linux 测试机复跑确认零回归。**

## 风险与待验证（移交 D / E2）

- 4 个新端点（provider-config GET/PUT、restart、services/status）+ conf 懒加载 + services 冷却/状态 的专项用例 → GROUP_D。
- 真实供应方 HTTPS 兼容、掩码/留空保持、容量边界 400 错误体 → GROUP_D 样本。
- sudo 包装脚本 `/usr/local/sbin/ocap-cyber-restart` + sudoers NOPASSWD 限定规则 → GROUP_E1 计划、E2 部署落地后实际验证重启与冷却。
- Freeark 隔离（仅重启 ocap-cyber-worker/ocap-backend，不动 Freeark 端口/目录/服务）→ E2 运行时验证。
