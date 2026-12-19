<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-18T16:16:28.6181928+08:00</timestamp>
  <project_name>ocap_cyber_kb_files</project_name>
  <version>1.0.0</version>
  <input_files>
    <file>requirements/requirements_spec.md</file>
    <file>requirements/user_stories.md</file>
    <file>backend/apps/cyber/models.py</file>
    <file>backend/apps/cyber/views.py</file>
    <file>backend/apps/cyber/urls.py</file>
    <file>backend/apps/cyber/jobs.py</file>
    <file>backend/apps/cyber/rag.py</file>
    <file>backend/apps/core/audit.py</file>
    <file>backend/apps/core/views.py</file>
    <file>frontend/src/admin/Cyber.vue</file>
    <file>frontend/src/admin/cyberAdmin.js</file>
    <file>frontend/src/shared/api.js</file>
    <file>frontend/src/admin/AdminAudit.vue</file>
  </input_files>
  <phase>PHASE_03</phase>
  <status>APPROVED</status>
</file_header>

## 架构概览

本专题为 INCREMENTAL（`ocap_cyber_kb_files`），基线是已部署的 ocap 知识库管理：Django + DRF 后端（`backend/apps/cyber/`）提供管理员资料接口 `GET/POST /api/v1/admin/cyber/documents` 与 `PATCH/DELETE /api/v1/admin/cyber/documents/<id>`（`backend/apps/cyber/urls.py:9-10`、`backend/apps/cyber/views.py:66-166`），Vue 3 + Element Plus 前端在 `/admin/cyber/knowledge` 以“上传/编辑表单 + 平铺资料表格 + 分页”展示（`frontend/src/admin/Cyber.vue:9-36`、`frontend/src/router/index.js:82`、`frontend/src/layout/menus.js:99-103`）。本次只做增量：新增文件夹（文件结构）模型与目录管理 API，资料支持归属/移动到文件夹、独立重命名，前端在现有知识库管理页增加目录树与按文件夹/标题查找；保留现有上传、编辑/替换、删除、解析索引与问答检索语义（REQ-NFUNC-104、Q6/Q9）。

关键质量属性（来自已批准需求）：

- 权限：全部目录与资料管理接口沿用 `IsAdmin`（`backend/apps/core/permissions.py:19-25`；基线 `views.py:66-67`），非管理员写接口 403（REQ-NFUNC-101）。
- 结构完整性：多级嵌套任意深度、同级文件夹不允许同名、移动防循环、仅空文件夹可删、版本冲突拒绝且不产生部分成功/孤儿（REQ-FUNC-449/451/452/453/458、REQ-NFUNC-102；Q1/Q2/Q3/Q10）。
- 既有兼容：升级后既有资料自动位于根目录/未分类，无需数据迁移步骤即可见、可编辑/删除/检索（REQ-NFUNC-103）；上传/编辑/删除/解析/问答行为与 `kind` 检索过滤不回归（REQ-NFUNC-104）。
- 可追溯：文件夹与资料管理写操作写审计日志，仅管理员可查（REQ-NFUNC-105；Q8=A）。
- 可查找：目录层次浏览 + 文件夹范围内按标题关键字查找（REQ-FUNC-450/459；Q7=B）。

质量属性可度量口径：写操作在非法输入、目标不存在、版本冲突、循环、非空删除时返回 4xx 且数据库无部分变更；既有测试基线零新增失败（画像 P5 `gate_mode=baseline`）。

## 部署视图

仅画像 P7 中存在的测试环境（无生产环境）：

