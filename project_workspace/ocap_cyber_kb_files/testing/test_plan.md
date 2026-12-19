<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-18T16:59:46+08:00
  <project_name>ocap_cyber_kb_files</project_name>
  <version>1.0.0</version>
  <input_files><file>requirements/requirements_spec.md</file><file>requirements/user_stories.md</file><file>architecture/module_design.md</file><file>development/implementation_plan.md</file><file>development/code_review_report.md</file></input_files>
  <phase>PHASE_07</phase>
  <status>APPROVED</status>
</file_header>

## 测试策略

**被测改动（INCREMENTAL，在既有赛博知识库管理之上）：**
- 后端：`CyberFolder` 树模型 + `CyberDocument.folder/version`（MOD-465，迁移 `0008_kb_folders`）；`apps/cyber/kb_folders.py` 服务层（MOD-466：校验、树形查询、文件夹 CRUD、资料重命名/移动、版本 CAS 与循环/重名/非空校验）；`apps/cyber/views.py` + `urls.py` 新/扩展 API（MOD-467，IFC-473~482）；审计 9 个动作（MOD-468）；RAG 语料缓存签名随 `updated_at` 失效。
- 前端：`shared/api.js` `cyberApi` 新增 6 方法并调整 `remove(id, params)`；`admin/cyberAdmin.js` 纯函数 `flattenFolders/folderOptions/findFolder/detailSummary`；`admin/Cyber.vue` 左侧目录树、标题搜索、上传/编辑所属文件夹、资料重命名/移动/删除、文件夹对话框；`admin/AdminAudit.vue` 追加“详情”列（MOD-469）。
- 既有测试同步调整（非弱化）：`frontend/tests/cyber_admin.spec.js` mock 新增 6 方法、`documentRow` 增 `version/folder_id/folder_name`、删除断言参数带 `{ expected_version: 1 }`；`backend/tests/integration/test_cyber_boundaries.py` 契约路由解析将 `/folders/` 路径的 `${id}` 替换为整型 `1`。

**范围 in scope：** MOD-465~469 的全部新接口契约与错误码（FOLDER_INVALID/FOLDER_NOT_FOUND/FOLDER_NAME_CONFLICT/FOLDER_CYCLE/FOLDER_NOT_EMPTY/VERSION_REQUIRED/REVISION_CONFLICT/DOCUMENT_INVALID/INVALID_QUERY/NOT_FOUND）、文件夹多级嵌套与树计数、文件夹/资料 CRUD 和移动、上传/编辑带 folder_id、资料重命名不改 revision/不建 INGEST job、RAG 检索来源标题更新、列表 `folder_id`/`q` 组合过滤、审计 9 动作与查询权限、既有资料根目录兼容、管理员/非管理员/匿名权限、前端目录与对话框交互、前后端 API 契约。

**范围 out of scope：** 业主端/赛博问答页面改造（本轮 Q8=A 不改 RAG 算法与业主端）；真实 LLM/Embedding/OCR/网络调用（测试中 mock）；MySQL 真实迁移与树莓派运行环境（交付 E1/E2 与人工验证）；浏览器像素级视觉与拖拽交互（未实现拖拽，见用户 Q6=A“可选加拖拽”未纳入本轮必选）。

**环境与命令（画像 P4/P5）：**
- 本地 Windows 开发机：`backend/` 下 `python manage.py test <label> --settings=config.test_settings`（SQLite 内存库，按模型建表不执行迁移 → 迁移一致性另由 GROUP_C 临时脚本验证，真实 MySQL 迁移转人工验证 M-01）。
- 前端：`frontend/` 下 `npx vitest run`（vitest + @vue/test-utils + Element Plus；jsdom 挂载 `document.body`）。
- 判定模式：INCREMENTAL = baseline 模式。每层新写用例 100% 通过 **且** 全量回归相对基线零新增失败 → 进入下一层。
- 基线口径：本专题前项目既有后端全量测试（约 1814 条量级，见 e2e 报告实测计数）与前端 88 文件/测试文件全量；既有已知环境性失败在报告中逐条对照说明，新增失败必须为 0。

