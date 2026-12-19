<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-18T16:59:46+08:00
  <project_name>ocap_cyber_kb_files</project_name>
  <version>1.0.0</version>
  <input_files><file>testing/test_plan.md</file><file>testing/unit_test_report.md</file></input_files>
  <phase>PHASE_08</phase>
  <status>APPROVED</status>
</file_header>

## 摘要
- 执行时间：2026-12-18；环境：Windows 本地开发机 `backend/`，`--settings=config.test_settings`（SQLite 内存库，按模型建表）；`ApiTestBase` 工厂提供管理员/普通用户令牌与 multipart 上传。
- 后端命令：`python manage.py test tests.integration.test_cyber_kb_files tests.integration.test_cyber_boundaries tests.integration.test_cyber_failures tests.integration.test_cyber_lifecycle tests.integration.test_cyber_provider_config_api tests.integration.test_requirements_numbering --settings=config.test_settings`
- 前端全量命令：`npx vitest run --passWithNoTests`（frontend/，vitest + jsdom；本专题新增 1 spec，并同步既有 cyber_admin.spec.js 契约断言）。
- 范围：新写集成用例 `backend/tests/integration/test_cyber_kb_files.py`（12）覆盖文件夹树/创建/重命名/移动/循环/删除、上传/编辑带 folder_id、资料重命名（含 RAG 缓存来源标题）/移动/删除版本、列表过滤与关键字搜索、遗留资料根目录兼容、权限 403/401、审计 9 动作与查询、前后端 API 契约；既有 5 个相关集成模块（60）回归；前端全量回归与构建契约。
- **metrics：total = pass + fail + skip + blocked + not_testable = 72 + 0 + 0 + 0 + 0 = 72**（后端集成层；前端全量单独列于“与基线对比”，不混入后端 metrics）
- 通过率 = pass/(pass+fail+blocked) = 72/72 = 100%。
- 判定模式：baseline（INCREMENTAL）；阈值：新写用例 100% 通过 + 全量零新增失败。
- **本层门控：PASSED**（72/72 通过；前端全量通过；无产品缺陷，进入 E2E 层）。

## 执行输出
```
$ python manage.py test tests.integration.test_cyber_kb_files tests.integration.test_cyber_boundaries tests.integration.test_cyber_failures tests.integration.test_cyber_lifecycle tests.integration.test_cyber_provider_config_api tests.integration.test_requirements_numbering --settings=config.test_settings
Creating test database for alias 'default'...
Found 72 test(s).
System check identified no issues (0 silenced).
...................Deleted sessions: 1
Deleted pending files: 0
...........Deleted sessions: 0
Deleted pending files: 0
..........................................
----------------------------------------------------------------------
Ran 72 tests in 4.709s

OK
Destroying test database for alias 'default'...
```
<evidence>Ran 72 tests in 4.709s
OK</evidence>

> 修正记录（均为测试写法，非产品缺陷）：
> 1. 首次联跑（新 unit+integration+e2e 17 条）中 TC-INT-KB-011 按列表首项断言“法律法规”，实际 `/admin/audit-logs` 列表首项为后创建的子文件夹“2026”；改为按 `object_id` 查找目标审计记录（不依赖列表排序），重跑通过。
> 2. E2E TC-E2E-KB-001 初版用树数组下标取“法律法规”，SQLite 对中文名按码点排序使“临时”在前；改为按 name 建立映射/集合断言，重跑通过；产品排序行为（按 name,id）不变。
> 3. 前端新增 spec 初版直接用 `.el-tree-node__content` 找未展开的“2026”，Element Plus 树默认折叠；改为先点击展开图标再点节点；契约读取改用 cwd 相对路径（`import.meta.url` 在 jsdom 环境非 file scheme），重跑 8/8 通过。

## 分项结果（按集成边界）