| 组件 | 运行单元 | 环境 | 本专题变更 |
|---|---|---|---|
| Web 后端 | systemd `ocap-backend`（gunicorn `127.0.0.1:9000`） | 测试（内网）树莓派 `192.168.31.51` | 新增/扩展 `/api/v1/admin/cyber/...` 接口与 `kb_folders` 服务、`0008` 迁移；需重新构建后重启 |
| Web 前端 | SPA 静态产物，经 nginx `8090` 的 `/ocap/` 前缀提供（外网经 frp 复用同一入口） | 同上 | 重新构建 `frontend/dist`（`npm run build -- --base=/ocap/`，`VITE_API_BASE=/ocap/api/v1`）并替换静态产物 |
| 数据库 | MySQL `192.168.31.98:3306` 独立库 `ocap` | 同上 | 新增表 `cyber_cyberfolder`；`cyber_cyberdocument` 新增 `folder_id`、`version` 列与约束；执行 `manage.py migrate` |
| 赛博后台 worker | systemd `ocap-cyber-worker` | 同上 | 不新增任务类型、不改 `INGEST/QUESTION/RISK` 行为；模型新增字段均为向后兼容列，迁移完成后可随部署一并重启以统一进程版本（非必须） |

无新增监听端口、无新增外部服务、无容器化（画像 P8）。部署授权属于 GROUP_E2，必须用户当轮明确授权后执行；本设计不构成部署授权。

## ADR

### ADR-464：目录结构采用邻接表自关联 + 资料可空外键
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-449（创建文件夹并指定所属位置）、REQ-FUNC-450（层级浏览）、REQ-FUNC-452（移动调整层级）、REQ-FUNC-454/458（资料归属/移动到文件夹或根目录）、REQ-NFUNC-102/103；用户 Q1=A（多级嵌套）、Q2=A（同级不允许同名）。基线 `CyberDocument`（`backend/apps/cyber/models.py:18-28`）没有任何目录字段，既有资料必须升级后直接显示在根目录/未分类且无需人工迁移。
- Options:
  - A 邻接表：新增 `CyberFolder(name, parent=self FK nullable, version, created_at, updated_at)`，`CyberDocument.folder` 为可空外键（`null=True` 即根目录/未分类）。多级嵌套天然支持；现有资料列默认 `NULL` 即可满足 REQ-NFUNC-103；移动只改一行 `parent_id`；循环检测沿父链上溯即可。同级同名：非根层可用 `UniqueConstraint(fields=["parent", "name"])`，但根目录 `parent=NULL` 在 MySQL/SQLite 中不被唯一索引判等，且 MySQL 不支持 Django 条件唯一约束（`UniqueConstraint(condition=...)` 需要 PostgreSQL/SQLite 部分索引），故配合服务层在 `capacity_lock()`（复用 `backend/apps/cyber/jobs.py:192-193` 的单行行锁）串行事务中校验全部层级重名。
  - B 物化路径/闭包表（每节点存 `path` 或闭包表存祖先对）：子树查询与后代判定更快，但每次重命名/移动需批量改写子树路径或关闭表行；知识库目录为管理员手工维护的小规模集合（[ESTIMATE] 百级文件夹），收益不足以抵消写入复杂度与迁移面。
  - C 真正的根节点哨兵行（所有文件夹/资料都必须挂在隐藏根节点下，`parent` 非空）：同级唯一约束可完全交给数据库；但既有资料需数据迁移指向根节点、根节点需防止被删除/重命名/移动，且前端/接口要持续屏蔽哨兵，改变现有资料“无文件夹”的语义。
