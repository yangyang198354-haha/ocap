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
  </input_files>
  <phase>PHASE_05</phase>
  <status>APPROVED</status>
</file_header>

## 实现概览

实现 MOD-465~469，按依赖拓扑顺序：MOD-465（模型与迁移）→ MOD-468（核心审计动作登记）→ MOD-466（目录服务）→ MOD-467（管理端 API/路由）→ MOD-469（前端界面与 API 封装）。共改动/新增 13 个产品与既有测试文件（另 1 个 `project_workspace/_kb_inbox.jsonl` 为 SDLC 经验收件箱自动追加，不属产品改动）：后端新增 2 文件、修改 4 文件；前端修改 5 文件；既有测试最小调整 2 文件。无新增第三方依赖，未修改 `rag.py`、`jobs.py`、需求/架构文档，未执行 commit/push/ssh/deploy。

## 改动清单（按拓扑顺序）

| 序号 | MOD | 文件 | 新建/修改 | 依赖前置 | 复杂度 L/M/H | 改动要点 | 状态 |
|---|---|---|---|---|---|---|---|
| 1 | MOD-465 | `backend/apps/cyber/models.py` | 修改 | — | M | 新增 `CyberFolder(name, parent 自关联可空 PROTECT, version, created_at, updated_at)` 与 `UniqueConstraint(parent,name)`；`CyberDocument` 新增 `folder`（可空 PROTECT）与 `version`（默认 1）；既有字段与 `CyberChunk/CyberJob` 不变 | DONE |
| 2 | MOD-465 | `backend/apps/cyber/migrations/0008_kb_folders.py` | 新建 | 1 | M | 手写 scoped 迁移（依赖 `cyber.0007_audit_checkpoint`）：CreateModel `CyberFolder` + AddField `folder`/`version`；无 RunPython，既有资料默认根目录 | DONE |
| 3 | MOD-468 | `backend/apps/core/audit.py` | 修改 | — | L | `AUDIT_ACTIONS` 追加 9 个 `CYBER_*` 动作（文件夹创建/重命名/移动/删除；资料上传/更新/重命名/移动/删除） | DONE |
| 4 | MOD-466/468 | `backend/apps/cyber/kb_folders.py` | 新建 | 1,3 | H | 名称/文件夹 id/版本校验、`require_folder`、同级重名、`is_descendant` 防环、`create/update/delete_folder`（`transaction.atomic` + `capacity_lock` + `select_for_update`）、`folder_tree`、`resolve_folder_ref`、`rename_document`/`move_document`、`record_kb_audit`（`AuditService.record` 同事务写入）、`folder_payload` | DONE |
| 5 | MOD-467 | `backend/apps/cyber/views.py` | 修改 | 1,4 | H | `document_out` 增加 `version`/`folder_id`/`folder_name`；`Documents.get` 支持 `folder_id=root|id`、`q`、排除 `DELETED`、`select_related("folder")`；`post`/`patch` 可选 `folder_id` 并写上传/更新审计；`delete` 可选 `expected_version`、清空 `folder`、`version+1`、写删除审计；新增 `Folders`、`FolderDetail`、`DocumentRename`、`DocumentMove`（均 `IsAdmin`） | DONE |
| 6 | MOD-467 | `backend/apps/cyber/urls.py` | 修改 | 5 | L | 新增 `admin/cyber/folders`、`admin/cyber/folders/<int:folder_id>`、`admin/cyber/documents/<int:document_id>/rename`、`/move`；既有路由顺序与路径不变 | DONE |
| 7 | MOD-469 | `frontend/src/shared/api.js` | 修改 | 6 | M | `cyberApi.remove(id, params)` 支持 `expected_version` 查询参数；新增 `folders/createFolder/updateFolder/deleteFolder/renameDocument/moveDocument` | DONE |
| 8 | MOD-469 | `frontend/src/admin/cyberAdmin.js` | 修改 | — | L | 新增纯函数 `flattenFolders`、`folderOptions`、`findFolder`、`detailSummary` | DONE |
| 9 | MOD-469 | `frontend/src/admin/Cyber.vue` | 修改 | 7,8 | H | 保留上传/编辑表单与既有表格/分页/确认流程；新增左侧文件结构（根目录/全部资料 + `el-tree` + 文件夹操作）、上传/编辑所属文件夹、标题搜索、资料重命名/移动到/删除（携带 `expected_version`）与文件夹/资料对话框；默认根目录视图，`generation` 竞态保护 | DONE |
| 10 | MOD-469 | `frontend/src/admin/cyberAdmin.css` | 修改 | 9 | L | 新增目录/文档分栏、树节点计数、搜索栏、对话框表单与响应式样式 | DONE |
| 11 | MOD-468 | `frontend/src/admin/AdminAudit.vue` | 修改 | 8 | L | 表格末尾追加第 7 列“详情”，使用 `detailSummary(row.detail)` 展示对象名称/摘要；原 6 列顺序与映射不变 | DONE |
| 12 | 回归适配 | `backend/tests/integration/test_cyber_boundaries.py` | 修改 | 6 | L | 第 121 行契约解析器：`replacement = '1' if '/documents/' in route or '/folders/' in route else str(uuid.uuid4())`（新增文件夹端点使用整型 id） | DONE |
| 13 | 回归适配 | `frontend/tests/cyber_admin.spec.js` | 修改 | 7,9 | L | mock 增加 6 个文件夹/资料动作函数；`documentRow` 补 `version:1, folder_id:null, folder_name:null`；删除断言改为 `toHaveBeenCalledWith(3, { expected_version: 1 })`；其余既有断言不变 | DONE |

