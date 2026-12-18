<file_header>
  <author_agent>software-developer</author_agent>
  <timestamp>2026-12-18T16:33:38.8410523+08:00</timestamp>
  <project_name>ocap_cyber_kb_files</project_name>
  <version>1.0.0</version>
  <input_files>
    <file>requirements/requirements_spec.md</file>
    <file>requirements/user_stories.md</file>
    <file>architecture/architecture_design.md</file>
    <file>architecture/module_design.md</file>
    <file>architecture/tech_stack.md</file>
    <file>development/implementation_plan.md</file>
  </input_files>
  <phase>PHASE_06</phase>
  <status>APPROVED</status>
</file_header>

## 摘要

- 改动范围（`git diff --stat`）：12 个已跟踪文件变更，`409 insertions(+), 33 deletions(-)`（含 2 个既有测试最小适配与 1 个 SDLC 收件箱自动追加文件 `project_workspace/_kb_inbox.jsonl`，不属产品改动）；另有 2 个新建产品文件 `backend/apps/cyber/kb_folders.py`（约 300 行）与 `backend/apps/cyber/migrations/0008_kb_folders.py`（38 行）。
- 产品文件清单：`backend/apps/core/audit.py`、`backend/apps/cyber/models.py`、`backend/apps/cyber/views.py`、`backend/apps/cyber/urls.py`、`backend/apps/cyber/kb_folders.py`（新）、`backend/apps/cyber/migrations/0008_kb_folders.py`（新）；`frontend/src/shared/api.js`、`frontend/src/admin/cyberAdmin.js`、`frontend/src/admin/Cyber.vue`、`frontend/src/admin/cyberAdmin.css`、`frontend/src/admin/AdminAudit.vue`。既有测试适配：`backend/tests/integration/test_cyber_boundaries.py`、`frontend/tests/cyber_admin.spec.js`。
- 五维平均分：8.5 / 10（MOD-465 8.6、MOD-468 9.2、MOD-466 8.6、MOD-467 8.0、MOD-469 8.0）。
- 问题统计：CRITICAL 0（已修复 0）；MAJOR 0；MINOR 6（开发自评审中修复 1，遗留 5 条均为已接受的设计权衡/兼容说明，逐条见下）。
- 结论：所有 Must Have（12 个故事、34 条 AC）与 Should Have（2 个故事、4 条 AC）在实现层面均有对应实现位置；CRITICAL 已清零；前后端自验证通过；遗留项无阻塞。

## 文件 → MOD/IFC 映射

| 文件 | MOD | IFC | 变更性质 |
|---|---|---|---|
| `backend/apps/cyber/models.py` | MOD-465 | — | 修改（新增 `CyberFolder`、`CyberDocument.folder/version`） |
| `backend/apps/cyber/migrations/0008_kb_folders.py` | MOD-465 | — | 新建（手写 scoped 迁移） |
| `backend/apps/core/audit.py` | MOD-468 | IFC-484 | 修改（登记 9 个审计动作） |
| `backend/apps/cyber/kb_folders.py` | MOD-466/468 | IFC-483、IFC-484 | 新建（领域校验/树/原子写/审计封装） |
| `backend/apps/cyber/views.py` | MOD-467 | IFC-473~482 | 修改（新端点与既有接口扩展） |
| `backend/apps/cyber/urls.py` | MOD-467 | IFC-473~482 | 修改（新增 4 条路由） |
| `frontend/src/shared/api.js` | MOD-469 | IFC-485 | 修改（`cyberApi` 新增/扩展 7 个方法） |
| `frontend/src/admin/cyberAdmin.js` | MOD-469 | IFC-485 | 修改（`flattenFolders/folderOptions/findFolder/detailSummary`） |
| `frontend/src/admin/Cyber.vue` | MOD-469 | IFC-485（消费 IFC-473~482） | 修改（目录树/对话框/搜索/文件夹选择/动作） |
| `frontend/src/admin/cyberAdmin.css` | MOD-469 | IFC-485 | 修改（目录布局/对话框样式） |
| `frontend/src/admin/AdminAudit.vue` | MOD-468 | IFC-484 | 修改（末尾追加“详情”列） |
| `backend/tests/integration/test_cyber_boundaries.py` | 回归适配 | IFC-473~482 契约路由 | 修改 1 行（整型文件夹路由解析） |
| `frontend/tests/cyber_admin.spec.js` | 回归适配 | IFC-485 | 修改（mock/字段/删除参数断言） |

## 自验证结果

1. 后端静态/编译检查：
   - 命令：`python -m compileall -q backend` → 输出 `compile_rc=0`；导入检查 `python -c "...django.setup(); from apps.cyber import kb_folders, views..."` → `import_ok`。
2. 既有 cyber 相关测试（第一批）：
   - 命令：`cd backend && python manage.py test tests.e2e.test_cyber_journeys tests.integration.test_cyber_failures tests.integration.test_requirements_numbering --settings=config.test_settings`
   - 输出尾部：`Found 19 test(s). ... Ran 19 tests in 10.881s / OK`（exit 0）。