## AC 映射

> 级别 U=单元 / I=集成 / E=E2E / F=前端组件/契约；新写=本专题新增用例；现有=既有测试已覆盖（报告说明）。文件路径均相对仓库根。

| AC | 用例 ID | 级别 | 现有/新写 | 位置（文件::类::方法） | 前置 | 动作 | 预期 | 测试数据 |
|---|---|---|---|---|---|---|---|---|
| AC-500-01 | TC-INT-KB-001, TC-E2E-KB-001, TC-FE-KB-003 | I/E/F | 新写 | test_cyber_kb_files.py::CyberKbFilesIntegrationTests::test_tc_int_kb_001…；test_cyber_kb_files_journey.py；cyber_kb_files.spec.js | 管理员令牌 | POST /admin/cyber/folders {name:法律法规} | 201；树根显示“法律法规”，version=1 | 名称带空格 trim |
| AC-500-02 | TC-INT-KB-001, TC-E2E-KB-001 | I/E | 新写 | 同上 | 已存在根文件夹 | POST {name:2026,parent_id:root} | 201；parent_id 正确；子节点在树中 | 三层嵌套 |
| AC-500-03 | TC-UNIT-KB-001, TC-INT-KB-001, TC-FE-KB-003 | U/I/F | 新写 | test_cyber_kb_files_unit.py；frontend spec | — | 空白/超长名称创建；前端空名称提交 | 400 FOLDER_INVALID / 前端提示，不调用 API，结构不变 | “   ”、201 字符、None/int/list |
| AC-500-04 | TC-INT-KB-010, TC-E2E-KB-002 | I/E | 新写 | test_cyber_kb_files.py::test_tc_int_kb_010；journey 002 | 普通用户/匿名 | POST folders、打开管理页路由 | 403/401；不创建文件夹、审计计数不变；管理页路由仅管理员（既有 admin 守卫） | user/admin token |
| AC-501-01 | TC-INT-KB-001, TC-INT-KB-009, TC-E2E-KB-001, TC-FE-KB-001 | I/E/F | 新写 | 同上；frontend spec 树渲染/点击 | 含层级与资料 | GET folders 树；点节点筛选；展开/折叠 | 节点计数正确；按 folder_id 请求；选中后可操作 | 龙头文件夹+子文件夹 |
| AC-501-02 | TC-INT-KB-008, TC-INT-KB-009, TC-FE-KB-001 | I/F | 新写 | 同上；frontend spec 空状态 | 空文件夹 | 查询该文件夹资料 | count=0 / 空结果 results=[]；前端显示“暂无资料”，不报错 | 空文件夹 id |
| AC-501-03 | TC-INT-KB-009, TC-E2E-KB-001, TC-FE-KB-001 | I/E/F | 新写 | 同上 | 升级前既有 CyberDocument（folder=NULL） | 默认根目录筛选/列表 | 旧资料出现在 root；folder_id=None, version=1，字段完整 | 直接创建遗留资料 |
| AC-502-01 | TC-INT-KB-004, TC-E2E-KB-001, TC-FE-KB-005 | I/E/F | 新写 | test_tc_int_kb_004；journey 001；frontend 上传 | 存在法律法规文件夹 | multipart 上传带 folder_id | 202；folder_id/folder_name 正确；kind 保留；source_date=当天 | DOCX 最小合法文件 |
| AC-502-02 | TC-INT-KB-004, TC-FE-KB-005 | I/F | 新写 | 同上 | — | 上传省略/空 folder_id | folder_id=None，出现在 root 筛选 | 同上传 |
| AC-502-03 | TC-UNIT-KB-002, TC-INT-KB-004 | U/I | 新写 | 同上 | — | 上传 folder_id=999999 / "abc" | 404 FOLDER_NOT_FOUND / 400 FOLDER_INVALID；Document 与磁盘文件无残留 | 不存在/非法 folder_id |
| AC-503-01 | TC-INT-KB-002, TC-E2E-KB-001, TC-FE-KB-004 | I/E/F | 新写 | test_tc_int_kb_002；journey 001；frontend 文件夹重命名 | 文件夹含资料与子文件夹 | PATCH folders/<id> {name, expected_version} | 200；名称更新 version+1；子文件夹与资料归属不变；审计 RENAMED | A/A1/资料 |
| AC-503-02 | TC-UNIT-KB-001, TC-INT-KB-002, TC-FE-KB-003 | U/I/F | 新写 | 同上 | 有旧名称 | PATCH 空白名称 / 前端空提交 | 400 FOLDER_INVALID；库内名称不变；前端提示且不发送 | “  ” |
| AC-504-01 | TC-INT-KB-002, TC-E2E-KB-001 | I/E | 新写 | 同上 | 根有 A、B | PATCH A parent_id=B | 200；A 成为 B 子节点且带原有子/资料；version+1 | A/A1/资料与 B |
| AC-504-02 | TC-INT-KB-002, TC-E2E-KB-002 | I/E | 新写 | 同上 | A 含 A1 | PATCH A parent_id=A1 / A 自身 | 400 FOLDER_CYCLE；结构不变 | 三层或两层 |
| AC-504-03 | TC-INT-KB-002, TC-E2E-KB-001, TC-FE-KB-004 | I/E/F | 新写 | 同上 | A1 位于 A 下 | PATCH A1 parent_id=None | 200；parent_id=None；树根出现 A1，不再出现在 A 下 | A1 id |
| AC-505-01 | TC-INT-KB-003, TC-E2E-KB-001, TC-FE-KB-004 | I/E/F | 新写 | test_tc_int_kb_003；journey 001；frontend 删除确认 | 空文件夹 | DELETE folders/<id>?expected_version= | 200 {id,state:DELETED}；记录物理删除；树不再显示 | 临时文件夹 |
| AC-505-02 | TC-INT-KB-003, TC-E2E-KB-001 | I/E | 新写 | 同上 | 文件夹含子文件夹或资料 | DELETE folders/<id>?expected_version= | 409 FOLDER_NOT_EMPTY；子/资料保持；移走后可删 | 子文件夹、资料 |
| AC-505-03 | TC-FE-KB-004 | F | 新写 | cyber_kb_files.spec.js | 点击删除文件夹 | ElMessageBox.confirm 取消 | 不调用 deleteFolder，文件夹保持选中/结构不变 | mock confirm reject |
| AC-506-01 | TC-INT-KB-006, TC-E2E-KB-001, TC-FE-KB-006 | I/E/F | 新写 | test_tc_int_kb_006（RAG title）；journey 001；frontend 重命名 | 文件夹内资料 READY；RAG 缓存启用 | POST documents/<id>/rename | 200；title/version+1；revision/state/folder 不变；无新 CyberJob；rag.search 来源标题变为新标题 | 旧标题资料 + chunk embedding |
| AC-506-02 | TC-INT-KB-006 | I | 新写 | 同上 | 资料存在 | rename title="   " | 400 DOCUMENT_INVALID；标题保持 | 空白 |
| AC-506-03 | TC-INT-KB-006, TC-E2E-KB-002, TC-FE-KB-006 | I/E/F | 新写 | 同上 | 版本已变更 | rename 携带过期 expected_version / 前端错误回显 | 409 REVISION_CONFLICT；不覆盖；前端 [role=alert] 显示冲突提示 | expected_version=1/9 |
| AC-507-01 | TC-INT-KB-005, TC-E2E-KB-001, TC-FE-KB-005 | I/E/F | 新写 | test_tc_int_kb_005；journey 001；frontend 编辑资料 | 资料在法律法规 | PATCH documents/<id> 改标题/分类不带文件 | 202；revision+1/version+1；QUEUED；新建 INGEST job；folder_id 保持；前端可回填/提交 folder_id | expected_revision CAS |
| AC-507-02 | TC-INT-KB-005, TC-E2E-KB-001 | I/E | 新写 | 同上 | 资料在文件夹 | PATCH 带合法新文件 | 202；revision+1/version+1；source_date=当天；QUEUED；文件夹归属保持（E2E 显式同文件夹；INT 覆盖 folder_id 切换/空串根） | DOCX 替换文件 |
| AC-507-03 | TC-INT-KB-004, TC-INT-KB-005 | I | 新写 | test_tc_int_kb_004/005 | — | CASE+非 PDF；过期 expected_revision；不存在目标文件夹 | 400 FILE_INVALID / 409 REVISION_CONFLICT / 404 FOLDER_NOT_FOUND；原资料/归属不变 | 伪 PNG bytes；旧 revision |
| AC-508-01 | TC-INT-KB-008, TC-E2E-KB-001, 既有 cyber_admin.spec 删除用例 | I/E/F | 新写+现有 | test_tc_int_kb_008；journey 001；cyber_admin.spec.js | 资料位于文件夹且可检索 | DELETE documents/<id>?expected_version= | 200 {state:DELETED}；folder=None；version+1；chunks 清空；列表/树筛选隐藏；rag.search 不再返回；带 expected_version 校验 | 含 chunk 资料 |
| AC-508-02 | 既有 cyber_admin.spec.js“deletion requires confirmation and reloads only after confirmation” | F | 现有 | frontend/tests/cyber_admin.spec.js | 点击删除资料 | confirm 取消/确认 | 取消不调 remove；确认调用 remove(id,{expected_version}) | ElMessageBox mock |
| AC-509-01 | TC-INT-KB-007, TC-E2E-KB-001, TC-FE-KB-007 | I/E/F | 新写 | test_tc_int_kb_007；journey 001；frontend 移动到 | 资料位于 A | POST documents/<id>/move {folder_id:B,expected_version} | 200；folder_id/folder_name=B；version+1；title/kind/revision/state 不变；不建 job | A/B 文件夹 |
| AC-509-02 | TC-INT-KB-007, TC-E2E-KB-001, TC-FE-KB-007 | I/E/F | 新写 | 同上 | 资料位于文件夹 | move {folder_id:null} | 200；folder_id=None；root 筛选可见；原文件夹不再含它 | null 目标 |
| AC-509-03 | TC-UNIT-KB-002, TC-INT-KB-007 | U/I | 新写 | 同上 | — | move 目标不存在/缺 folder_id/过期版本 | 404 FOLDER_NOT_FOUND / 400 FOLDER_INVALID / 409 REVISION_CONFLICT；资料仍在原文件夹 | 999999、缺键、旧版本 |
| AC-510-01 | TC-INT-KB-009, TC-E2E-KB-001, TC-E2E-KB-002, TC-FE-KB-002 | I/E/F | 新写 | test_tc_int_kb_009；journey 001/002；frontend 搜索 | 多个文件夹和资料 | GET documents?folder_id=A&q=条例 | 仅返回 A 下标题包含关键字的未删除资料；与 folder AND 组合 | 条例甲/条例乙/根目录条例 |
| AC-510-02 | TC-INT-KB-009, TC-E2E-KB-002, TC-FE-KB-002 | I/E/F | 新写 | 同上 | 关键字无匹配 | 搜索 | results=[] count=0；前端显示“未找到匹配的资料”，目录数据不变；清除搜索恢复列表 | 无匹配关键字 |
| AC-511-01 | TC-INT-KB-010, TC-E2E-KB-002 | I/E | 新写 | test_tc_int_kb_010；journey 002 | 普通用户/匿名 | 全部新写/扩展写接口与审计查询 | 403/401；数据未变；审计计数不变；前端仅管理员可见入口（既有 admin 路由守卫） | user/admin token |
| AC-511-02 | TC-INT-KB-002/003/005/006/007/008, TC-E2E-KB-002, TC-FE-KB-004/006 | I/E/F | 新写 | 各集成用例 stale 断言；journey 002；frontend 冲突提示 | 版本过期 | 文件夹/资料 rename/move/delete 携带旧 expected_version/expected_revision | 409 REVISION_CONFLICT；不覆盖；前端显示冲突消息 | 旧版本号 1/9 |
| AC-511-03 | TC-INT-KB-002, TC-E2E-KB-002 | I/E | 新写 | test_tc_int_kb_002；journey 002 | A 与 A 下 A1 | PATCH A parent_id=A1 | 400 FOLDER_CYCLE；结构不变 | A/A1 |
| AC-512-01 | TC-INT-KB-009, TC-E2E-KB-001, TC-FE-KB-001 | I/E/F | 新写 | test_tc_int_kb_009；journey 001；frontend 根目录 | 既有 CyberDocument 无 folder | 默认加载根目录/全部列表 | 旧资料出现在 root；title/kind/state/revision/version/folder_id 兼容返回 | 遗留资料 |
| AC-512-02 | TC-INT-KB-004/005/006/007/008, TC-E2E-KB-001, 既有 cyber 回归用例 | I/E | 新写+现有 | 集成新用例 + test_cyber_failures/lifecycle/boundaries/provider_config_api；cyber_admin.spec.js | 升级后 | 上传/编辑替换/删除/问答检索/权限回归 | 原有行为、分类过滤、格式大小校验、CAS/CASE 规则保持一致；既有测试全过 | DOCX/PNG/RAG |
| AC-513-01 | TC-INT-KB-011, TC-E2E-KB-001, TC-FE-KB-007 | I/E/F | 新写 | test_tc_int_kb_011；journey 001；frontend AdminAudit 详情列（TC-FE-KB-007） | 管理员执行成功写操作 | 查 /admin/audit-logs 与 AdminAudit 页 | 9 类动作各写一条 AuditLog（actor_type/actor_id/actor_label/occurred_at/action/object_type/object_id/result/detail 含 name/title）；页面“详情”列展示对象名 | 9 动作全覆盖 |
| AC-513-02 | TC-INT-KB-010, TC-E2E-KB-002 | I/E | 新写 | test_tc_int_kb_010；journey 002 | 普通用户/匿名 | GET /admin/audit-logs | 403/401，不泄露记录 | user token |
| 契约（M-TE-010） | TC-INT-KB-012, TC-FE-KB-008 | I/F | 新写 | test_tc_int_kb_012；frontend spec helpers+contract | — | 解析 frontend/src/shared/api.js 新方法与路由并反查 urls.py/Django resolve | 7 条路径/方法与视图动作一致 | 源码静态比对 |

