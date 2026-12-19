<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-18T16:16:28.6181928+08:00</timestamp>
  <project_name>ocap_cyber_kb_files</project_name>
  <version>1.0.0</version>
  <input_files>
    <file>requirements/requirements_spec.md</file>
    <file>requirements/user_stories.md</file>
    <file>architecture/architecture_design.md</file>
  </input_files>
  <phase>PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

# 模块设计 — 赛博知识库文件夹/文件结构管理

## 模块总览

| MOD | 名称 | 文件（新建/修改） | 职责 | 覆盖需求/US | 依赖 |
|---|---|---|---|---|---|
| MOD-465 | 文件夹与元数据版本模型及迁移 | 修改 `backend/apps/cyber/models.py`（新增 `CyberFolder`，`CyberDocument` 新增 `folder`、`version`）；新建 `backend/apps/cyber/migrations/0008_kb_folders.py` | 定义目录树邻接表、资料归属可空外键、元数据版本字段、约束（同级非根唯一、PROTECT 防孤儿）与手写 scoped 迁移 | REQ-FUNC-449~453/458、REQ-NFUNC-102/103；US-426/427/431/435/438 | — |
| MOD-466 | 目录与资料整理服务 | 新建 `backend/apps/cyber/kb_folders.py` | 文件夹名校验、同级重名/循环/非空/版本冲突校验、文件夹 CRUD、树构建、资料重命名/移动、上传/编辑的文件夹解析，均在 `transaction.atomic()` + `capacity_lock()` 内执行 | REQ-FUNC-449~453/455/458、REQ-NFUNC-102；US-426/429/430/431/432/435/437 | MOD-465、MOD-468 |
| MOD-467 | 管理端目录与资料 API | 修改 `backend/apps/cyber/views.py`、`backend/apps/cyber/urls.py` | 新增文件夹接口与资料重命名/移动端点；扩展既有资料列表过滤/上传/编辑/删除接口的文件夹与版本语义；全部 `IsAdmin` | REQ-FUNC-449~459、REQ-NFUNC-101/102/104；US-426~438 | MOD-465、MOD-466、MOD-468 |
| MOD-468 | 知识库操作审计接入与展示 | 修改 `backend/apps/core/audit.py`（登记 9 个动作常量）；`backend/apps/cyber/kb_folders.py` 提供 `record_kb_audit`；修改 `frontend/src/admin/AdminAudit.vue`（末尾追加“详情”列） | 同事务写入核心 `AuditLog`（操作人/时间/动作/对象/对象名称），读取复用既有 `/api/v1/admin/audit-logs` 与审计日志页 | REQ-NFUNC-105；US-439 | — |
| MOD-469 | 前端知识库目录管理界面 | 修改 `frontend/src/admin/Cyber.vue`、`frontend/src/admin/cyberAdmin.js`、`frontend/src/shared/api.js`、`frontend/src/admin/cyberAdmin.css`；同步更新 `frontend/tests/cyber_admin.spec.js` 的 API mock/删除断言 | 左侧文件结构树 + 文件夹操作对话框，右侧上传/编辑表单（新增所属文件夹）与资料表格（默认根目录过滤、标题搜索、重命名/移动/删除动作），封装新 API 与树辅助函数 | REQ-FUNC-450/454/456/457/459；US-427/428/429/430/431/432/433/434/435/436/438 | MOD-467 |

## 模块详情

### 公共类型与约定（MOD-465/466/467 共用）

统一错误体沿用 `backend/apps/core/errors.py:6-12,20-22`：`{"code": str, "message": str, "details"?: object}`；分页沿用 `views.py:21-28` 的 `page>=1`、`1<=page_size<=100`，非法分页返回 400 `INVALID_PAGE`。所有管理接口鉴权方式统一为 `permission_classes = [IsAdmin]`（沿用 `backend/apps/core/permissions.py:19-25`：未登录 401 `UNAUTHORIZED`，已登录普通用户 403 `FORBIDDEN`）。

```python
from datetime import date
from typing import Literal, NotRequired, TypedDict

DocumentKind = Literal["GENERAL", "CASE", "LAW"]

class FolderOut(TypedDict):
    id: int
    name: str
    parent_id: int | None
    version: int

class FolderNode(TypedDict):
    id: int
    name: str
    parent_id: int | None
    version: int
    document_count: int          # 该文件夹直属、state != "DELETED" 的资料数
    children: list["FolderNode"] # 按 (name, id) 升序

class FolderTreeOut(TypedDict):
    folders: list[FolderNode]    # 根目录下的文件夹（按 name, id 升序）
    root_document_count: int     # folder IS NULL 且 state != "DELETED" 的资料数

class DocumentOut(TypedDict):
    id: int
    revision: int                # 内容/索引修订号（既有字段语义不变）
    version: int                 # 元数据乐观锁版本（新增）
    title: str
    kind: DocumentKind
    state: str
    error_code: str | None
    source_date: date | None     # JSON 序列化为 "YYYY-MM-DD"
    folder_id: int | None        # None = 根目录/未分类（新增）
    folder_name: str | None      # None = 根目录/未分类（新增）

class DocumentPage(TypedDict):
    count: int
    results: list[DocumentOut]
    page: int
    page_size: int

class ApiErrorBody(TypedDict):
    code: str
    message: str
    details: NotRequired[dict[str, object]]
```

新增/复用错误码（均为 `ApiError`）：

| code | HTTP | 触发场景 |
|---|---|---|
| `FOLDER_INVALID` | 400 | 文件夹名称非法（非字符串/仅空白/去空白后长度不在 1–200）、`parent_id`/`folder_id` 类型或取值非法、PATCH 未提供任何修改字段 |
| `FOLDER_NOT_FOUND` | 404 | 路径中的文件夹或目标父文件夹/目标文件夹不存在（含已删除） |
| `FOLDER_NAME_CONFLICT` | 409 | 同一父级（含根目录）下已存在同名文件夹 |
| `FOLDER_CYCLE` | 400 | 将文件夹移动到自身或其子孙文件夹下 |
| `FOLDER_NOT_EMPTY` | 409 | 删除的文件夹仍有子文件夹或资料 |
| `VERSION_REQUIRED` | 400 | 缺少或无法解析 `expected_version`（整型） |
| `REVISION_CONFLICT` | 409 | 乐观锁版本不匹配，或资料已处于 `DELETED`（沿用既有资料编辑的 409 语义 `views.py:118-122`） |
| `DOCUMENT_INVALID` | 400 | 资料标题非法（沿用既有错误码与校验 `views.py:90-91,124-125`） |
| `INVALID_QUERY` | 400 | `q` 标题关键字不是字符串或去空白后超过 200 字符 |
| `NOT_FOUND` | 404 | 资料主键不存在（沿用 `NotFound`，`errors.py:20-22`） |