3. 既有 cyber 相关测试（第二批，含契约路由解析）：
   - 命令：`cd backend && python manage.py test tests.e2e.test_cyber_admin_config_journey tests.integration.test_cyber_lifecycle tests.integration.test_cyber_boundaries tests.integration.test_cyber_provider_config_api --settings=config.test_settings`
   - 首次执行：`Found 49 test(s)`，`ERROR: test_tc_int_006_both_client_routes_resolve ... Resolver404`（新 `/admin/cyber/folders/<int:id>` 路由被既有契约测试按 UUID 替换）；按“现有测试最小调整”仅改 `test_cyber_boundaries.py:121` 对 `/folders/` 也使用整型 `'1'`。
   - 复跑输出尾部：`Ran 49 tests in 0.761s / OK`（exit 0）。
4. 迁移一致性与可执行性（独立临时脚本，位于系统临时目录，不在仓库）：
   - 图检查：`MIGRATION_GRAPH_OK 13 steps; last= ('cyber', '0008_kb_folders')`；
   - 自动检测：`PENDING_CYBER_CHANGES {}`（模型与迁移无差异）；
   - 全新 SQLite 应用迁移：`MIGRATION_APPLY_OK ['active', ..., 'folder_id', ..., 'version']`（`cyber_cyberfolder` 表与 `cyber_cyberdocument.{folder_id,version}` 生成成功）。
   - 说明：`python manage.py makemigrations --check --dry-run cyber --settings=config.test_settings` 因测试设置 `MIGRATION_MODULES={...: None}` 报 `ValueError: migrations have been disabled`，无法直接运行；采用上述等价自动检测 + 实际应用迁移替代，并在报告中如实记录。
5. 新功能 API 冒烟（独立临时脚本，使用 `config.test_settings` + `APIClient`，未加入仓库测试；由 GROUP_D 写正式测试）：
   - 覆盖：文件夹根/嵌套创建、同级重名 409、空白 400、父不存在 404、树接口计数；资料上传到文件夹/根目录/无效目标；按 `folder_id=root|id` 与 `q` 过滤；重命名（标题更新、`revision` 与 `CyberJob` 数量不变、过期版本 409、空白 400）；移动到子文件夹/根目录/无效目标/缺失 `folder_id`；文件夹重命名/移动/自身与子孙循环 400；非空删除 409、空文件夹删除 200、删除后再次 404、缺 `expected_version` 400；资料编辑带/不带 `folder_id` 与回到根目录；资料删除带版本校验、清空 `folder`、列表隐藏；非管理员写/读 403 与匿名 401；9 个审计动作落库与 `/admin/audit-logs` 过滤查询、普通用户 403。
   - 输出：`SMOKE_OK {'folders': 6, 'documents': 3, 'audits': 20, 'actions': ['CYBER_DOCUMENT_DELETED', 'CYBER_DOCUMENT_MOVED', 'CYBER_DOCUMENT_RENAMED', 'CYBER_DOCUMENT_UPDATED', 'CYBER_DOCUMENT_UPLOADED', 'CYBER_FOLDER_CREATED', 'CYBER_FOLDER_DELETED', 'CYBER_FOLDER_MOVED', 'CYBER_FOLDER_RENAMED']}`（exit 0）。
6. 前端定向测试：
   - 命令：`cd frontend && npx vitest run tests/cyber_admin.spec.js` → `Test Files 1 passed (1) / Tests 13 passed (13)`（exit 0）。
7. 前端全量测试：
   - 命令：`cd frontend && npx vitest run --passWithNoTests` → `Test Files 88 passed (88) / Duration 351.44s`；`vitest_rc=0`（exit 0）。
8. 前端构建：
   - 命令：`cd frontend && $env:VITE_API_BASE='/ocap/api/v1'; npm run build -- --base=/ocap/` → `✓ built in 12.09s`；`build_rc=0`（exit 0）。
9. 未验证项及原因：
   - 后端全量测试套件未在 GROUP_C 运行（画像记录约 1814 tests，耗时较长；已运行受影响 cyber/E2E/契约/编号共 68 个既有测试全部通过），按任务约定由 GROUP_D 执行全量基线对比。
   - MySQL 真实迁移未执行（无部署授权且画像 P8 禁连生产/部署库）；迁移通过 MigrationLoader/Autodetector 与 SQLite 实机验证，MySQL 由 GROUP_E1/E2 部署计划覆盖。

## 按模块评审

### MOD-465 文件夹与元数据版本模型及迁移

**五维评分表**

| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 9/10 | 9/10 | 8/10 | 9/10 | 8/10 |

**CR 问题表**

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| CR-001 | MINOR | `backend/apps/cyber/models.py:18-38` | 根目录同级唯一性不能由 MySQL 唯一索引保证（`parent NULL` 不判等），依赖 `kb_folders` 服务锁；模型注释已声明写路径约束 | OPEN（已接受，ADR-464） |
| CR-002 | MINOR | `backend/apps/cyber/migrations/0008_kb_folders.py` | 反向迁移会丢失已组织归属；部署/回滚计划需标注手动保全 | OPEN（GROUP_E1 计划处理） |

