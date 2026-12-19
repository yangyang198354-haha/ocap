<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-18T16:16:28.6181928+08:00</timestamp>
  <project_name>ocap_cyber_kb_files</project_name>
  <version>1.0.0</version>
  <input_files>
    <file>requirements/requirements_spec.md</file>
    <file>requirements/user_stories.md</file>
    <file>architecture/architecture_design.md</file>
    <file>architecture/module_design.md</file>
  </input_files>
  <phase>PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

# 技术栈选型 — 赛博知识库文件夹/文件结构管理

本专题为 INCREMENTAL，沿用项目画像 P1 与仓库现有依赖清单，不引入任何新增第三方依赖、不引入画像 P8 禁用技术。版本来源为仓库依赖清单与画像环境实测（未使用联网查询；无新依赖需要外部版本核实）。

## 技术选型表

| 类别 | 选型 | 版本（出处；查不到写"未知"） | 新增/沿用 | 理由 | 关联 REQ | 风险 |
|---|---|---|---|---|---|---|
| 语言（后端） | Python | 3.12（画像 P1；开发机画像 P4 实测 3.14.6，目标运行 Django 5.2.x） | 沿用 | 沿用现有 Django 后端代码与测试；不改变运行时 | REQ-NFUNC-104 | 低：开发机与目标版本差异属既有画像记录，测试在 Django test runner 下执行 |
| Web 框架 | Django + Django REST Framework | `Django>=5.2,<6.0`（`backend/requirements.txt:1`）；`djangorestframework>=3.15,<4.0`（`backend/requirements.txt:3`） | 沿用 | 新增 DRF `APIView`、模型/迁移、`transaction.atomic` 与 `select_for_update` 均沿用 `backend/apps/cyber/views.py:66-166` 既有模式 | REQ-FUNC-449~458、REQ-NFUNC-101/102 | 低：仅增量视图与服务；注意本机 Django 版本与目标版本差异按画像 P4 不自行安装/降级 |
| 数据存储 | MySQL 测试环境 / SQLite 测试库 | `mysqlclient>=2.2`（`backend/requirements.txt:10`）；测试用 SQLite 内存库（画像 P4 测试命令 `config.test_settings`） | 沿用 | 目录表/外键/唯一约束为常规 Django ORM；测试库自动执行手写迁移 | REQ-FUNC-449~458、REQ-NFUNC-102/103 | 中：MySQL 不支持条件唯一约束（故根目录同名由服务层锁保证）；迁移 `ALTER TABLE` 需备份与低峰执行（见技术风险） |
| 数据模型/迁移 | Django ORM + 手写 scoped migration `0008_kb_folders.py` | 既有迁移最新为 `backend/apps/cyber/migrations/0007_audit_checkpoint.py`；约定见画像 P6（手写 scoped、禁全量 `makemigrations` 产物，P8） | 沿用 | 与既有 `cyber` 应用迁移链一致，可逆、无需数据回填 | REQ-NFUNC-103、REQ-FUNC-449/458 | 中：反向迁移会丢弃文件夹归属数据（需部署/回滚计划标注手动保全）；部署顺序须先迁移后重启后端 |
| 前端框架 | Vue 3 + Vue Router + Element Plus | `vue ^3.5.13`、`vue-router ^4.4.5`、`element-plus ^2.8.7`（`frontend/package.json:21,23-24`） | 沿用 | 现有知识库管理页已使用 Element Plus 表格/弹窗/按钮（`frontend/src/admin/Cyber.vue`），增量使用其树/表单/确认框组件 | REQ-FUNC-450/454/456/457/459 | 低：仅页面增量，无路由/菜单改动；需注意大数据量下树渲染（管理员目录规模小，见 A-04） |
| HTTP 客户端 | axios | `axios ^1.7.9`（`frontend/package.json:20`；封装见 `frontend/src/shared/http.js:55-56`） | 沿用 | 新 API 沿用 `adminHttp`（管理员令牌、统一错误体转换） | REQ-FUNC-449~459、REQ-NFUNC-101 | 低：沿用 `cyberApi` 封装模式，无新拦截器 |
| 后端测试 | Django test runner（`manage.py test --settings=config.test_settings`） | 画像 P4 命令（`backend/`，`tests/{unit,integration,e2e,smoke}/test_*.py`） | 沿用 | 既有 cyber 集成/E2E 夹具（`backend/tests/e2e/test_cyber_journeys.py`、`tests/support.py`）可复用 | 全部 REQ 验证 | 低：全量测试耗时较长（画像记录 ~1814 tests），按定向+全量两阶段执行 |
| 前端测试 | Vitest + @vue/test-utils + jsdom | `vitest ^2.1.9`、`@vue/test-utils ^2.4.6`、`jsdom ^25.0.1`（`frontend/package.json:28-31`） | 沿用 | 既有 `frontend/tests/cyber_admin.spec.js` 的挂载/mock 模式直接扩展 | 前端 AC 与契约测试 | 低：需同步更新既有 mock；新增界面状态需覆盖 |
| 前端构建 | Vite | `vite ^6.0.1`（`frontend/package.json:30`）；命令 `npm run build -- --base=/ocap/`（画像 P4） | 沿用 | 现有 SPA 构建与 `/ocap/` 部署基路径不变 | 部署构建验证 | 低：部署前需设置 `VITE_API_BASE=/ocap/api/v1`（画像 P4） |
| 进程管理 | gunicorn + systemd | `gunicorn>=22.0`（`backend/requirements.txt:11`）；服务 `ocap-backend`（画像 P7） | 沿用 | 无新增进程/端口，仅重启既有后端与构建前端 | 部署 | 低：E2 按既有部署流程；本专题不修改 systemd 配置 |
| 容器化 | 无（不使用） | — | 不适用 | 画像 P8 禁用 Docker/容器化；沿用物理机部署 | 全部 | — |
| CI/CD | GitHub Actions（既有 `.github/workflows/ci.yml`，分支 `main`） | 画像 P7 记录（CI 只跑测试与构建，不部署） | 沿用 | 本专题无需修改 CI 配置；新增测试随既有测试命令发现（若 CI 命令未显式列出则沿用现有全量 runner） | 质量门控 | 低：需确认新测试文件命名 `test_*.py` / `*.spec.js` 被现有命令包含 |
| 部署方式 | 物理机 tar 打包 → scp → 解包 → 迁移 → systemd 重启（无 pscp 逐文件上传） | 画像 P7；P8 禁用 pscp 逐文件上传 | 沿用 | 仅 backend 代码 + migration + frontend dist 变更；无新环境 | REQ-NFUNC-103/104 | 低：不设计生产环境（画像 P7 无生产）；部署授权仅 GROUP_E2 |
| 审计存储 | 既有核心 `AuditLog`（Django ORM）+ `AuditService` | `backend/apps/core/models.py:6-27`、`backend/apps/core/audit.py:66-82`（既有表，无需迁移） | 沿用 | 复用统一审计表/查询接口/管理员权限/保留清理，避免新表与新端点（ADR-468） | REQ-NFUNC-105 | 低：需向 `AUDIT_ACTIONS` 登记 9 个动作（纯代码白名单）；现有测试按 assertIn 检查不断言完整集合 |
| 新增第三方依赖 | 无 | — | — | 全部功能可由现有 Django/DRF/ORM + Vue/Element Plus 完成，无需新库（INCREMENTAL 尽量不新增） | 全部 | 无新增许可证/维护风险 |