### MOD-465 文件夹与元数据版本模型及迁移

**职责**：在现有模型中增量增加目录与元数据版本结构，不修改既有字段语义、不改变 `CyberChunk`、`CyberJob` 或检索路径。

**文件**：修改 `backend/apps/cyber/models.py`（`CyberDocument` 位于 `models.py:18-28`）；新建 `backend/apps/cyber/migrations/0008_kb_folders.py`（依赖 `('cyber', '0007_audit_checkpoint')`，最新既有迁移见 `backend/apps/cyber/migrations/0007_audit_checkpoint.py`）。

**模型字段定义（新增部分）**：

```python
class CyberFolder(models.Model):
    name: str = models.CharField(max_length=200)
    parent: "CyberFolder | None" = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="children"
    )
    version: int = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["parent", "name"], name="cyber_folder_sibling_unique"),
        ]

# CyberDocument 新增字段：
#   folder: CyberFolder | None = models.ForeignKey(
#       CyberFolder, null=True, blank=True, on_delete=models.PROTECT, related_name="documents")
#   version: int = models.PositiveIntegerField(default=1)
```

**约束说明**：`PROTECT`（`parent` 与 `CyberDocument.folder`）保证不产生孤儿文件夹/孤儿资料归属，并兜底空文件夹删除规则；`cyber_folder_sibling_unique` 覆盖非根同级的数据库唯一性，根目录（`parent IS NULL`）同级同名与全部层级的业务校验由 MOD-466 在 `capacity_lock()` 串行事务内完成（MySQL 不支持条件唯一约束，见 ADR-464）。模型层注释注明“所有写路径必须经 `apps.cyber.kb_folders` 服务”，防止绕过唯一性与循环校验。

**接口**：无对外 HTTP 接口；由 MOD-466/467 消费模型字段。

**依赖模块**：无。

### MOD-466 目录与资料整理服务

**职责**：封装所有文件夹与资料整理的领域校验与原子写入，统一获取 `capacity_lock()`（复用 `backend/apps/cyber/jobs.py:192-193` 的 `CyberCapacity` 单行锁）保证同级重名、循环、非空与版本并发检查在锁内完成；每次成功写操作在同一事务内经 MOD-468 写审计。不写 HTTP 响应、不做序列化。

**文件**：新建 `backend/apps/cyber/kb_folders.py`。

**IFC-483 内部服务接口（类型化签名）**：

```python
from typing import Any, Final
from apps.accounts.models import AdminAccount
from .models import CyberDocument, CyberFolder

_UNSET: Final = object()

def validate_folder_name(raw: object) -> str: ...
    # 规则：isinstance(raw, str)，raw.strip() 长度 1..200；返回去空白后的名称；否则抛 ApiError("FOLDER_INVALID", "文件夹名称须为1–200个非空字符")

def parse_folder_id(raw: object, *, allow_root_token: bool = False) -> int | None: ...
    # 接受 None（根）或严格整型 int（拒绝 bool）/十进制正整数字符串（供 multipart/查询参数）；
    # allow_root_token=True 时字符串 "root" 视为 None；其他抛 ApiError("FOLDER_INVALID", ...)

def require_folder(folder_id: int) -> CyberFolder: ...
    # 查询 CyberFolder；不存在抛 ApiError("FOLDER_NOT_FOUND", "目标文件夹不存在", 404)

def is_descendant(folder_id: int, candidate_parent_id: int) -> bool: ...
    # 沿 candidate_parent 的 parent_id 链上溯；遇到 folder_id 返回 True（用于移动防环，调用方需在锁内）

def create_folder(name: object, parent_id: object = None) -> CyberFolder: ...
    # 事务 + capacity_lock：校验名称/父级存在/同级重名（parent 为 None 或对应 id），创建并 record_kb_audit("CYBER_FOLDER_CREATED", ...)

def update_folder(folder_id: int, *, expected_version: object, name: object = _UNSET,
                  parent_id: object = _UNSET) -> CyberFolder: ...
    # 事务 + capacity_lock：select_for_update 取文件夹（不存在 FOLDER_NOT_FOUND）；expected_version 须为整型且相等（否则 VERSION_REQUIRED / REVISION_CONFLICT）；
    # 至少提供 name 或 parent_id；name 校验后判目标父级同级重名；parent_id 若变化则校验目标存在、非自身、非子孙（FOLDER_CYCLE）、目标父级同名冲突；
    # 更新 name/parent/version(+1)/updated_at；按实际变化分别记录 CYBER_FOLDER_RENAMED / CYBER_FOLDER_MOVED 审计

def delete_folder(folder_id: int, *, expected_version: object) -> None: ...
    # 事务 + capacity_lock：select_for_update；版本校验；children.exists() 或 documents.exists() -> FOLDER_NOT_EMPTY；物理删除（捕获 ProtectedError -> FOLDER_NOT_EMPTY）；
    # 记录 CYBER_FOLDER_DELETED 审计（名称、parent_id）

def folder_tree() -> FolderTreeOut: ...
    # 两次查询（全部文件夹 order_by("name", "id")；按 folder_id 聚合非 DELETED 资料计数 + 根目录计数），内存组装树；带 visited 防环兜底

def resolve_folder_ref(raw: object) -> int | None: ...
    # 供上传/编辑的 folder 字段解析：None 或 "" 或 "root" -> None；其他按 parse_folder_id 解析并 require_folder 校验存在

def rename_document(document_id: int, title: object, expected_version: object) -> CyberDocument: ...
    # 事务 + capacity_lock：select_for_update 取资料（不存在 NotFound）；已 DELETED 或版本不匹配 -> REVISION_CONFLICT；
    # 标题按既有规则校验（str，strip 后 1..200，否则 DOCUMENT_INVALID）；仅更新 title/version(+1)/updated_at，不动 revision/state/active/chunks/不建 CyberJob；
    # 记录 CYBER_DOCUMENT_RENAMED 审计（title、old_title、folder_id）

def move_document(document_id: int, folder_id: object, expected_version: object) -> CyberDocument: ...
    # folder_id 必须显式提供（None=根，int>0=文件夹），目标存在校验；其余同 rename_document 的锁与版本/删除校验；
    # 仅更新 folder/version(+1)/updated_at；记录 CYBER_DOCUMENT_MOVED 审计（title、from_folder_id、to_folder_id）

def document_payload(row: CyberDocument) -> DocumentOut: ...
    # 沿用 views.document_out 扩展字段的单一构造入口（或 views 内直接实现，服务与视图保持同一字段集合）
```