- Decision: 选择 A。`CyberFolder.parent` 使用 `ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")`；`CyberDocument.folder` 使用 `ForeignKey(CyberFolder, null=True, blank=True, on_delete=models.PROTECT, related_name="documents")`；文件夹同级重名与循环检测统一在服务层（IFC-483）的 `transaction.atomic()` + `capacity_lock()` 内完成，`PROTECT` 作为防孤儿/防误删的数据库兜底；`CyberFolder` 增加 `UniqueConstraint(fields=["parent", "name"], name="cyber_folder_sibling_unique")` 作为非根同名的数据库兜底层，根目录同名由服务层保证。所有写路径只经服务层，前端/接口不直接 ORM 写文件夹。
- Consequences:
  - 正向：既有资料零迁移即位于根目录；新增字段可空不破坏旧行与旧代码读取；移动/重命名只更新单行；无循环引用数据结构的批量维护成本。
  - 负向：树构建需一次读取全部文件夹内存组装（管理员目录规模小，可接受）；根目录同级同名依赖 `capacity_lock()` 串行化，绕过服务层的直接 ORM 写入不会被根目录唯一性保护（本仓库无此类写入入口，模型层文档标注该约定）；深层级路径查询为 O(depth)，无无限层级上限但受管理员操作边界约束；`capacity_lock()` 与入库任务受理/领取共用同一行锁，目录写操作（极低频）会与入库受理短暂串行（[ESTIMATE] 毫秒级）。

### ADR-465：文件夹仅允许空文件夹物理删除
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-453（确认后删除文件夹，默认仅空文件夹可删，非空拒绝并提示先移走或删除内容）、REQ-FUNC-457（资料删除后不再显示）、REQ-NFUNC-102（失败不产生部分成功/孤儿）；用户 Q3=A。US-431 AC 要求非空（含资料或子文件夹）拒绝且内容保持不变；需求“超出范围”明确不含回收站/恢复。
- Options:
  - A 物理删除 + 仅空可删：检查无子文件夹且无资料后 `DELETE` 文件夹行；`PROTECT` 外键防并发竞态下产生孤儿；无可回收站/历史表。
  - B 软删除文件夹：新增 `deleted_at/state` 字段，删除仅打标记；所有目录树、重名校验、父级解析都要过滤已删行，且同级同名与新同名文件夹需额外处理“墓碑名”，与“超出范围不含回收站/恢复”不匹配。
  - C 级联删除（资料一并删除或移走）：直接违背 Q3=A 与 REQ-FUNC-453 的默认策略。
- Decision: 选择 A。删除前在服务层事务内检查 `children.exists()` 与 `documents.exists()`，任一为真返回 `FOLDER_NOT_EMPTY`（409）并保持原状；通过后物理删除（`ProtectedError` 作为兜底映射为 `FOLDER_NOT_EMPTY`）；成功写 `CYBER_FOLDER_DELETED` 审计（含名称与父级）。资料软删除（`CyberDocument` 的 `DELETE_PENDING → DELETED`）时同时把 `folder` 置空，使已删除资料不占用/阻塞文件夹（REQ-FUNC-457 AC “不再显示在所在文件夹与资料列表中”），文件夹 `documents` 计数与列表口径统一为“未删除资料”。
- Consequences:
  - 正向：目录语义简单，无墓碑与过滤遗漏风险；同级名称在删除后可立即复用；失败路径无副作用；审计表保留删除历史可查。
  - 负向：物理删除不可恢复（与需求“不含回收站/恢复”一致）；删除后原文件夹 id 永久消失，客户端持有旧 id 的操作按 `FOLDER_NOT_FOUND` 处理；删除资料时解除归属为额外写入，需保证与软删除同事务提交。