## 技术风险

| 级别 | 风险 | 缓解措施 |
|---|---|---|
| Medium | MySQL 上 `cyber_cyberdocument` 加列/外键与新建 `cyber_cyberfolder` 表的 DDL 在迁移期间可能短暂锁表；反向迁移会丢弃已组织的文件夹归属数据 | 由 GROUP_E1 在部署计划中列出迁移前数据库备份、低峰执行、迁移后核验表结构与既有资料可见性；部署顺序固定为“备份 → 迁移 → 重启新后端”；回滚时注明反向迁移的数据丢失并标 `[MANUAL_ROLLBACK_REQUIRED]`，代码回滚可先不执行反向迁移以保留数据 |
| Medium | 根目录（`parent=NULL`）同级文件夹同名无法由 MySQL 唯一索引阻止，若未来有绕过 `kb_folders` 服务层的写入会导致根目录出现同名文件夹 | 所有写路径集中在 MOD-466 服务并强制 `transaction.atomic()` + `capacity_lock()`；非根层有 `cyber_folder_sibling_unique` 数据库兜底；模型注释与代码评审检查；GROUP_D 覆盖根目录重名 409 用例与并发/重复提交场景 |
| Medium | 新增的元数据乐观锁 `CyberDocument.version` 需在每个管理写路径递增（现有 `PATCH`、重命名、移动、删除），遗漏会使 AC-511-02 冲突检测失效 | 统一在 `kb_folders` 服务/`Documents` 视图中集中更新并写测试断言各写路径 `version` 均递增；代码评审清单核对全部写入点；既有 `expected_revision` 契约不变 |
| Low | 资料重命名后 RAG 语料缓存可能短时返回旧标题（缓存启用时 `rag.py:77-83,113-131`） | 重命名更新 `updated_at`，语料签名包含 `Max('updated_at')`，下一次检索自动重建；测试覆盖缓存开启/关闭下来源标题更新（沿用 `tests/unit/test_cyber_rag_cache.py` 模式） |
| Low | 修改核心 `apps/core/audit.py` 动作白名单与 `frontend/src/admin/AdminAudit.vue` 追加列可能影响既有审计测试 | 仅追加常量与末列，保留原有列顺序/中文映射断言（`frontend/tests/product_review_rework2.spec.js:75-96` 列索引 0–5 不变）；回归运行核心审计与前端页面测试 |
| Low | 既有前端测试 `frontend/tests/cyber_admin.spec.js` 的 API mock/删除断言需更新，若更新不当可能弱化旧行为覆盖 | 只补充新 API mock 函数并把删除断言调整为携带 `expected_version`，保留上传/编辑/确认删除/审计页分离等全部既有断言；代码评审逐条核对 |
| Low | 前端 `Cyber.vue` 增量后状态增多（树、筛选、搜索、对话框、编辑态）可能产生请求竞态或页码越界 | 沿用 `Cyber.vue:47-55` 的 generation 竞态保护；筛选/搜索变化重置 `page=1`，删除后列表页越界回退；GROUP_D 覆盖搜索/空结果/切换文件夹交互 |
| Low | 迁移后 `ocap-cyber-worker` 进程仍是旧模型类（不读取新列），与新代码共享数据库 | 新列可空/有默认值、worker 不依赖新列；部署后可选重启 worker 统一版本；无需新任务类型或配置 |