**输入校验与错误**：所有非法输入在事务内抛出 `ApiError`（见公共错误码表）；失败不提交写操作；`capacity_lock()` 与 `transaction.atomic()` 顺序与现有入库受理一致（`views.py:96-102`），避免锁顺序颠倒。所有数据库写入均先 `select_for_update()` 锁定目标行（文件夹/资料），再校验后保存。

**依赖模块**：MOD-465（模型）、MOD-468（`record_kb_audit`）。

**外部依赖**：无。

### MOD-467 管理端目录与资料 API

**职责**：在现有 `Documents(APIView)`（`views.py:66-166`）上扩展字段与过滤，新增文件夹与资料动作端点；所有接口 `permission_classes=[IsAdmin]`。`document_out`（`views.py:31-32`）扩展为 `DocumentOut`，列表查询 `select_related("folder")` 避免 N+1。

**文件**：修改 `backend/apps/cyber/views.py`、`backend/apps/cyber/urls.py`（现有路由 `urls.py:9-10` 保持路径不变，在其后新增路由）。前缀 `/api/v1` 由 `backend/config/urls.py:4` 统一挂载。

**IFC-473 `GET /api/v1/admin/cyber/folders`（文件夹树）**
- 鉴权：`IsAdmin`；输入：无查询参数要求（忽略无关参数）；无请求体。
- 响应 200：`FolderTreeOut`；根数组与子数组均按 `(name, id)` 升序；`document_count`/`root_document_count` 排除 `state="DELETED"`。
- 错误：401 `UNAUTHORIZED`、403 `FORBIDDEN`。
- 实现委托：`kb_folders.folder_tree()`。

**IFC-474 `POST /api/v1/admin/cyber/folders`（创建文件夹）**
- 鉴权：`IsAdmin`；Content-Type: `application/json`。
- 请求体 `CreateFolderIn`：`{"name": str, "parent_id"?: int | null}`（`parent_id` 省略或 `null` = 根目录）。
- 输入校验：`name` 非空、去空白后 1–200 字符（`FOLDER_INVALID` 400）；`parent_id` 必须为整型 int（拒绝 bool/浮点/字符串，`FOLDER_INVALID` 400）且对应文件夹存在（`FOLDER_NOT_FOUND` 404）；同一父级（根或指定文件夹）下不得重名（`FOLDER_NAME_CONFLICT` 409）。
- 响应 201：`FolderOut`（`version=1`）。审计动作 `CYBER_FOLDER_CREATED`。
- 错误：400/403/404/409 如上；401。

**IFC-475 `PATCH /api/v1/admin/cyber/folders/{folder_id}`（重命名/移动文件夹）**
- 鉴权：`IsAdmin`；JSON。
- 请求体 `UpdateFolderIn`：`{"expected_version": int, "name"?: str, "parent_id"?: int | null}`；`name` 与 `parent_id` 至少提供一个（否则 400 `FOLDER_INVALID`）；`parent_id: null` = 移到根目录。
- 输入校验：`expected_version` 缺失/非 int → 400 `VERSION_REQUIRED`；路径文件夹不存在 → 404 `FOLDER_NOT_FOUND`；版本不匹配 → 409 `REVISION_CONFLICT`；`name` 非法 → 400 `FOLDER_INVALID`；目标父文件夹不存在 → 404 `FOLDER_NOT_FOUND`；目标为自身或子孙 → 400 `FOLDER_CYCLE`（消息“不能移动到自身或其子文件夹”）；目标父级下同名 → 409 `FOLDER_NAME_CONFLICT`。
- 响应 200：`FolderOut`（`version` 增加 1，`name`/`parent_id` 为更新后值；未提供的字段保持不变）。审计：名称变化记 `CYBER_FOLDER_RENAMED`，父级变化记 `CYBER_FOLDER_MOVED`（两者同时变化时各记一条，同事务）。
- 错误：同上 + 401/403。

**IFC-476 `DELETE /api/v1/admin/cyber/folders/{folder_id}?expected_version={int}`（删除空文件夹）**
- 鉴权：`IsAdmin`；请求体为空。
- 输入校验：查询参数 `expected_version` 必填且为整型（缺失/非法 → 400 `VERSION_REQUIRED`）；路径文件夹不存在 → 404 `FOLDER_NOT_FOUND`；版本不匹配 → 409 `REVISION_CONFLICT`；含子文件夹或资料 → 409 `FOLDER_NOT_EMPTY`（消息“文件夹非空，请先移走或删除其中内容”）。
- 响应 200：`{"id": int, "state": "DELETED"}`。审计动作 `CYBER_FOLDER_DELETED`。
- 错误：400/401/403/404/409。

**IFC-477 `GET /api/v1/admin/cyber/documents`（既有资料列表扩展过滤/字段）**
- 鉴权：`IsAdmin`（`views.py:66-67` 保持）；`GET /admin/cyber/documents/<id>` 详情行为与响应字段同步扩展，仍返回单个 `DocumentOut`。
- 查询参数：`page`、`page_size`（既有校验）；`folder_id` 可选：省略 = 全部未删除资料（兼容旧调用）；`"root"` = 根目录/未分类（`folder__isnull=True`）；十进制正整数 = 指定文件夹的直属资料；非合法格式 → 400 `FOLDER_INVALID`；文件夹不存在 → 404 `FOLDER_NOT_FOUND`。`q` 可选：字符串，去空白后空串视为未提供；长度 >200 → 400 `INVALID_QUERY`；按 `title__icontains=去空白关键字` 过滤，与 `folder_id` 为 AND 关系（AC-510-01）。
- 过滤与排序：基础查询统一 `exclude(state="DELETED")`、`select_related("folder")`、`order_by("-pk")`（保持旧排序）；分页切片与 `page_args` 不变。
- 响应 200：`DocumentPage`，其中每项为扩展后的 `DocumentOut`（新增 `version`、`folder_id`、`folder_name`；原有字段与格式不变）。
- 错误：400 `INVALID_PAGE`/`FOLDER_INVALID`/`INVALID_QUERY`、401、403、404 `FOLDER_NOT_FOUND`/`NOT_FOUND`（详情）。