### ADR-466：内容修订 `revision` 与元数据版本 `version` 分离，重命名不触发重新解析
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-455（重命名资料只改显示标题，后续问答来源显示新标题）、REQ-FUNC-456（保留现有修改/替换与版本冲突校验）、REQ-FUNC-458（移动只改归属）、REQ-NFUNC-104、AC-506-03/AC-511-02（过期版本冲突）；用户 Q4=A（仅改显示标题，不触发重新解析）。现有约束：`PATCH /admin/cyber/documents/<id>` 以 `expected_revision` 做 CAS 并使 `revision += 1` 同时入队 `INGEST` 重新解析（`backend/apps/cyber/views.py:118-141`）；RAG 检索只使用 `CyberChunk.revision == CyberDocument.revision` 的切片（`backend/apps/cyber/rag.py:170`；发布逻辑 `backend/apps/cyber/jobs.py:36-46`）；RAG 进程内语料缓存签名包含资料数量、最大 `revision` 与最大 `updated_at`（`backend/apps/cyber/rag.py:77-83`），来源标题读取 `document.title`（`rag.py:104`、`rag.py:280`）。因此重命名若递增 `revision` 而不重解析，会立刻使该资料从检索中失效，违背 Q4 与 REQ-NFUNC-104。
- Options:
  - A 复用现有 `PATCH` 完成重命名：会触发 `revision+1` 与重新排队解析，违背 Q4=A，且重命名成本变成重新嵌入。
  - B 拆分两个版本：`revision` 保持为内容/索引修订号（仅上传初始与现有 `PATCH` 编辑/替换时变更）；新增 `CyberDocument.version` 作为元数据/管理操作乐观锁版本，在编辑、重命名、移动、删除任一管理写操作时 `+1`；文件夹同样使用 `version` 字段。重命名/移动只改元数据列 + `version` + `updated_at`，不动 `revision/state/active/chunks`、不入队任务。
  - C 以 `updated_at` 时间戳作为乐观锁令牌（不新增列）：需依赖序列化格式与数据库时间精度，弱类型且难在并发/测试中断言，冲突边界不如整型清晰。
- Decision: 选择 B。`CyberDocument.version` 默认 1（既有资料迁移后即 1，上传新资料初始 1）；`CyberDocument.revision` 语义完全不变。重命名仅更新 `title`、`version += 1`、`updated_at`；移动仅更新 `folder`、`version += 1`、`updated_at`；两者返回更新后的 DocumentOut。`updated_at` 变化会使 RAG 语料缓存签名失效（`rag.py:77-83`），下一次检索重建语料并读取新标题，从而实现“后续问答来源显示新标题”而无需重解析（AC-506-01）。现有 `PATCH` 仍以 `expected_revision` 做 CAS，同时将 `version += 1`；重命名/移动/删除的冲突校验使用客户端提交的 `expected_version`，不匹配或资料已 `DELETED` 返回 409 `REVISION_CONFLICT`。
- Consequences:
  - 正向：满足 Q4=A（零重嵌入成本、不改变解析状态/版本号）；内容修订与元数据并发控制职责清晰；RAG 检索与既有问答零改动（符合 Q9）；重命名后标题即刻生效于来源展示。
  - 负向：API 同时存在 `revision`（内容修订）与 `version`（元数据版本）两个整型，前端与测试须区分使用场景（编辑表单用 `expected_revision`，重命名/移动/删除用 `expected_version`）；需新增一列并确保所有管理写路径（现有 `PATCH`、删除、新建文件夹）同步递增/初始化 `version`，漏递增会导致冲突检测延迟。

### ADR-467：管理端 API 形态 = 目录资源端点 + 既有资料接口扩展 + 独立重命名/移动动作端点
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-449~459、REQ-NFUNC-101/102；Q5=A（单条移动）、Q7=B（目录浏览 + 标题关键字搜索）；基线既有端点路径与字段被现有测试/E2E 使用（`backend/apps/cyber/urls.py:9-10`；`backend/tests/e2e/test_cyber_journeys.py:72,114,177,183`），前端封装集中在 `frontend/src/shared/api.js:8-18`。所有管理接口必须 `IsAdmin` 且沿用现有统一错误体（`backend/apps/core/errors.py:6-12`）。
- Options:
  - A 只增加一个通用 `/admin/cyber/knowledge-ops` 端点承载创建/重命名/移动/删除/查询：请求体分支多，权限/校验/状态码与资源语义混杂，测试与前端可读性差。
  - B 资源化 + 增量扩展：新增 `/admin/cyber/folders`（GET 树、POST 创建）与 `/admin/cyber/folders/<id>`（PATCH 重命名/移动、DELETE 删除）；扩展既有 `/admin/cyber/documents` GET（`folder_id`、`q` 过滤，输出增加 `folder_id/folder_name/version`）、POST（可选表单字段 `folder_id`）、PATCH（可选表单字段 `folder_id`）与 DELETE（可选查询参数 `expected_version` + 解除归属）；新增动作端点 `POST /admin/cyber/documents/<id>/rename` 与 `POST /admin/cyber/documents/<id>/move`，与现有 `PATCH`（会重新解析）语义区分。
  - C 把资料重命名也并入现有 `PATCH` 并通过标志位区分是否重解析：请求参数组合脆弱，旧客户端/测试与新行为易混淆，且与 Q4 的“不触发重新解析”契约隐式耦合。
