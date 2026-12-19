<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-18T16:59:46+08:00
  <project_name>ocap_cyber_kb_files</project_name>
  <version>1.0.0</version>
  <input_files><file>testing/test_plan.md</file><file>requirements/user_stories.md</file></input_files>
  <phase>PHASE_07</phase>
  <status>APPROVED</status>
</file_header>

## 摘要
- 执行时间：2026-12-18；环境：Windows 本地开发机。
- 后端命令：`python manage.py test tests.unit.test_cyber_kb_files_unit tests.unit.test_cyber_rag_cache --settings=config.test_settings`（SQLite 内存库，按模型建表）。
- 前端命令：`npx vitest run tests/cyber_kb_files.spec.js tests/cyber_admin.spec.js`（vitest + jsdom + Element Plus）。
- 范围：新写后端纯函数单元用例 `backend/tests/unit/test_cyber_kb_files_unit.py`（3）、既有 RAG 语料缓存单元用例 `backend/tests/unit/test_cyber_rag_cache.py`（2）作为相关回归；新写前端组件/契约用例 `frontend/tests/cyber_kb_files.spec.js`（8）与既有 `frontend/tests/cyber_admin.spec.js`（13）回归。
- **metrics：total = pass + fail + skip + blocked + not_testable = 26 + 0 + 0 + 0 + 0 = 26**
  - 分解：后端 5（新写 3 + 既有 2）+ 前端 21（新写 8 + 既有 13）= 26。
- 通过率 = pass/(pass+fail+blocked) = 26/26 = 100%。
- 判定模式：baseline（INCREMENTAL）；阈值：新写用例 100% 通过 + 全量零新增失败。
- **本层门控：PASSED**（26/26 通过，无产品缺陷，进入集成层）。

## 执行输出
```
$ python manage.py test tests.unit.test_cyber_kb_files_unit tests.unit.test_cyber_rag_cache --settings=config.test_settings
Creating test database for alias 'default'...
Found 5 test(s).
System check identified no issues (0 silenced).
.....
----------------------------------------------------------------------
Ran 5 tests in 0.029s

OK
Destroying test database for alias 'default'...
```
<evidence>Ran 5 tests in 0.029s
OK</evidence>

```
$ npx vitest run tests/cyber_kb_files.spec.js tests/cyber_admin.spec.js
 ✓ tests/cyber_kb_files.spec.js (8 tests) 903ms
 ✓ tests/cyber_admin.spec.js (13 tests) 1088ms
 Test Files  2 passed (2)
      Tests  21 passed (21)
```
<evidence>Test Files  2 passed (2)
      Tests  21 passed (21)</evidence>

## 分项结果（按模块）