## 需求追溯

| US | AC | 实现位置（文件:函数/组件，含调用方客户端） | 状态 | 说明 |
|---|---|---|---|---|
| US-426 | AC-426-01 | `frontend/src/admin/Cyber.vue:openCreateFolder/submitFolderDialog`（新建文件夹对话框）→ `shared/api.js:createFolder` → `views.py:Folders.post` → `kb_folders.py:create_folder`；树刷新 `loadFolders` | DONE | 根目录默认 `parent_id=null`，创建后展示在 `el-tree` 根数组 |
| US-426 | AC-426-02 | `Cyber.vue:openCreateFolder(selectedFolder.id)/openCreateFolder()` + 对话框“所属位置”下拉（`folderDialogOptions`）→ `kb_folders.create_folder(parent_id)` | DONE | 多级嵌套由邻接表与树组装支持 |
| US-426 | AC-426-03 | `Cyber.vue:submitFolderDialog` 空名称提示 + `kb_folders.validate_folder_name`（`FOLDER_INVALID` 400） | DONE | 前端校验 + 后端兜底，失败不写库、不发 MB 请求成功 |
| US-426 | AC-426-04 | `views.py:Folders`（`IsAdmin`）+ 既有管理员路由/菜单（`router/index.js:82`、`menus.js:101`）；`Cyber.vue` 仅管理员页面渲染 | DONE | 非管理员接口 403（`core/permissions.py:19-25`），前端页面不可达 |
| US-427 | AC-427-01 | `Cyber.vue` 文件结构面板（`el-tree` 展开/折叠、节点点击 `selectFolderNode`）+ 默认 `folderSelection='root'` 调 `documents?folder_id=root`；`views.py:Documents.get` + `kb_folders.folder_tree` | DONE | 子文件夹在树中展开查看，资料由表格按选中文件夹过滤展示 |
| US-427 | AC-427-02 | `Cyber.vue:emptyText`（无搜索时“暂无资料，请先上传文件”）、`el-table :empty-text`；`load()` 空结果不报错 | DONE | 空文件夹 `document_count=0`，列表返回空结果 |
| US-427 | AC-427-03 | `migrations/0008_kb_folders.py`（`folder` 可空无数据迁移）→ `GET documents?folder_id=root`（`folder__isnull=True`）→ `Cyber.vue` 默认根目录视图 | DONE | 既有资料自动显示在根目录/未分类 |
| US-428 | AC-428-01 | `Cyber.vue` 上传表单 `aria-label="所属文件夹"`（`folderSelectOptions`，默认根目录）→ `save()` 追加 `folder_id` → `views.py:Documents.post` → `CyberDocument.objects.create(folder=folder)`；保留 `kind/ source_date=timezone.localdate()` | DONE | 上传成功资料归属所选文件夹，分类与上传当天日期不变 |
| US-428 | AC-428-02 | `Cyber.vue:folderIdForm` 默认 `''` → `FormData folder_id=''` → `kb_folders.resolve_folder_ref('')=None` → `folder=None` | DONE | 未选择文件夹默认根目录 |
| US-428 | AC-428-03 | `kb_folders.resolve_folder_ref`/`require_folder`（`FOLDER_INVALID`/`FOLDER_NOT_FOUND`）在 `save_upload` 前及事务内复查；`Documents.post` 异常清理已保存文件 | DONE | 非法/已删目标 400/404，无资料残留 |
| US-429 | AC-429-01 | `Cyber.vue:openRenameFolder/submitFolderDialog(rename)` → `api.updateFolder(id,{expected_version,name})` → `views.py:FolderDetail.patch` → `kb_folders.update_folder`（仅改 name/version/updated_at） | DONE | 子文件夹与资料归属不变（只更新文件夹行名称） |
| US-429 | AC-429-02 | `Cyber.vue:submitFolderDialog` 空白拦截 + `kb_folders.validate_folder_name`（`FOLDER_INVALID`） | DONE | 失败不改名、目录树保持原名 |
| US-430 | AC-430-01 | `Cyber.vue:openMoveFolder/submitFolderDialog(move)`（目标位置下拉）→ `kb_folders.update_folder(parent_id=...)` | DONE | 更新 `parent_id`；子树/资料随父级在树中展示于新层级 |
| US-430 | AC-430-02 | `kb_folders.update_folder`：`target_parent_id == folder.pk` 或 `is_descendant` → `FOLDER_CYCLE` 400（消息“不能移动到自身或其子文件夹”）；前端 `Cyber.vue` 过滤自身并展示 `reason.message` | DONE | 结构保持不变 |
| US-430 | AC-430-03 | `kb_folders.update_folder(parent_id=None)` + `FolderDetail.patch` 支持 `parent_id:null`；前端下拉“根目录”值为 `''`→`null` | DONE | 移到根目录后 `parent_id=null` |
| US-431 | AC-431-01 | `Cyber.vue:removeFolder`（`ElMessageBox.confirm` 后 `api.deleteFolder(id,{expected_version})`）→ `views.py:FolderDetail.delete` → `kb_folders.delete_folder` | DONE | 空文件夹物理删除 200，`loadAll()` 刷新树移除 |
| US-431 | AC-431-02 | `kb_folders.delete_folder` 检查 `children.exists() or documents.exists()` → `FOLDER_NOT_EMPTY` 409（“文件夹非空，请先移走或删除其中内容”）；`ProtectedError` 兜底 | DONE | 非空拒绝且不改数据 |
| US-431 | AC-431-03 | `Cyber.vue:removeFolder` 中 `await ElMessageBox.confirm(...)` 被取消时直接返回（catch 不调用 API） | DONE | 取消不删除 |
| US-432 | AC-432-01 | `Cyber.vue:openRenameDocument/submitDocumentDialog(rename)` → `api.renameDocument(id,{title,expected_version})` → `views.py:DocumentRename.post` → `kb_folders.rename_document`（仅 title/version/updated_at，不排队）；RAG 语料缓存签名含 `updated_at`（`rag.py:77-83,104,280`） | DONE | 列表/目录与后续检索来源读取新标题；真实检索用例由 GROUP_D 覆盖 |
| US-432 | AC-432-02 | `Cyber.vue` 空白拦截 + `kb_folders._validate_document_title`（`DOCUMENT_INVALID` 400） | DONE | 标题保持原值 |
| US-432 | AC-432-03 | `kb_folders.rename_document`：`document.version != expected_version` 或 `state=="DELETED"` → `REVISION_CONFLICT` 409；前端对话框展示 `reason.message` | DONE | 不覆盖，不写入 |
| US-433 | AC-433-01 | `Cyber.vue:edit/save`（编辑表单回填 `folder_id`，未选保留）、`views.py:Documents.patch`（未传 `folder_id` 保持 `row.folder_id`，仍 `revision+1`/`version+1`/`state=QUEUED`/建 `INGEST` 任务） | DONE | 与既有 `test_cyber_journeys` 替换/重新排队行为一致 |
| US-433 | AC-433-02 | `views.py:Documents.patch`：`"file" in request.FILES` 时 `source_date=timezone.localdate()`、`revision+1`、`version+1`、`state=QUEUED`；未传 `folder_id` 保留归属 | DONE | 替换文件行为保持 |
| US-433 | AC-433-03 | `views.py:Documents.patch` 既有 `CASE` PDF 校验（`FILE_INVALID`）与 `expected_revision` CAS（`REVISION_CONFLICT`）；`folder_id` 非法 `FOLDER_INVALID`/`FOLDER_NOT_FOUND` 在保存文件前校验 | DONE | 失败不改资料与归属 |
| US-434 | AC-434-01 | `Cyber.vue:remove` 确认后 `api.remove(id,{expected_version})` → `views.py:Documents.delete`（`state=DELETE_PENDING`→`DELETED`、`folder=None`、删除 chunks）；`Documents.get` 列表 `.exclude(state="DELETED")`；`rag.py` 既有只检索 `active/READY`；`kb_folders.folder_tree` 计数排除 `DELETED` | DONE | 删除后不显示于文件夹/列表，且不再用于问答（既有逻辑） |
| US-434 | AC-434-02 | `Cyber.vue:remove` 的 `ElMessageBox.confirm` 取消分支直接返回不调用 API | DONE | 取消不提交 |
| US-435 | AC-435-01 | `Cyber.vue:openMoveDocument/submitDocumentDialog(move)` → `api.moveDocument(id,{folder_id,expected_version})` → `views.py:DocumentMove.post` → `kb_folders.move_document`（仅 `folder`/`version`/`updated_at`） | DONE | `revision`/标题/分类/解析状态不变（元数据 `version` 按 ADR-466 递增；界面“版本”显示 `revision` 不变） |
| US-435 | AC-435-02 | `Cyber.vue` 移动目标下拉根目录 `''`→`null`；`kb_folders.move_document(None)`；`views.py:Documents.get?folder_id=root` | DONE | 移至根目录，原文件夹不再包含 |
| US-435 | AC-435-03 | `kb_folders.move_document` 先校验目标 `require_folder`（`FOLDER_NOT_FOUND` 404）/`parse_folder_id`（`FOLDER_INVALID` 400），失败不改 `document` | DONE | 原归属保持不变 |
| US-437 | AC-437-01 | `views.py:Folders/FolderDetail/DocumentRename/DocumentMove/Documents` 均 `permission_classes=[IsAdmin]`；`core/permissions.py:19-25` 普通用户 403、未登录 401；前端路由/菜单仅管理员（`router/index.js:82`、`menus.js:101`） | DONE | 自验证脚本覆盖 6 个写接口非管理员 403 与匿名 401 |
| US-437 | AC-437-02 | 文件夹 `version`/资料 `version` 乐观锁：`kb_folders.update_folder/delete_folder/rename_document/move_document` 与 `views.py:Documents.delete`（可选 `expected_version`）；前端所有重命名/移动/删除均传 `expected_version` | DONE | 过期版本返回 409 `REVISION_CONFLICT`，不覆盖；既有资料编辑仍用 `expected_revision` |
| US-437 | AC-437-03 | `kb_folders.update_folder` 的 `is_descendant` 防环检查 → `FOLDER_CYCLE` 400 | DONE | 结构不变（同时覆盖 AC-430-02） |
| US-438 | AC-438-01 | `migrations/0008_kb_folders.py`（可空 `folder`、`version` 默认值）；`views.py:Documents.get` 新增字段为超集；`Cyber.vue` 默认根目录视图；既有字段 `title/kind/source_date/state` 不变 | DONE | 旧资料零迁移出现在根目录且显示字段一致 |
| US-438 | AC-438-02 | 既有 `Documents.post/patch/delete`、`rag.py`、`jobs.py` 未改语义；`rag.py` 的 `kind` 过滤未动；既有测试 `test_cyber_journeys`/`test_cyber_failures`/`test_cyber_lifecycle` 等回归通过 | DONE | 回归见自验证结果；全量后端由 GROUP_D 执行 |
| US-436 | AC-436-01 | `Cyber.vue` 搜索表单（`aria-label="搜索标题"`）→ `load()` 同时传 `folder_id` 与 `q` → `views.py:Documents.get` 过滤 `title__icontains` 与文件夹 AND | DONE | Should Have；后端/前端已实现，测试由 GROUP_D 覆盖 |
| US-436 | AC-436-02 | `Cyber.vue:emptyText` 在 `appliedKeyword` 非空时显示“未找到匹配的资料”；不清空目录树/列表数据 | DONE | Should Have |
| US-439 | AC-439-01 | 9 个写动作均经 `kb_folders.record_kb_audit` 同事务写 `AuditLog`（`core/audit.py:66-82` 与新增白名单动作）；`AdminAudit.vue` 追加“详情”列展示 `detailSummary`（对象名称） | DONE | Should Have；自验证覆盖 9 类动作均有记录与管理员查询 |
| US-439 | AC-439-02 | 复用 `GET /api/v1/admin/audit-logs`（`core/views.py:26-41`，`IsAdmin`）；自验证非管理员 403、匿名 401 | DONE | Should Have；不泄露记录 |