- Decision: 选择 B。目录树由 `GET /admin/cyber/folders` 返回完整文件夹树（含每节点 `version` 与直属有效资料数、根目录资料数），不把资料嵌套进树以避免无界载荷；资料列表仍分页查询 `GET /admin/cyber/documents`，支持 `folder_id=root|<int>` 与 `q` 标题关键字（同文件夹范围 AND 标题过滤，`q` 为空忽略），默认查询排除 `state=DELETED` 以满足 AC-508-01；上传/编辑通过既有 multipart 字段 `folder_id` 选择归属（省略/空串=根目录，编辑省略=保持原归属）；移动目标 `null` 表示根目录。所有接口用 `IsAdmin`、JSON 体与 `application/json` 校验类型（数字/布尔/字符串严格区分，长度 1–200、禁止仅空白），错误码见 IFC-473~482。`DELETE` 资料未带 `expected_version` 时保持旧行为以兼容既有调用，前端始终携带；文件夹删除要求 `expected_version` 查询参数。
- Consequences:
  - 正向：既有接口路径、请求/响应字段保持向后兼容（仅新增字段/可选过滤/可选字段）；重命名/移动不误触发重解析；测试可按资源逐端点验证权限/校验/错误码。
  - 负向：前端需调用多组新端点（`folders`、`createFolder`、`updateFolder`、`deleteFolder`、`renameDocument`、`moveDocument`），既有前端测试 mock 需补这些函数，且资料删除调用改为携带版本参数（`frontend/tests/cyber_admin.spec.js:7,63` 需同步更新），已在 MOD-469 中列为明确变更；`GET documents` 默认不再返回 `DELETED` 资料，需在测试计划中覆盖该行为差异（符合 AC-508-01/AC-512-01）。

### ADR-468：审计复用核心 `AuditLog` + `AuditService` 与既有管理员审计页
- Status: Proposed
- Type: decision
- Context: REQ-NFUNC-105（文件夹与资料管理写操作记录审计：操作人、时间、动作、对象；仅管理员可查）、US-439（AC-513-01 查看操作审计新增记录且含对象名称；AC-513-02 非管理员 403）、Q8=A。现有两类审计设施：`CyberConfigAudit`（`backend/apps/cyber/models.py:198-208`）仅用于供应方配置/重启，`target` 仅 16 字符、无通用对象 id 语义，不足以承载最长 200 字符的文件夹/资料名称；核心 `AuditLog`（`backend/apps/core/models.py:6-27`）有 `actor_type/actor_id/actor_label/action/object_type/object_id/result/detail(JSON)/ip/occurred_at`，通过 `AuditService.record`（`backend/apps/core/audit.py:66-82`）校验动作白名单（`core/audit.py:10-34`）后同事务写入；已有管理员审计查询接口 `GET /api/v1/admin/audit-logs`（`backend/apps/core/urls.py:9`、`backend/apps/core/views.py:26-41`，返回含 `detail`）与后台页面 `/admin/audit/logs`（`frontend/src/router/index.js:96`、`frontend/src/layout/menus.js:95`、`frontend/src/admin/AdminAudit.vue`）。
- Options:
  - A 新建 `CyberKbAudit` 表 + 新查询端点 + 新页面区域：隔离清晰，但重复审计存储/分页/权限/保留清理机制，增加新表与新端点测试面。
  - B 扩展 `CyberConfigAudit`：动作字符串与 `detail` 可复用，但字段语义与长度限制（`target` 16）不适合对象名称，且该表文档语义为供应方配置审计（`models.py:199`），混用会误导查询与保留策略。
  - C 复用核心 `AuditLog`/`AuditService`：在 `core/audit.py` 的 `AUDIT_ACTIONS` 登记本专题动作；通过新增辅助函数 `record_kb_audit` 写入同事务审计；查询复用既有 `/admin/audit-logs`（`IsAdmin` 已满足 AC-513-02）与 `/admin/audit/logs` 页面；在 `AdminAudit.vue` 表格末尾追加“详情”列展示 `detail` 中的对象名称/变更摘要（保持既有列顺序，不破坏现有列索引断言）。
