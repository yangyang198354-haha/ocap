---
feature: ocap_cyber_admin_config
phase: PHASE_10 CI/CD
doc_type: cicd_pipeline
status: APPROVED
version: 1.0.0
created_at: 2026-12-05T13:50:00+08:00
updated_at: 2026-12-05T13:50:00+08:00
owner: sdlc-devops-engineer
invocation: cyber-admin-GROUP_E1-001
---

# CI/CD 流水线 — ocap_cyber_admin_config

## 1. 范围与基线

本增量把赛博供应方配置（hosts / 四类供应方 base_url+api_key+model / 容量）从 `worker.env` 手编迁入管理后台 UI（数据库单行 `CyberProviderSetting`），并在管理后台导航新增「赛博」父菜单，含供应方配置页 + 重启生效动作（`POST /api/v1/admin/cyber/provider-config/restart`）。

变更面（来自本特性的净增量，已在 GROUP_C 落地、GROUP_D 验证通过）：

| 层 | 变更 | 类型 |
|---|---|---|
| 后端模型/迁移 | `backend/apps/cyber/migrations/0002_provider_config.py` | 新增迁移（建表 + 索引） |
| 后端配置 | `apps/cyber/conf.py`（`get_provider_config` / 容量常量懒加载 / 缓存失效） | 改 |
| 后端序列化 | `apps/cyber/serializers.py` | 新增 |
| 后端服务 | `apps/cyber/services.py`（`restart_service` / `service_status`） | 新增 |
| 后端视图/路由 | `apps/cyber/views.py` / `urls.py`（3 个 admin 端点） | 改 |
| 后端测试 | `tests/unit/test_cyber_provider_config.py`(16)、`tests/integration/test_cyber_provider_config_api.py`(15)、`tests/e2e/test_cyber_admin_config_journey.py`(3) | 新增（34 例） |
| 前端 | `admin/CyberProviderConfig.vue`、`layout/menus.js`、`router/index.js`、`shared/api.js`、4 个既有 spec 断言 | 新增 + 改 |
| 运维 | 目标机新增 `/usr/local/sbin/ocap-cyber-restart` + sudoers NOPASSWD | 部署期新增（见 deployment_plan） |

**CI 基线**：`.github/workflows/ci.yml`（三 job：backend Django 全量测试 / frontend vitest+build / miniprogram vitest+build），触发于 `push`/`PR`/`workflow_dispatch` 到 `main`。无独立 deploy job，测试环境发布由 `ocap-deploy` skill 手工执行（见 deployment_plan）。

## 2. 流水线定义（沿用现状，无结构性变更）

### 2.1 backend job（ci.yml:18-56）
- `working-directory: backend`，Python 3.13，`pip install -r requirements.txt`。
- `python manage.py check --settings=config.test_settings` → 系统检查。
- `python manage.py test --settings=config.test_settings -v 2` → **全量测试发现**，自动覆盖 `tests/unit` / `tests/integration` / `tests/e2e` 全部模块。

### 2.2 frontend job（ci.yml:58-88）
- `npm ci` → 主题检查 `--strict --check` → `npx vitest run` → `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/`。

### 2.3 miniprogram job（ci.yml:90-111）
- `vitest run` + `build:mp-weixin`。本特性不涉及小程序。

## 3. 本特性对流水线的影响评估

### 3.1 无需修改 CI（结论）
依据记忆 M-DE-044：当 CI 全量测试 job 已覆盖新增测试目录时，无需改 CI。本特性：
- 新增 34 个后端测试均落在已有 `tests/{unit,integration,e2e}` 目录内 → backend job 的 `manage.py test` 无参数全量发现会自动执行，**无需配置变更**。
- 不引入新的 pip 依赖（`serializers`/`services` 仅用 stdlib + Django；`tech_stack.md` 确认无新增依赖）→ `pip install -r requirements.txt` 不变。
- 不引入新的前端构建参数或环境变量 → frontend build 命令不变。
- 不涉及小程序 → miniprogram job 不变。

### 3.2 新增测试在 CI 上的可运行性核验
- **契约测试 TC-INT-PC-015** 读取 `frontend/src/shared/api.js` 校验 `cyberApi` 与 Django 路由一致：CI 为全仓 checkout，`frontend/` 存在，与本地一致 → 可通过（本地集成层已绿，15/15）。
- **pypdfium2**：CI 通过 `requirements.txt` 安装（`ci.yml:34` cache 路径指向 `backend/requirements.txt`），本地缺失该包导致的 2 个环境性异常（`test_tc_int_018_real_pdf_spawn_ingest` / `test_tc_e2e_001`）在 CI 的 Linux 全仓环境不会发生，已由目标机 Linux 复跑确认 0 失败（见 `testing/e2e_test_report.md` 回归对比）。
- **结论**：CI backend job 上本特性 34 例预期全绿，无新增失败。

### 3.3 制品与版本锚点
- 本特性遵循仓库无 git 部署约定（ocap-cyber-agent 基线亦未 commit/push）。E2 发布以「本地 HEAD `4b2127f` + 工作树状态 + tar SHA256 + 时间戳」作为版本锚点（M-DE-006），记录于 deployment_report。
- **重要范围门控**：当前工作树含本特性之外的在途改动（miniprogram 导航、web_nav 重排等，见 `git status`）。`ocap-deploy` 的 tar 方式会整体发布 `backend/` 工作树。E2 执行前，PM 必须与用户确认发布范围（是否先 commit 本特性、是否接受其它在途改动一并发布），并以确认的文件清单/提交作为制品来源。未确认不得执行发布。

## 4. 环境矩阵

| 环境 | CI 运行 | 发布方式 | 状态 |
|---|---|---|---|
| 测试（192.168.31.51） | 否（无 deploy job） | `ocap-deploy` 手工，E2 待用户授权 | PENDING |
| 生产 | — | 项目画像 P7 不存在生产环境 | N/A |

CI 仅作为合并前质量门（PR / push main），不执行部署；测试环境发布由 PM 按 deployment_plan 在用户明确授权后手工执行。

## 5. 回归预期（CI 合并后）
- backend job：本特性 34 例通过，全量无新增失败（相对基线 1367 + 34 = 1401，Windows 本地 2 例环境性异常在 CI Linux 不复现）。
- frontend job：4 个既有 spec 断言已随本特性更新（菜单标签、页数 19→20），主题检查通过，构建成功。
- 不触发部署。

## 6. 变更记录
- 1.0.0（2026-12-05）：初版。评估结论 = 现有 CI 覆盖本特性全部测试，无需修改 CI 配置；明确 E2 发布范围门控（工作树在途改动）与版本锚点策略。