## 迁移

- 文件：`backend/apps/cyber/migrations/0008_kb_folders.py`（新建，手写 scoped；依赖 `('cyber', '0007_audit_checkpoint')`）。
- 内容摘要：`CreateModel CyberFolder`（`id` BigAutoField、`name` CharField(200)、`parent` FK self nullable PROTECT、`version` PositiveIntegerField(default=1)、`created_at`/`updated_at`、`UniqueConstraint(("parent","name"), name="cyber_folder_sibling_unique")`）；`AddField CyberDocument.folder`（FK `cyber.cyberfolder` nullable PROTECT，`related_name="documents"`）；`AddField CyberDocument.version`（PositiveIntegerField(default=1)）。无 `RunPython`，既有资料迁移后 `folder=NULL`（根目录）、`version=1`。
- 是否可逆：可逆（反序 RemoveField/DeleteModel）；反向会丢失已组织归属（部署计划标注 `[MANUAL_ROLLBACK_REQUIRED]`）。
- 一致性验证：`makemigrations --check --dry-run cyber --settings=config.test_settings` 因测试设置 `MIGRATION_MODULES` 禁用迁移而不可用（报错 `migrations have been disabled`）；改用独立临时脚本（设置 `settings.MIGRATION_MODULES={}`）：`MigrationLoader` 图含 `cyber.0008_kb_folders`（13 步依赖链）、`MigrationAutodetector` 对 `cyber` 输出 `PENDING_CYBER_CHANGES {}`、SQLite 从零 `migrate` 成功创建 `cyber_cyberfolder` 与 `cyber_cyberdocument.{folder_id,version}` 列。