- Decision: 选择 C。登记 9 个动作：`CYBER_FOLDER_CREATED`、`CYBER_FOLDER_RENAMED`、`CYBER_FOLDER_MOVED`、`CYBER_FOLDER_DELETED`、`CYBER_DOCUMENT_UPLOADED`、`CYBER_DOCUMENT_UPDATED`、`CYBER_DOCUMENT_RENAMED`、`CYBER_DOCUMENT_MOVED`、`CYBER_DOCUMENT_DELETED`；`object_type` 使用 `cyber_folder` / `cyber_document`，`object_id` 为对象主键，`detail` 记录 `name`（资料为 `title`）及必要的 `parent_id/folder_id/from_*/to_*`，不记录文件内容或凭据；写入时机与业务变更同一 `transaction.atomic()`，写入失败则整体回滚；成功操作记 `result="SUCCESS"`，失败请求（校验/冲突/权限）不写审计。读取仅管理员：核心接口既有 `IsAdmin`（`core/views.py:27`）返回 403/401，页面在既有“审计/配置 → 审计日志”。
- Consequences:
  - 正向：统一审计与保留/清理体系，不新增表或读端点；对象名称进入 `detail` 且可在审计页“详情”列查看，满足 AC-513-01；复用既有权限测试矩阵。
  - 负向：需修改核心 `audit.py` 动作白名单（低风险、向后兼容）与 `AdminAudit.vue`（追加列，需回归既有 UI 单测列索引）；审计记录受核心审计日志保留策略约束（使用既有配置，不另设）；审计日志内容需避免敏感信息（仅名称/id/动作）。

### ADR-469：前端在既有知识库管理页增量扩展目录树 + 过滤表格 + 对话框
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-450/454/456/457/459、REQ-NFUNC-101；基线页面 `frontend/src/admin/Cyber.vue` 有上传/编辑表单与平铺 `el-table`（`Cyber.vue:9-36`），删除使用 `ElMessageBox.confirm`（`Cyber.vue:77-85`），路由 `/admin/cyber/knowledge` 与菜单“赛博 → 知识库管理”已存在（`frontend/src/router/index.js:82`、`frontend/src/layout/menus.js:101`），既有前端测试断言页面含 `.el-table`、上传/编辑/删除行为和审计页分离（`frontend/tests/cyber_admin.spec.js:22-64`）。需求要求“文件结构展示 + 文件夹与资料共同管理”，并保留现有编辑/删除入口在目录视图中可用（REQ-FUNC-456/457）。
- Options:
  - A 新建独立目录管理路由/页面：需改路由与菜单，且上传/编辑/删除入口在页面间割裂，不能直接复用既有交互与测试。
  - B 在现有 `Cyber.vue` 增量布局：左侧“文件结构”面板（`el-tree` 或等价层级列表：根目录/全部资料入口 + 文件夹树，节点显示名称与数量；顶部“新建文件夹”；选中文件夹后提供“新建子文件夹/重命名/移动到/删除文件夹”操作），右侧保留上传/编辑表单与现有 `el-table`（新增“重命名/移动到”行操作与“搜索标题”输入框），表格由选中文件夹（默认根目录）与标题关键字驱动请求 `GET admin/cyber/documents`；上传/编辑表单新增“所属文件夹”选择；文件夹创建/重命名/移动使用对话框，删除使用 `ElMessageBox.confirm`。
  - C 使用 Element Plus `el-table` 的 `tree-props` 把文件夹作为可展开行、资料作为叶子行整合在一张表：分页仅作用于顶层行、跨文件夹搜索与排序语义复杂，且与现有行数据结构/操作列耦合较深。