> 注：表内 `TC-FE-KB-007` 为前端 AdminAudit 详情列用例；`TC-FE-KB-008` 为前端 helper+契约用例；前端共 8 个 `it`（TC-FE-KB-001~008）。

## 测试数据需求
- 管理员/普通用户/匿名：`tests/support.py` `ApiTestBase.make_admin/make_user/api/upload/client_for` 生成，SQLite 内存库隔离；`CYBER_PRIVATE_ROOT` 指向临时目录并在 tearDown 清理。
- 文件夹具：`docx_file()`/`docx_bytes()` 构造最小合法 DOCX（`word/document.xml` 含唯一大写事实串），用于解析/检索；伪 PNG bytes 用于 CASE 非 PDF 校验。
- RAG 夹具：`CyberDocument(state=READY, active=True, revision=1)` + `CyberChunk(embedding=struct.pack('<ff',1.,0.), dimension=2, model_fingerprint='test')`；mock `rag_cache_enabled=True`、`providers.fingerprint='test'`、`providers.embed` 返回单位向量，避免真实模型调用。
- 文件夹/资料数据：临时生成于各用例（法律法规/2026/临时/A/A1/B 等），不依赖外部 golden 数据；`[DATA_REQUIRED]`：无。

## 不可测项（自动化不可覆盖 → 转人工验证清单，见 e2e 报告）