### MOD-468 知识库操作审计接入与展示

**五维评分表**

| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 9/10 | 9/10 | 10/10 | 9/10 | 9/10 |

**CR 问题表**

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| CR-003 | MINOR | `backend/apps/cyber/views.py:183-202` | 资料删除审计在首个事务（`DELETE_PENDING`）写入；若后续文件清理 `OSError` 返回 503，审计仍保留该次逻辑删除记录（state 明确为待清理，语义合理） | OPEN（可接受，A-02） |

### MOD-466 目录与资料整理服务

**五维评分表**

| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 9/10 | 9/10 | 8/10 | 8/10 | 9/10 |

**CR 问题表**

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| CR-004 | MINOR | `backend/apps/cyber/kb_folders.py:193-215` | `folder_tree()` 一次读取全部文件夹并在内存组树（已按模块设计 A-04 接受；当前管理员目录规模小，两次查询 + O(N) 组树） | OPEN（已接受） |
| CR-005 | MINOR | `backend/apps/cyber/kb_folders.py:9,193` | 初稿 `folder_tree` 使用内联 `__import__("Count")` 不利于可维护性，自评审时改为顶部 `from django.db.models import Count` | FIXED |

### MOD-467 管理端目录与资料 API

**五维评分表**

| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 9/10 | 9/10 | 8/10 | 8/10 | 9/10 |

**CR 问题表**

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| CR-006 | MINOR | `backend/apps/cyber/views.py:183-185` | `DELETE /admin/cyber/documents/<id>` 在未提供 `expected_version` 时不校验版本（保持既有调用兼容，A-01）；前端与新测试始终携带版本 | OPEN（兼容权衡，A-01） |
| CR-007 | MINOR | `backend/apps/cyber/views.py:32-40,83-85` | `document_out` 在未预取 `folder` 的资料详情/动作返回时会多 1 次文件夹查询；列表已 `select_related("folder")` 避免 N+1，单条动作影响可忽略 | OPEN（已接受） |

### MOD-469 前端知识库目录管理界面

**五维评分表**

| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 9/10 | 8/10 | 8/10 | 7/10 | 8/10 |

**CR 问题表**

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| CR-008 | MINOR | `frontend/src/admin/Cyber.vue` | 组件同时承载上传/目录树/资料列表与两个对话框，状态较多；已把树扁平化/选项/详情摘要抽为 `cyberAdmin.js` 纯函数，组件保留单一页面职责 | OPEN（已接受） |
| CR-009 | MINOR | `frontend/src/admin/Cyber.vue:openCreateFolder` | 模板显式写 `@click="openCreateFolder()"`/`openCreateFolder(selectedFolder.id)`，避免把点击事件误当 `parentId` 传入 | FIXED（实现时已规避） |

**安全评审要点**：全部新接口 `IsAdmin`；输入均经服务层类型/长度/存在性/循环/版本校验；模板文本插值由 Vue 转义；`record_kb_audit` 仅写名称/id/动作，不含文件内容或凭据；前端无硬编码令牌。**无凭据或个人信息写入代码/报告/证据。**

## 未解决的 CRITICAL

无。

## 遗留 MAJOR

无。

## 缺陷修复

本次为 PHASE_05/06 首次实现，非缺陷回流模式；不适用。

## 现有测试调整

1. `backend/tests/integration/test_cyber_boundaries.py:121`：`replacement = '1' if '/documents/' in route or '/folders/' in route else str(uuid.uuid4())`。
   - 原因：TC-INT-006 从真实前端 `api.js` 解析调用路径并 `resolve`，既有逻辑只把 `/documents/` 模板参数替换为整型 `1`，其余用 UUID；新增 `/admin/cyber/folders/${id}` 与前缀 `/admin/cyber/documents/${id}/rename|move` 中 `folders` 为整型主键，原替换产生非法路径。仅扩大整型替换条件，未删减任何断言，仍验证全部新路由的 HTTP 方法存在性。
2. `frontend/tests/cyber_admin.spec.js`：
   - 第 7 行 API mock 增加 `folders/createFolder/updateFolder/deleteFolder/renameDocument/moveDocument`，`beforeEach` 为 `folders()` 提供 `{folders: [], root_document_count: 1}` 默认返回，并给新动作函数提供 `mockResolvedValue({})`；
   - 第 10 行 `documentRow` 增加 `version: 1, folder_id: null, folder_name: null`（对应 `DocumentOut` 新增字段）；
   - 第 65 行删除断言由 `toHaveBeenCalledWith(3)` 调整为 `toHaveBeenCalledWith(3, { expected_version: 1 })`（符合新增乐观锁数据契约）。
   - 其余 12 条既有测试的断言（页面标题、表格存在、上传字段与无 `source_date`、CASE PDF 校验、编辑保留文件与 `expected_revision`、失败重试、删除确认取消/确认、审计页独立与过滤/详情/分页/时间诊断、菜单不变）全部保留并通过（13/13）。