**IFC-478 `POST /api/v1/admin/cyber/documents`（既有上传扩展可选文件夹）**
- 鉴权：`IsAdmin`；`multipart/form-data`。
- 表单字段：既有 `title`（1–200 非空）、`kind`（`GENERAL/CASE/LAW`）、`file`（≤10MiB，DOCX/PDF/PNG/JPG，CASE 仅 PDF，`views.py:35-63,87-107`）保持不变；新增可选 `folder_id`：省略或空串 = 根目录；十进制正整数 = 目标文件夹；其他格式 → 400 `FOLDER_INVALID`；目标不存在 → 404 `FOLDER_NOT_FOUND`。目标文件夹校验在写入私有文件前完成，并在事务内 `capacity_lock()` 后复查。
- 行为：`source_date = timezone.localdate()` 不变；入队 `INGEST`（`CyberJob`）不变；创建 `CyberDocument(folder=目标或 None, version=1)`；审计 `CYBER_DOCUMENT_UPLOADED`（`title`、`kind`、`folder_id`）。
- 响应 202：`DocumentOut`。错误沿用既有 `DOCUMENT_INVALID`/`FILE_LIMIT` 413/`FILE_INVALID`/`CYBER_CAPACITY` 429，以及上述 400/404。

**IFC-479 `PATCH /api/v1/admin/cyber/documents/{document_id}`（既有编辑/替换扩展可选文件夹）**
- 鉴权：`IsAdmin`；`multipart/form-data`（或包含表单字段的请求体）。
- 请求字段：既有 `expected_revision`（必填整型，否则 400 `REVISION_REQUIRED`；版本不符或 `state=="DELETED"` → 409 `REVISION_CONFLICT`）、`title`/`kind`（缺省保持现值，校验同既有 `views.py:123-125`）、可选 `file`（替换时 `source_date` 更新为上传当天、格式/大小/队列容量校验同既有 `views.py:128-136`）；新增可选 `folder_id`：**省略 = 保持当前所属文件夹**，空串 = 根目录，十进制正整数 = 目标文件夹（不存在 `FOLDER_NOT_FOUND` 404，非法 `FOLDER_INVALID` 400）。
- 行为：保持既有 `revision += 1`、`state="QUEUED"`、`active=False`、`error_code=None` 与新建 `INGEST` 任务（`views.py:137-141`，AC-507-01/02）；`version += 1`；若提供 `folder_id` 则同步更新归属；审计 `CYBER_DOCUMENT_UPDATED`（`title`、`kind`、`folder_id`、`file_replaced`）。
- 响应 202：`DocumentOut`。错误：既有 + `FOLDER_INVALID`/`FOLDER_NOT_FOUND`/`REVISION_REQUIRED`/`REVISION_CONFLICT`。

**IFC-480 `POST /api/v1/admin/cyber/documents/{document_id}/rename`（资料重命名）**
- 鉴权：`IsAdmin`；JSON。
- 请求体 `RenameDocumentIn`：`{"title": str, "expected_version": int}`。
- 输入校验：`title` 非字符串、去空白后长度为 0 或 >200 → 400 `DOCUMENT_INVALID`（消息“标题不合法，须为1–200个非空字符”）；`expected_version` 缺失/非 int → 400 `VERSION_REQUIRED`；资料不存在 → 404 `NOT_FOUND`；资料已 `DELETED` 或版本不匹配 → 409 `REVISION_CONFLICT`（消息“版本已变化，请刷新后重试”）。
- 行为：仅改显示标题（`title.strip()`）、`version += 1`、`updated_at`；**不改变** `revision`、`state`、`active`、`error_code`、`folder`、`kind`、切片与任务队列（Q4=A）。后续问答检索因 `updated_at` 变化使语料缓存签名失效（`rag.py:77-83`）并读取新标题（`rag.py:104,280`）。
- 响应 200：`DocumentOut`（`revision` 与 `state` 不变、`version` 加 1、`title` 为新值）。审计 `CYBER_DOCUMENT_RENAMED`。

**IFC-481 `POST /api/v1/admin/cyber/documents/{document_id}/move`（资料移动）**
- 鉴权：`IsAdmin`；JSON。
- 请求体 `MoveDocumentIn`：`{"folder_id": int | null, "expected_version": int}`；`folder_id` 键必须存在，`null` = 根目录（移到根），整数 >0 = 目标文件夹；缺失/类型非法/≤0 → 400 `FOLDER_INVALID`（消息“请提供合法的目标文件夹”）。
- 输入校验：`expected_version` 缺失/非 int → 400 `VERSION_REQUIRED`；资料不存在 → 404 `NOT_FOUND`；`DELETED` 或版本不匹配 → 409 `REVISION_CONFLICT`；`folder_id` 非空时目标文件夹必须存在 → 404 `FOLDER_NOT_FOUND`。
- 行为：仅更新 `folder`、`version += 1`、`updated_at`；不改 `revision`、`title`、`kind`、`state`、`active`、切片、任务（AC-509-01/02）；不触发解析。
- 响应 200：`DocumentOut`。审计 `CYBER_DOCUMENT_MOVED`。

**IFC-482 `DELETE /api/v1/admin/cyber/documents/{document_id}`（既有删除扩展可选版本校验与解除归属）**
- 鉴权：`IsAdmin`；查询参数 `expected_version` 可选（存在时必须整型，否则 400 `VERSION_REQUIRED`）；未提供时保持既有行为以兼容旧调用（`test_cyber_journeys.py:183` 等）。
- 校验与行为：资料不存在 → 404 `NOT_FOUND`；提供 `expected_version` 时若版本不匹配或资料已 `DELETED` → 409 `REVISION_CONFLICT`（AC-511-02）；在既有事务内同时设置 `active=False`、`state="DELETE_PENDING"`、`revision += 1`、`version += 1`、`folder=None`，删除切片并写 `CYBER_DOCUMENT_DELETED` 审计（含 `title`）；随后执行既有私有文件删除：成功置 `state="DELETED"`、`private_path=""` 返回 200 `{"state": "DELETED"}`（响应结构不变）；`OSError` 返回 503 `DELETE_PENDING`（既有 `views.py:159-165`）。
- 说明：清空 `folder` 使已删除资料不显示在所在文件夹/列表（AC-508-01），且不阻塞文件夹删除（ADR-465/A-02）。

**依赖模块**：MOD-465（模型）、MOD-466（IFC-483 服务）、MOD-468（审计）。

**外部依赖**：无。

### MOD-468 知识库操作审计接入与展示

**职责**：登记审计动作并封装写入辅助函数，复用核心审计表 `AuditLog`（`backend/apps/core/models.py:6-27`）与 `AuditService.record`（`backend/apps/core/audit.py:66-82`）；查询复用既有 `GET /api/v1/admin/audit-logs`（`backend/apps/core/views.py:26-41`、`backend/apps/core/urls.py:9`，`IsAdmin`）与后台页面 `/admin/audit/logs`（`frontend/src/router/index.js:96`、`frontend/src/layout/menus.js:95`）；在 `AdminAudit.vue` 表格末尾追加“详情”列显示对象名称/变更摘要。