| AC / 项 | 原因 |
|---|---|
| 迁移 `0008_kb_folders` 在真实 MySQL 建表/加列/唯一约束 `cyber_folder_sibling_unique` | `config.test_settings` 按模型直建表、不执行迁移（M-TE-047）；GROUP_C 已用临时脚本验证迁移图与 SQLite apply，真实 MySQL 须部署前/后执行 `migrate cyber` 验证 → M-01 |
| 真实浏览器渲染/交互视觉（树缩进、响应式、对话框在移动端宽度、Element Plus 控件实际外观） | 当前无浏览器 E2E 框架；jsdom 覆盖组件逻辑，真实像素/交互转人工 → M-02 |
| 真实并发写入与 `capacity_lock`/`select_for_update` 在 MySQL 下的竞争行为 | SQLite 测试为串行事务；真实并发由服务层锁 + 唯一约束兜底，须在 MySQL 测试环境并发/人工验证 → M-03 |
| 大文件/真实 PDF/OCR/Word 解析后的检索质量与老资料升级后全量展示 | 本轮只做元数据与目录管理，解析/检索沿用既有；自动化 mock providers，真实模型/测试库回填样本人工抽查 → M-04 |
| 前端拖拽移动（用户 Q6=A“可加拖拽”可选项） | 本轮未实现拖拽，仅“移动到”对话框；如需拖拽另立需求 → 不在本轮验收 |