- Decision: 选择 B。保留现有路由、菜单、上传表单与表格列；“文件结构”面板与服务端树接口（IFC-473）对接，默认选中“根目录”（`folder_id=root`，满足 AC-501-01/AC-512-01），提供“全部资料”用于全局标题搜索；选择文件夹后表格按 `folder_id` 过滤，输入标题关键字后追加 `q`（AND 语义，AC-510-01）；空文件夹展示空状态/空结果提示（AC-501-02/AC-510-02）。文件夹与资料的写操作按钮均仅由管理员页面渲染（路由/菜单已仅管理员可用，接口侧仍强制 `IsAdmin`，AC-511-01）。纯逻辑（树扁平化/父级选项/路径显示）放入既有 `frontend/src/admin/cyberAdmin.js`，接口封装放入 `frontend/src/shared/api.js` 的 `cyberApi`（新增 `folders/createFolder/updateFolder/deleteFolder/renameDocument/moveDocument`，`remove` 增加可选版本参数）。同步更新既有 `frontend/tests/cyber_admin.spec.js` 的 API mock 与删除调用断言（保持其余行为断言不变），GROUP_D 再补新交互与契约测试。
- Consequences:
  - 正向：入口与导航零变动，既有上传/编辑/删除/审计页行为与断言保持；目录与资料管理在同一页面完成；纯函数抽离便于前端单测覆盖。
  - 负向：`Cyber.vue` 体积与状态增多（需按 generation/请求竞态保护加载树与列表，沿用 `Cyber.vue:47-55` 的 generation 模式）；新增对话框与表单交互需要较多前端测试；默认视图由“全部资料平铺”变为“根目录”，旧资料仍在根目录可见（AC-512-01），全局查看需点“全部资料”。

## 开放问题 / ASSUMPTION

- A-01［低风险假设，已按推荐默认设计］资料删除接口 `DELETE /admin/cyber/documents/<id>` 的 `expected_version` 作为可选查询参数：未提供时保持基线兼容（既有测试/调用不中断），前端始终提供以实现 AC-511-02 的删除冲突提示。若需强制所有调用带版本，可在 GROUP_C 前升级为必填。
- A-02［口径明确］“文件夹为空”= 无子文件夹且无任何资料行（`children` 与 `documents` 均为空）；资料软删除成功路径在首个事务内清空 `folder` 并最终置 `state=DELETED`，因此已删除资料不阻塞文件夹删除，`documents` 计数与列表排除 `DELETED`；`DELETE_PENDING`（文件清理失败待重试）仍保留文件夹归属并计为非空。
- A-03［设计约定］文件夹删除为物理删除、无回收站/恢复（与需求“超出范围”一致）；删除历史由审计日志保留。
- A-04［性能假设，[ESTIMATE]］管理员知识库文件夹规模为百级、资料为千级以内；`GET /admin/cyber/folders` 一次返回完整树（不嵌套资料）与直属资料计数，足以支撑页面；若未来文件夹数量增长到万级，可再评估分页或懒加载（不在本专题范围）。
- 无阻塞性开放问题；需求 Q1–Q10 已全部确认。