**文件**：修改 `backend/apps/core/audit.py`（仅在 `AUDIT_ACTIONS` 集合 `audit.py:10-34` 追加 9 个动作字符串）；`backend/apps/cyber/kb_folders.py` 提供 `record_kb_audit`（实现于 MOD-466 文件）；修改 `frontend/src/admin/AdminAudit.vue`（表格 `AdminAudit.vue:16-29` 末尾追加第 7 列“详情”，保留原 6 列顺序）。

**IFC-484 审计动作与写入/读取契约**

```python
# backend/apps/core/audit.py — AUDIT_ACTIONS 新增常量（str）
KbAuditAction = Literal[
    "CYBER_FOLDER_CREATED", "CYBER_FOLDER_RENAMED", "CYBER_FOLDER_MOVED", "CYBER_FOLDER_DELETED",
    "CYBER_DOCUMENT_UPLOADED", "CYBER_DOCUMENT_UPDATED",
    "CYBER_DOCUMENT_RENAMED", "CYBER_DOCUMENT_MOVED", "CYBER_DOCUMENT_DELETED",
]
KbAuditObjectType = Literal["cyber_folder", "cyber_document"]

# backend/apps/cyber/kb_folders.py
def record_kb_audit(admin: AdminAccount, action: KbAuditAction, object_type: KbAuditObjectType,
                    object_id: int, detail: dict[str, object]) -> None: ...
    # 仅在业务事务内调用；等价于 AuditService.record(
    #   actor=AuditActor(type="ADMIN", id=admin.pk, label=admin.username),
    #   action=action, object_type=object_type, object_id=str(object_id), result="SUCCESS", detail=detail)
```

- 写入口径：所有 9 个动作仅在操作成功提交的事务中写入；`detail` 仅含对象名称/位置/变更标识（如 `{"name": "法律法规", "parent_id": null}`、`{"title": "案件材料", "folder_id": 3}`、`{"title": "...", "from_folder_id": 3, "to_folder_id": null}`），不含文件内容、凭据或个人信息。失败请求（4xx/权限拒绝）不写审计，且异常回滚同事务审计。
- 读接口（复用，无新端点）：`GET /api/v1/admin/audit-logs?object_type=cyber_folder|cyber_document&action=<动作>&object_id=<id>&page=&page_size=`，鉴权 `IsAdmin`；响应项包含 `occurred_at`、`actor_type`、`actor_id`、`actor_label`、`action`、`object_type`、`object_id`、`result`、`detail`；非管理员 403、未登录 401（AC-513-02）。
- 前端展示：`AdminAudit.vue` 在现有 6 列（时间、主体、动作、对象、对象 ID、结果）之后新增“详情”列，单元格文本取 `detail.name`/`detail.title`，否则对 `detail` 做紧凑 JSON 文本展示（无详情显示空），不改变既有列顺序与中文映射（`AUDIT_ACTOR_TEXT`/`AUDIT_RESULT_TEXT`）。
- 输入校验：动作必须在 `AUDIT_ACTIONS` 白名单内（`AuditService.record` 既有校验），未登记动作抛 `ValueError`（开发期契约错误）。

**依赖模块**：无（只依赖既有核心审计基础设施）；被 MOD-466/467（写）与前端展示改动消费。

**外部依赖**：无。

### MOD-469 前端知识库目录管理界面

**职责**：在现有 `/admin/cyber/knowledge` 页面（`frontend/src/admin/Cyber.vue`）增量实现目录树浏览、文件夹管理、资料重命名/移动、上传/编辑选择文件夹、按文件夹与标题查找；保持现有导航、路由与资料编辑/删除交互；管理员页面入口沿用既有路由（`router/index.js:82`）与菜单（`menus.js:101`）。

**文件**：修改 `frontend/src/admin/Cyber.vue`、`frontend/src/admin/cyberAdmin.js`、`frontend/src/shared/api.js`（`cyberApi` 位于 `api.js:8-27`）、`frontend/src/admin/cyberAdmin.css`；更新既有 `frontend/tests/cyber_admin.spec.js`（补充 mock 函数与删除调用参数断言；其余既有断言保持）。

**IFC-485 前端 API 封装与目录辅助函数（类型化签名）**

```ts
// frontend/src/shared/api.js — cyberApi 新增/扩展方法（其余既有方法签名不变）
interface FolderOut { id: number; name: string; parent_id: number | null; version: number }
interface FolderNode extends FolderOut { document_count: number; children: FolderNode[] }
interface FolderTreeOut { folders: FolderNode[]; root_document_count: number }
interface DocumentOut {
  id: number; revision: number; version: number; title: string; kind: 'GENERAL' | 'CASE' | 'LAW';
  state: string; error_code: string | null; source_date: string | null;
  folder_id: number | null; folder_name: string | null
}
interface DocumentPage { count: number; results: DocumentOut[]; page: number; page_size: number }
type FolderFilter = 'root' | number

const cyberApi: {
  // 既有：createSession/session/...、documents/upload/update/remove/audits/audit/review/... 保持路径不变
  folders: () => Promise<FolderTreeOut>                                             // GET  /admin/cyber/folders
  createFolder: (data: { name: string; parent_id: number | null }) => Promise<FolderOut> // POST /admin/cyber/folders
  updateFolder: (id: number, data: { expected_version: number; name?: string; parent_id?: number | null }) => Promise<FolderOut> // PATCH /admin/cyber/folders/{id}
  deleteFolder: (id: number, params: { expected_version: number }) => Promise<{ id: number; state: 'DELETED' }> // DELETE /admin/cyber/folders/{id}
  documents: (params?: { page?: number; page_size?: number; folder_id?: FolderFilter; q?: string }) => Promise<DocumentPage> // GET /admin/cyber/documents
  upload: (data: FormData) => Promise<DocumentOut>                                  // POST /admin/cyber/documents（FormData 含 title/kind/file/folder_id?）
  update: (id: number, data: FormData) => Promise<DocumentOut>                      // PATCH /admin/cyber/documents/{id}（含 expected_revision/title/kind/file?/folder_id?）
  renameDocument: (id: number, data: { title: string; expected_version: number }) => Promise<DocumentOut> // POST /admin/cyber/documents/{id}/rename
  moveDocument: (id: number, data: { folder_id: number | null; expected_version: number }) => Promise<DocumentOut> // POST /admin/cyber/documents/{id}/move
  remove: (id: number, params?: { expected_version?: number }) => Promise<{ state: 'DELETED' }> // DELETE /admin/cyber/documents/{id}
}
```