| TC | AC | 描述 | 结果 | 实际输出（FAIL 时） | 根因分类 |
|---|---|---|---|---|---|
| TC-INT-KB-001 | AC-500-01/02/03, AC-501-01 | 创建根/子/孙文件夹（名称 trim）；空白/超长→400 FOLDER_INVALID；父不存在→404；同级重名→409；不同父可同名；树结构与计数正确 | PASS | — | — |
| TC-INT-KB-002 | AC-503-01/02, AC-504-01/02/03, AC-511-02/03 | 重命名（子与资料归属不变，空白拒绝）；移动到 B（含子树/资料）；移入自身/子孙→400 FOLDER_CYCLE；过期版本→409；移到根；目标父同名→409；同时改名+移动成功 | PASS | — | — |
| TC-INT-KB-003 | AC-505-01/02 | 空文件夹删除成功 {id,state:DELETED} 且物理删除；缺版本→400、过期→409、再删→404；含子文件夹或资料→409 FOLDER_NOT_EMPTY；清理后可删 | PASS | — | — |
| TC-INT-KB-004 | AC-502-01/02/03, AC-507-03 | 上传到文件夹（kind/source_date/folder_name/version 正确）；省略 folder_id 为根；不存在 404/非法 400 且 Document 与磁盘文件无残留；CASE+PNG→400 FILE_INVALID | PASS | — | — |
| TC-INT-KB-005 | AC-507-01/02/03 | 编辑不带文件保持 folder 且 revision/version+1、QUEUED、建 INGEST job；替换文件且 folder_id="" 归根、source_date=当天；编辑同时改 folder；过期 revision→409 不覆盖；CASE 非 PDF 与坏目标文件夹拒绝且原资料不变 | PASS | — | — |
| TC-INT-KB-006 | AC-506-01/02/03 | 重命名资料仅改 title/version，revision/state/folder 不变，无新 CyberJob；RAG 缓存启用前后 rag.search 来源标题从“旧标题”变“新标题”；空白→400 DOCUMENT_INVALID；缺版本→400；过期→409；不存在→404 NOT_FOUND | PASS | — | — |
| TC-INT-KB-007 | AC-509-01/02/03, AC-511-02 | 移动到 B（folder_id/folder_name 更新、version+1、revision/title/kind/state 不变、无新 job）；移到根 None；缺 folder_id→400；目标不存在→404；过期→409 且原归属不变 | PASS | — | — |
| TC-INT-KB-008 | AC-508-01, AC-501-02, AC-511-02 | 删除带 expected_version：过期 409；成功 {state:DELETED}、folder=None、version+1、chunks 清空；列表/tree/root 计数隐藏；重复删除 409；兼容旧无版本删除；文件夹随后可删 | PASS | — | — |
| TC-INT-KB-009 | AC-501-01/03, AC-510-01/02, AC-512-01 | folder_id=root、指定文件夹、q 关键字、两者 AND 组合；无匹配 count=0；旧 CyberDocument（folder=NULL,version=1）出现在 root 且字段完整；folder_name/version 返回；非法 folder_id/q→400，未知文件夹→404 | PASS | — | — |
| TC-INT-KB-010 | AC-511-01, AC-513-02, AC-500-04 | 普通用户调用 10 个管理/审计端点全 403；匿名调用 4 个端点全 401；数据未变；AuditLog 计数不变 | PASS | — | — |
| TC-INT-KB-011 | AC-513-01, AC-513-02 | 成功写操作产生 9 类审计动作（folder CREATED/RENAMED/MOVED/DELETED；document UPLOADED/UPDATED/RENAMED/MOVED/DELETED）；actor_type/id/label、occurred_at、result=SUCCESS、object_type、object_id、detail name/title 正确；失败请求不写审计；管理员 /admin/audit-logs 可按 object_type/action 查询 | PASS | — | — |
| TC-INT-KB-012 | 契约 M-TE-010 | 解析 frontend/src/shared/api.js 7 个 cyberApi 方法与路径（folders/createFolder/updateFolder/deleteFolder/renameDocument/moveDocument/remove），`resolve('/api/v1'+route)` 反查 Django 视图类并确认对应动作存在 | PASS | — | — |
| 既有 `test_cyber_boundaries.py` | AC-512-02 回归 | 权限/边界契约（含契约路由解析器已按整型 folders 路由最小调整，见 dev 报告） | PASS | — | — |
| 既有 `test_cyber_failures.py` | AC-512-02 回归 | 上传/CAS/替换/删除/解析失败与 rag.search 行为不回归 | PASS | — | — |
| 既有 `test_cyber_lifecycle.py` | AC-512-02 回归 | 资料状态生命周期 | PASS | — | — |
| 既有 `test_cyber_provider_config_api.py` | AC-512-02 回归 | 供应方配置端点契约 | PASS | — | — |
| 既有 `test_requirements_numbering.py` | 编号回归 | 需求/AC 编号无冲突（本专题未新增编号定义行） | PASS | — | — |

## 与基线对比（baseline 模式）
- 后端集成层 72/72 通过（本专题新写 12 + 既有 60），新增失败 0。
- 前端全量回归（`npx vitest run --passWithNoTests`）：
  - 结果：`Test Files 89 passed (89)` / `Tests 828 passed (828)` / `Duration 1067.16s`（exit 0）。
  - 基线（GROUP_C 时）为 88 文件通过；本专题新增 1 个 spec（8 用例）并将既有 `cyber_admin.spec.js`（13）的 mock/字段/删除版本断言同步到新契约；全量 89 文件 / 828 用例 0 失败。
- 既有前端 `cyber_admin.spec.js`（13）已适应契约演进并通过；新增 `cyber_kb_files.spec.js`（8）覆盖树/搜索/文件夹与资料对话框/上传编辑 folder_id/AdminAudit 详情列/契约。
- 测试文件冻结核对：新写 `backend/tests/integration/test_cyber_kb_files.py` 最后修改 2026-12-18 16:39:15，`frontend/tests/cyber_kb_files.spec.js` 最后修改 16:40:34；后端集成复跑（16:41 后）、前端全量（16:41:50 启动、16:59 完成）均晚于这些修改时间，运行后未再修改测试文件。

## 失败汇总（需路由给开发）
无。

## 缺陷
无（`<defects>` 为空）。