## 故事覆盖核对（每个 Must Have 故事一行，无空行）

| Must Have US | 用例 ID（已执行/映射） | 层 |
|---|---|---|
| US-426 创建知识库文件夹 | TC-UNIT-KB-001, TC-INT-KB-001/010, TC-E2E-KB-001/002, TC-FE-KB-003 | U/I/E/F |
| US-427 按文件夹结构浏览知识库 | TC-INT-KB-001/008/009, TC-E2E-KB-001, TC-FE-KB-001 | I/E/F |
| US-428 上传并归档资料到文件夹 | TC-UNIT-KB-002, TC-INT-KB-004, TC-E2E-KB-001, TC-FE-KB-005 | U/I/E/F |
| US-429 重命名文件夹 | TC-UNIT-KB-001, TC-INT-KB-002, TC-E2E-KB-001, TC-FE-KB-003/004 | U/I/E/F |
| US-430 移动文件夹调整层级 | TC-INT-KB-002, TC-E2E-KB-001/002, TC-FE-KB-004 | I/E/F |
| US-431 删除文件夹 | TC-INT-KB-003, TC-E2E-KB-001, TC-FE-KB-004 | I/E/F |
| US-432 重命名资料 | TC-INT-KB-006, TC-E2E-KB-001/002, TC-FE-KB-006 | I/E/F |
| US-433 修改资料信息与替换原文件 | TC-INT-KB-004/005, TC-E2E-KB-001, TC-FE-KB-005 | I/E/F |
| US-434 删除资料 | TC-INT-KB-008, TC-E2E-KB-001, 既有 cyber_admin.spec.js | I/E/F |
| US-435 移动资料到文件夹 | TC-UNIT-KB-002, TC-INT-KB-007, TC-E2E-KB-001, TC-FE-KB-007 | U/I/E/F |
| US-437 文件结构调整的权限与并发安全 | TC-INT-KB-002/003/005/006/007/008/010, TC-E2E-KB-002, TC-FE-KB-004/006 | I/E/F |
| US-438 升级兼容与既有功能不回归 | TC-INT-KB-004/005/006/007/008/009, TC-E2E-KB-001, 既有 cyber 回归 + 前端全量 | I/E/F |

> Should Have US-436（按文件夹范围与标题查找）：TC-INT-KB-009、TC-E2E-KB-001/002、TC-FE-KB-002；US-439（操作审计）：TC-INT-KB-010/011、TC-E2E-KB-001/002、TC-FE-KB-007。均不纳入 critical path 分母。