```js
// frontend/src/admin/cyberAdmin.js — 新增纯辅助（不依赖网络）
/**
 * @param {FolderNode[]} nodes
 * @param {number} [depth]
 * @returns {Array<{ id: number, name: string, parent_id: number | null, version: number, depth: number, label: string }>}
 */
export function flattenFolders(nodes, depth = 0) {}

/**
 * 上传/编辑表单与移动对话框的文件夹下拉选项：首项为 { id: null, label: '根目录/未分类' }，
 * 其后按树先序展开，label 以缩进/路径表达层级；不包含被排除节点（如移动到自身/子孙时禁用）
 * @param {FolderNode[]} nodes
 * @returns {Array<{ id: number | null, label: string }>}
 */
export function folderOptions(nodes) {}

/**
 * @param {unknown} detail
 * @returns {string} 优先取 detail.name / detail.title，否则紧凑 JSON，空对象返回 ''
 */
export function detailSummary(detail) {}
```

**界面行为与测试可观察点（IFC-485 消费 IFC-473~482）**：
- 加载：`onMounted` 同时/依次加载文件夹树（`cyberApi.folders()`）与当前筛选资料列表（`cyberApi.documents({page, page_size, folder_id})`）；默认筛选 `folder_id: 'root'`（根目录视图，AC-501-01/AC-512-01），提供“全部资料”入口（不带 `folder_id`）用于跨文件夹标题搜索；用 generation 防止竞态（沿用 `Cyber.vue:47-55` 模式）。`cyberApi.folders` 失败时错误提示但不影响列表基础展示（或统一失败提示；由实现选择一致处理）。
- 文件结构面板：根层级与可展开/折叠的文件夹树（Element Plus `el-tree` 或等价层级结构，节点显示名称与 `document_count`）；空文件夹展开/选中显示空状态（AC-501-02）。
- 文件夹操作：顶部“新建文件夹”打开表单（名称输入 `aria-label="文件夹名称"`、所属位置选择 `aria-label="所属位置"`，默认根目录或当前选中文件夹）；选中文件夹后提供“新建子文件夹”“重命名文件夹”“移动文件夹”“删除文件夹”；重命名/移动对话框输入名称/选择目标位置（`aria-label="目标位置"`）；删除使用 `ElMessageBox.confirm`，确认后调用 `deleteFolder(id, { expected_version })`，取消不调用（AC-505-03）；非空/循环/重名/版本冲突错误直接显示后端 `message` 并保留目录现状。
- 上传/编辑表单：新增所属文件夹下拉（`aria-label="所属文件夹"`，选项来自 `folderOptions`，默认根目录）；上传时 `FormData.append('folder_id', selected ? String(selected) : '')`；编辑时回填 `row.folder_id`，保存时同样附加 `folder_id`（空串表示移到根目录，`FormData` 始终携带）；保留既有标题/分类/文件校验、资料日期自动提示、`expected_revision` 传递与取消编辑行为（`Cyber.vue:62-76`）。
- 资料表格：保留既有列（标题、分类、资料日期、版本、处理状态）与空文本，新增操作“重命名资料”（弹出输入框 `aria-label="资料新标题"`，提交 `renameDocument(row.id, {title, expected_version: row.version})`）、“移动到”（选择目标位置含根目录，提交 `moveDocument(row.id, {folder_id, expected_version: row.version})`）、“编辑资料”（既有打开编辑表单）、“删除”（`ElMessageBox.confirm` 后 `remove(row.id, { expected_version: row.version })`）；删除/编辑等按钮禁用条件保留。`version` 从新增字段读取。
- 搜索：表格上方输入框 `aria-label="搜索标题"` + “搜索”按钮（或回车触发）；提交时 `page=1` 并用当前文件夹 + `q` 调 `documents`；清空搜索恢复当前文件夹全部资料；无匹配时表格空文本“未找到匹配的资料”（AC-510-02），不破坏树数据。
- 既有页面/测试兼容：保留 `.el-table`、面板标题“知识库管理”、资料状态标签、上传/编辑/删除文案与确认流程；`frontend/tests/cyber_admin.spec.js` 的 API mock 需增加 `folders/createFolder/updateFolder/deleteFolder/renameDocument/moveDocument`，删除断言由 `toHaveBeenCalledWith(3)` 调整为携带 `{ expected_version: <row.version> }` 的调用（其余断言不变）。
- 响应式/错误：所有写操作期间禁用重复提交；失败保留表单/对话框输入并展示 `role="alert"` 错误；成功后刷新文件夹树与资料列表（保持当前筛选/搜索条件，页码越界回退第 1 页）。

**依赖模块**：MOD-467（HTTP 接口）、MOD-468（审计详情列在独立页面，不直接依赖）。

**外部依赖**：无新增第三方库（沿用现有 Vue 3 + Element Plus + axios，见 `frontend/package.json:12-25`）。

## 需求覆盖表

| REQ | US | MOD | IFC |
|---|---|---|---|
| REQ-FUNC-449 创建文件夹 | US-426 | MOD-465、MOD-466、MOD-467、MOD-469 | IFC-474、IFC-473、IFC-483、IFC-485 |
| REQ-FUNC-450 目录层级浏览 | US-427 | MOD-467、MOD-469 | IFC-473、IFC-477、IFC-485 |
| REQ-FUNC-451 重命名文件夹 | US-429 | MOD-466、MOD-467、MOD-469 | IFC-475、IFC-483、IFC-485 |
| REQ-FUNC-452 移动文件夹（防循环） | US-430 | MOD-465、MOD-466、MOD-467、MOD-469 | IFC-475、IFC-483、IFC-485 |
| REQ-FUNC-453 删除空文件夹/非空拒绝 | US-431 | MOD-465、MOD-466、MOD-467、MOD-469 | IFC-476、IFC-483、IFC-485 |
| REQ-FUNC-454 上传/编辑选择文件夹 | US-428 | MOD-467、MOD-469 | IFC-478、IFC-479、IFC-485 |
| REQ-FUNC-455 资料重命名（仅标题、不重解析） | US-432 | MOD-465、MOD-466、MOD-467、MOD-469 | IFC-480、IFC-483、IFC-485 |
| REQ-FUNC-456 保留资料编辑/替换（目录视图） | US-433 | MOD-467、MOD-469 | IFC-479、IFC-485 |
| REQ-FUNC-457 保留资料删除（目录视图） | US-434 | MOD-467、MOD-469 | IFC-482、IFC-485 |
| REQ-FUNC-458 移动资料到文件夹/根目录 | US-435 | MOD-465、MOD-466、MOD-467、MOD-469 | IFC-481、IFC-483、IFC-485 |
| REQ-FUNC-459 按文件夹范围与标题查找 | US-436 | MOD-467、MOD-469 | IFC-477、IFC-485 |
| REQ-NFUNC-101 仅管理员 | US-426、US-428、US-437 | MOD-467（全部新接口 `IsAdmin`）、MOD-469 | IFC-473~482 |
| REQ-NFUNC-102 防循环/原子失败无孤儿 | US-430、US-435、US-437 | MOD-465（PROTECT）、MOD-466（锁内校验）、MOD-467 | IFC-475、IFC-474、IFC-481、IFC-482、IFC-483 |
| REQ-NFUNC-103 既有资料归根目录 | US-427、US-438 | MOD-465（可空列/默认值）、MOD-467、MOD-469 | IFC-477、IFC-485（迁移见“数据迁移”） |
| REQ-NFUNC-104 既有功能不回归 | US-433、US-434、US-438 | MOD-465（既有字段不变）、MOD-467、MOD-469 | IFC-478、IFC-479、IFC-482、IFC-477（`kind` 过滤由 RAG 保持不变） |
| REQ-NFUNC-105 操作审计（仅管理员可查） | US-439 | MOD-468、MOD-466、MOD-467 | IFC-484（写入/读取复用） |