| TC | AC | 描述 | 结果 | 实际输出（FAIL 时） | 根因分类 |
|---|---|---|---|---|---|
| TC-UNIT-KB-001 | AC-500-03, AC-503-02 | `validate_folder_name`：trim、1–200 字符接受；空白/201 字符/None/int/list → ApiError FOLDER_INVALID 400 | PASS | — | — |
| TC-UNIT-KB-002 | AC-500-02, AC-502-03, AC-509-03 | `parse_folder_id`：None/int/`"7"`/`"root"`（allow_root_token）接受；bool/0/-1/`"0"`/`"abc"`/`""`/1.5 与不允许 root token 时 → FOLDER_INVALID | PASS | — | — |
| TC-UNIT-KB-003 | AC-506-03, AC-509-03, AC-511-02 | `parse_expected_version`：int/`"3"` 接受；None/True/`""`/`"abc"`/1.5/[] → VERSION_REQUIRED 400 | PASS | — | — |
| 既有 `RagCorpusCacheTests::test_reuses_matrix_and_manual_clear_rebuilds` | AC-506-01 相关回归 | RAG 语料矩阵缓存复用与手动清理 | PASS | — | — |
| 既有 `RagCorpusCacheTests::test_new_chunk_invalidates_cache` | AC-512-02 相关回归 | 新 chunk 使缓存失效，保证内容更新可见 | PASS | — | — |
| TC-FE-KB-001 | AC-501-01, AC-501-02, AC-501-03, AC-512-01 | 目录树渲染（法律法规/2026/根目录/全部资料）；默认 `folder_id='root'` 请求；点节点按 folder_id 筛选并显示新建子文件夹/重命名/删除；空文件夹显示“暂无资料” | PASS | — | — |
| TC-FE-KB-002 | AC-510-01, AC-510-02 | 选中文件夹后标题搜索传 `{folder_id,q}`；无匹配显示“未找到匹配的资料”，树保留；清除搜索恢复 folder_id 请求 | PASS | — | — |
| TC-FE-KB-003 | AC-500-01, AC-500-03, AC-503-02 | 新建文件夹对话框：空名称提示“请填写文件夹名称”、不调用 API；选择父文件夹后 `createFolder({name,parent_id})` 并刷新 | PASS | — | — |
| TC-FE-KB-004 | AC-503-01, AC-504-01, AC-504-03, AC-505-01, AC-505-03, AC-511-02 | 文件夹重命名/移动/删除：版本随操作提交；错误 `[role=alert]` 显示服务端冲突消息；ElMessageBox.confirm 取消不删除、确认后 `deleteFolder(5,{expected_version:2})` 并回根目录筛选 | PASS | — | — |
| TC-FE-KB-005 | AC-502-01, AC-502-02, AC-507-01 | 上传表单选择 `folder_id` 进入 FormData；编辑资料回填 folder_id，改为空串表示根目录，`expected_revision` 随表单提交 | PASS | — | — |
| TC-FE-KB-006 | AC-506-01, AC-506-03, AC-511-02 | 资料重命名传 `{title,expected_version}`；冲突时 `[role=alert]` 显示“版本已变化，请刷新后重试”；移动到传 `{folder_id,expected_version}` | PASS | — | — |
| TC-FE-KB-007 | AC-513-01 | 管理审计页（section='logs'）加载审计日志，表头/行包含“详情”列与对象名（法律法规/条例汇编），动作 CYBER_FOLDER_CREATED 可见 | PASS | — | — |
| TC-FE-KB-008 | 契约（M-TE-010） | `flattenFolders/folderOptions/detailSummary` 纯函数；解析 `frontend/src/shared/api.js` 7 条 cyberApi 调用与 `backend/apps/cyber/urls.py` 4 条路由匹配 | PASS | — | — |
| 既有 `cyber_admin.spec.js`（13 tests） | AC-508-02, AC-512-02 回归 | 原有上传/编辑/删除确认/审计页/分页/权限错误等行为（mock 与删除参数已随 IFC-482 同步） | PASS | — | — |

## 与基线对比（baseline 模式）
- 本层新写 11 条（后端 3 + 前端 8）全部通过；相关既有 15 条（后端 2 + 前端 13）全部通过。
- 无新增失败；前端既有用例仅按 GROUP_C 已批准的契约演进同步（mock 增 6 方法、`documentRow` 增 `version/folder_id/folder_name`、删除断言带 expected_version），未弱化断言。
- 测试环境注意：`config.test_settings` 禁用迁移（M-TE-047），单元用例不依赖迁移；RAG 缓存测试在用例后清理缓存（`tearDown` 调 `rag.clear_corpus_cache()`），避免跨用例污染。
- 测试文件冻结核对：`backend/tests/unit/test_cyber_kb_files_unit.py` 最后修改 16:37:33、`frontend/tests/cyber_kb_files.spec.js` 最后修改 16:40:34；本层后端单元运行（16:41:13 之后）与前端定向运行（16:41:13）均晚于修改时间，运行后未再修改测试文件。

## 失败汇总（需路由给开发）
无。

## 缺陷
无（`<defects>` 为空）。