## 架构偏差

| 偏差 | 原 ADR/IFC | 原因 | 影响 |
|---|---|---|---|
| `[DEVIATION: IFC-483]` 服务写函数额外接收 keyword-only `admin: AdminAccount` 参数（`create_folder/update_folder/delete_folder/rename_document/move_document`） | IFC-483 签名与 IFC-484 同事务审计 | 审计需要真实操作人（`AuditActor(type="ADMIN", id, label)`），同事务写入要求服务层持有 actor | 仅内部接口签名扩展；`views.py` 调用处均传 `request.user`；`kb_folders.py` 首部已加 `[DEVIATION]` 注释；不改变 HTTP 契约/AC |
| `is_descendant(folder_id, candidate_parent_id: int \| None)` 接受 `None` | IFC-483 写 `candidate_parent_id: int` | 调用方需要兼容根目录 `parent_id=None` | 实现细节，语义不变 |

## 开放问题

- `[ASSUMPTION]` A-01：资料 `DELETE` 的 `expected_version` 为可选查询参数（未提供时保持既有调用兼容）；前端始终携带。若 GROUP_D/产品要求强制必填，需同步更新既有删除测试并调整 IFC-482。
- `[ASSUMPTION]` A-02：资料软删除成功路径在同一事务中清空 `folder`；`DELETE_PENDING`（文件清理失败）保留 `folder` 以便重试删除，并阻塞文件夹删除。
- `[ASSUMPTION]` A-03：文件夹/资料写操作的具体中文错误提示文案按模块设计的错误码语义确定（如“文件夹名称须为1–200个非空字符”“版本已变化，请刷新后重试”），仅前端展示与后端 message 约定，AC 只要求“提示”。
- `[ASSUMPTION]` A-04：`Cyber.vue` 目录树使用全局注册的 Element Plus `el-tree` 与 `el-dialog`（`main.js:3,27` 已全量注册），未新增依赖。
- `[ASSUMPTION]` A-05：`GET /admin/cyber/documents` 默认不再返回 `state="DELETED"` 资料（满足 AC-434-01/US-434），列表详情 `GET /admin/cyber/documents/<id>` 仍保留既有“按 id 可见”的行为。
- 无未解决的 stub / TODO。