## 依赖关系

- `MOD-465` → 无
- `MOD-468` → 无（仅修改既有 `apps/core/audit.py` 白名单）
- `MOD-466` → `MOD-465`（模型字段/约束）；`MOD-466` → `MOD-468`（IFC-484 `record_kb_audit` 写审计）
- `MOD-467` → `MOD-465`（模型）；`MOD-467` → `MOD-466`（IFC-483 服务）；`MOD-467` → `MOD-468`（IFC-484 审计写入）
- `MOD-469` → `MOD-467`（IFC-473~482 HTTP 契约；经 IFC-485 前端封装）

已检查：无循环依赖（DAG 边：469→467→466→{465,468}、467→468、466→468/465）。无跨后端/前端循环调用；前端不直接依赖后端内部函数。

## 数据迁移

- **新增表/字段/约束**（手写迁移 `backend/apps/cyber/migrations/0008_kb_folders.py`，`dependencies=[('cyber', '0007_audit_checkpoint')]`）：
  1. `CreateModel(name="CyberFolder")`：`id` BigAutoField 主键；`name` CharField(max_length=200)；`parent` FK `'self'`，`null=True, blank=True, on_delete=PROTECT, related_name="children"`（Django 自动建 `parent_id` 索引）；`version` PositiveIntegerField(default=1)；`created_at` DateTimeField(auto_now_add=True)；`updated_at` DateTimeField(auto_now=True)；`options.constraints` 含 `UniqueConstraint(fields=("parent", "name"), name="cyber_folder_sibling_unique")`。
  2. `AddField(model_name="cyberdocument", name="folder", field=ForeignKey(..., to="cyber.cyberfolder", null=True, blank=True, on_delete=PROTECT, related_name="documents"))`（自动建 `folder_id` 索引）。
  3. `AddField(model_name="cyberdocument", name="version", field=PositiveIntegerField(default=1))`。
- **既有数据兼容**：不执行 `RunPython`。既有 `CyberDocument` 行在迁移后 `folder_id=NULL`（根目录/未分类）、`version=1`，`title/kind/revision/state/active/source_date/private_path/error_code/created_at/updated_at` 与切片完全不变（REQ-NFUNC-103、AC-512-01）；旧接口/worker 读取表时忽略新列。无数据回填脚本、无表重建、无外部数据源。
- **迁移方式**：按画像 P6 手写 scoped 迁移，禁止全量 `makemigrations` 产物提交（画像 P8）；开发机可在 `backend/` 下仅用 `python manage.py makemigrations --dry-run cyber` 做对照核验（不落盘、不提交）。
- **可逆性**：迁移可逆（Django 自动反序 `RemoveField`×2 + `DeleteModel`）；但回滚会丢失已组织的文件夹与资料归属数据（`[MANUAL_ROLLBACK_REQUIRED]` 数据保全提示写进部署/回滚计划）；代码回滚到旧版后数据库新增列仍可保留（旧代码不读取新列），需要时再执行反向迁移。
- **数据风险**：① 生产/测试 MySQL 上 `cyber_cyberdocument` 的 `ALTER TABLE` 加列/外键约束需短暂锁表，部署前应按 E1 计划备份数据库并在低峰执行；② 根目录同级同名唯一性由服务层锁保证，迁移本身不校验既有数据（既有表无文件夹数据，冲突风险为 0）；③ `PROTECT` 外键约束在 MySQL 上要求两表引擎一致（InnoDB，Django 默认），迁移失败可回退；④ 迁移后旧 backend 进程若先于迁移启动读取新表不存在会报错，部署顺序必须为“迁移 → 重启后端”。

## 受影响的运行单元 / 构建

按画像 P7（仅测试环境 `192.168.31.51` 与 MySQL `192.168.31.98:3306` 库 `ocap`）：

| 运行单元 | 影响 | 操作 |
|---|---|---|
| `ocap-backend`（systemd，gunicorn `127.0.0.1:9000`，nginx `8090` 前缀 `/ocap/`） | 加载新路由/视图/服务/模型与核心审计动作 | 部署新代码 → `python manage.py migrate` → `systemctl restart ocap-backend`（由 GROUP_E2 按部署计划执行；本轮不执行） |
| 数据库 `ocap`（MySQL，`192.168.31.98:3306`） | 执行迁移 `cyber.0008_kb_folders` | 迁移前备份；`manage.py migrate`（仅 cyber 0008）；不连生产库（无生产环境，P8） |
| Web 前端 SPA | `Cyber.vue`、`cyberAdmin.js`、`shared/api.js`、`AdminAudit.vue`、CSS 变更 | `cd frontend` → `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/` 生成 `dist` → 按既有部署方式替换静态产物（不逐文件 pscp，画像 P8） |
| `ocap-cyber-worker` | 不新增任务类型，不改变 `INGEST/QUESTION/RISK`；新列可空/默认兼容 | 无需改代码；迁移完成后可随部署一并重启以统一进程版本（非必须） |
| 定时任务/清理命令 | 无变化（核心审计日志沿用既有保留/清理机制） | 无 |
| nginx / frp / 端口 / Freeark | 无变化（不占新端口、不动 Freeark 配置） | 无 |

**构建与测试命令（画像 P4）**：
- 静态检查：仓库根 `python -m compileall -q backend`
- 后端定向测试：`cd backend` → `python manage.py test tests.integration.test_cyber_kb_files --settings=config.test_settings`（测试模块名由 GROUP_C/D 按同一命名约定落位，路径在 `backend/tests/{unit,integration,e2e}/test_*.py`）
- 后端既有相关回归：`cd backend` → `python manage.py test tests.e2e.test_cyber_journeys tests.integration.test_cyber_failures tests.integration.test_requirements_numbering --settings=config.test_settings`
- 后端全量：`cd backend` → `python manage.py test --settings=config.test_settings`（基线零新增失败）
- 前端测试：`cd frontend` → `npx vitest run --passWithNoTests`
- 前端构建：`cd frontend` → `npm run build -- --base=/ocap/`（部署构建需 `VITE_API_BASE=/ocap/api/v1`）

## 验证策略

- **GROUP_C 自验证**：实现 MOD-465~469；在开发机运行上述定向后端测试、既有 `cyber` 相关测试、编号测试、前端 `vitest` 与 `npm run build -- --base=/ocap/`，确认既有基线零新增失败、无无关文件改动；迁移为手写 `0008_kb_folders.py`，通过测试库迁移与 `makemigrations --dry-run cyber` 对照无差异（不提交产物）。更新 `frontend/tests/cyber_admin.spec.js` 仅限新增 API mock 与新删除参数断言，其余既有断言保留。
- **GROUP_D 测试计划要点（不新增正常需求的 REQ/US 定义行）**：
  - 单元/服务测试：名称边界（空、空白、200/201 字符、非字符串）；`parse_folder_id`（int/bool/str/root/非法）；`is_descendant`（自身、直接/间接子孙、无关节点）；树组装排序与防环；`flattenFolders/folderOptions/detailSummary` 纯函数。
  - 集成 API：文件夹创建（根/嵌套/同级重名 409/父不存在 404/非法 400/仅管理员 403、未登录 401）；重命名/移动（成功/自身或子孙循环 400/目标重名 409/目标不存在 404/版本过期 409/`expected_version` 缺失 400/同时改名称与位置）；删除（空成功 200/非空含子文件夹或资料 409/版本冲突 409/取消确认前端不调用）；资料上传到文件夹/根目录/非法目标 404/400（无新资料残留）；资料编辑带 `folder_id`（保留原归属/更改归属/根目录）且既有 `expected_revision` 409/202 行为不变；资料重命名（标题更新、`revision` 不变、不生成 `CyberJob`、RAG 检索来源标题更新、版本过期 409、空标题 400）；资料移动（成功/移到根/目标不存在 404/版本过期 409/标题版本状态不变）；资料删除带/不带 `expected_version`（成功/冲突 409/成功后文件夹解除、`LIST` 不再返回、空文件夹可删）；列表筛选（`folder_id=root`、具体文件夹、`q` 关键字、组合 AND、无结果空列表、非法 `q`/`folder_id` 400、未知文件夹 404、`DELETED` 不返回）；权限矩阵覆盖全部新接口；审计（每个成功动作新增对应 `AuditLog` 行，`actor_type=ADMIN`/`actor_id`/`object_type`/`object_id`/`detail.name|title` 正确；`/admin/audit-logs` 按 `object_type`/`action` 过滤返回；普通用户访问 403、未登录 401；失败操作不写审计）；升级兼容（既有资料在迁移后列表根目录可见、字段不变）。
  - 回归：既有 `tests/e2e/test_cyber_journeys.py`、`tests/integration/test_cyber_failures.py`、`tests/integration/test_cyber_provider_config_api.py`、`tests/integration/test_requirements_numbering.py` 及全量后端；前端既有 `cyber_admin.spec.js`、`layout_*`、`product_review_rework2.spec.js`（AdminAudit 列索引）。
  - 前端交互测试：目录树渲染与展开/空文件夹提示、默认根目录过滤与“全部资料”、创建/重命名/移动/删除文件夹对话框及确认/取消、上传/编辑选择文件夹与回填、标题搜索与空结果、资料重命名/移动/删除动作携带 `expected_version`、AdminAudit 详情列显示对象名称。
  - 契约测试（多客户端/前后端分离要求）：解析 `frontend/src/shared/api.js` 中 `cyberApi` 新/改调用（方法+路径），逐项解析到 Django 路由（`resolve`），全部可解析；沿用 `backend/tests/integration/test_cyber_provider_config_api.py:9` 的契约测试模式。
  - E2E（离线，沿用 `test_cyber_journeys.py` 夹具）：管理员创建多级文件夹 → 上传资料到文件夹 → 移动到另一文件夹/根目录 → 重命名 → 检索确认新标题来源 → 非空删除拒绝 → 移空后删除成功 → 在审计页/接口看到对应记录；并确认既有问答检索按 `kind` 过滤行为不变。
  - 通过标准：画像 P5 `baseline` 模式零新增失败且新写用例全部通过；关键路径（全部 Must Have US 426~435、437、438）逐故事至少 1 个真实执行用例；迁移/静态检查/前端构建成功；无 P8 禁用项（无 Docker、无逐文件 pscp、无全量 makemigrations 产物、无生产数据库连接）。

## 领域与外部依赖出处

| IFC / MOD | 事实（寄存器、公式、端点、字段…） | 出处 [P11: 文件:位置] / [CODE: 文件:行] / [UNSOURCED] |
|---|---|---|
| 全部 IFC | 本专题不涉及 P11-1（专用硬件）与 P11-2（领域算法）；不调用 P11-3 的任何闭源/内部 API（微信、阿里云短信、邮件均未使用），无硬件/算法/闭源 API 契约事实需要出处 | 不适用（`project_profile.md` P11-1/P11-2 为“无”；P11-3 所列接口未被本专题调用） |
| MOD-467 既有资料行为沿用 | 既有资料校验、CAS、替换、删除与上传文件保存逻辑 | [CODE: backend/apps/cyber/views.py:31-166] |
| MOD-467 / MOD-466 检索不受影响 | `revision` 匹配切片、语料缓存签名与来源标题读取 | [CODE: backend/apps/cyber/rag.py:77-91,104,170,280]；[CODE: backend/apps/cyber/jobs.py:16-46] |
| MOD-468 审计基础 | `AuditLog` 字段、`AuditService.record` 白名单与管理员查询接口 | [CODE: backend/apps/core/models.py:6-27]；[CODE: backend/apps/core/audit.py:10-34,66-82]；[CODE: backend/apps/core/views.py:26-41]；[CODE: backend/apps/core/urls.py:9] |
| MOD-467 鉴权/错误体 | `IsAdmin` 与统一 `ApiError`/`NotFound` | [CODE: backend/apps/core/permissions.py:19-25]；[CODE: backend/apps/core/errors.py:6-22] |
| MOD-466 并发串行化 | `capacity_lock()` 单行锁（`CyberCapacity`） | [CODE: backend/apps/cyber/jobs.py:192-193]；[CODE: backend/apps/cyber/models.py:13-15] |
