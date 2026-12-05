<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-05T12:15:39.0763155+08:00</timestamp>
  <project_name>ocap_cyber_admin_config</project_name>
  <version>1.0.0</version>
  <input_files>
    <file>requirements/requirements_spec.md</file>
    <file>requirements/user_stories.md</file>
    <file>architecture/architecture_design.md</file>
    <file>../ocap_cyber_agent/architecture/module_design.md</file>
  </input_files>
  <phase>PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

## 模块总览

增量修改现有 `backend/apps/cyber/` 与 `frontend/src/`；新增文件均在对应既有目录内，不新建 app、不改其他 app 迁移。续号：MOD 从 407、IFC 从 418（承接 ocap_cyber_agent 的 MOD-401~406 / IFC-401~417）。

| MOD | 名称 | 文件（新建/修改） | 职责 | 覆盖需求/US | 依赖 |
|---|---|---|---|---|---|
| MOD-407 | 供应方配置存储与读取 | 修改 `backend/apps/cyber/models.py`（新增 2 模型）、`conf.py`、`providers.py`；新建 `backend/apps/cyber/migrations/0002_provider_config.py` | 数据库持久化配置；`provider_config`/容量改读 DB 带 env 回退与短缓存；密钥掩码工具 | REQ-FUNC-440/442/444/446/98；US-419/420/422/424 | MOD-404（既有模型/conf） |
| MOD-408 | 管理端供应方配置 API | 修改 `backend/apps/cyber/urls.py`、`views.py`（新增视图）、`serializers.py`（新增序列化器）；修改 `backend/config/urls.py`（仅在需改前缀时，实际前缀不变） | GET/PUT 供应方配置（掩码读、空白保持写）、字段校验、未配置状态、写审计 | REQ-FUNC-440/441/446/447/98；US-419/422/424/425 | MOD-407、MOD-402（既有审计模式） |
| MOD-409 | 服务重启与状态 | 新建 `backend/apps/cyber/services.py`（`restart` 模块）；修改 `views.py`、`urls.py` | 触发限定重启（白名单脚本 + sudo）、防抖、状态查询、写审计 | REQ-FUNC-443/445/448/99/100；US-421/423/425 | MOD-407 |
| MOD-410 | 后台赛博配置页与导航 | 新建 `frontend/src/admin/CyberProviderConfig.vue`；修改 `frontend/src/router/index.js`、`frontend/src/layout/menus.js`、`frontend/src/shared/api.js`（新增封装） | 配置表单、掩码展示/替换、保存、重启按钮与状态轮询、导航子项与权限可见性 | REQ-FUNC-440/441/443/444/447；US-419/421/422/425 | MOD-408、MOD-409 |

## 模块详情与接口

沿用既有契约（`../ocap_cyber_agent/architecture/module_design.md`）：HTTP 前缀 `/api/v1/`，认证 `TokenAuthentication` Bearer header（`backend/apps/accounts/authentication.py:7`），错误 `ApiError`（`backend/apps/core/errors.py`），管理权限 `IsAdmin`（`backend/apps/core/permissions.py:19`，判断 `AdminAccount` + `is_active`，成员→403、未登录→401）。不得 URL 传 token。

类型定义（仅字段/签名，不含函数体）：
- `ProviderKind = Literal['LLM','EMBED','ASR','OCR']`
- `ProviderEntry: {base_url: str; api_key: str; model: str}`（内部；api_key 明文仅在服务端内存/DB，不输出）
- `ProviderEntryOut: {base_url: str; api_key_masked: str; model: str}`（输出；api_key_masked 为掩码，无值时为空串）
- `Capacity: {max_file_bytes: int; max_chunks: int; max_queued: int}`
- `ProviderConfigOut: {configured: bool; hosts: str; llm: ProviderEntryOut; embed: ProviderEntryOut; asr: ProviderEntryOut; ocr: ProviderEntryOut; capacity: Capacity}`
- `ProviderConfigIn: {hosts?: str; llm?: {base_url?: str; api_key?: str; model?: str}; embed?: {...}; asr?: {...}; ocr?: {...}; capacity?: {max_file_bytes?: int; max_chunks?: int; max_queued?: int}}`（所有字段可选；api_key 空/省略=保持）
- `RestartTarget = Literal['worker','all']`
- `ServiceStatus: {worker: {active: bool}; backend: {active: bool}}`

### MOD-407：存储与读取（内部 + 被 MOD-408/409 调用）
- IFC-422 `get_provider_config() -> ProviderConfigOut`（内部函数，读 DB 单行，缺行回退环境变量；短缓存 TTL 约 5 秒；DB 异常时回退 env，env 也无则返回空配置 → 上层 503）。鉴权：内部调用，不经 HTTP。输入校验：无（读操作）。
- IFC-423 `provider_config(kind: ProviderKind) -> ProviderEntry`（修改现有 `conf.py:22` 同名函数签名不变，内部改读 IFC-422 结果）。返回 `{base_url,api_key,model}`；任一为空视为未配置，由调用方抛 SERVICE_UNAVAILABLE。
- IFC-424 `mask_secret(value: str | None) -> str`（内部；`None`/空→`''`；否则保留末 4 位、其余替换为 `*`，最短掩码长度 ≥ 4）。
- 容量读取：修改 `conf.py` 的 `bounded_int` 调用，使其从 IFC-422 的 capacity 读取（进程启动时读一次 + 缓存）；DB/缓存未命中回退环境变量，保证首启动与未配置时行为不变。
- 缓存：进程内字典 + 时间戳，TTL 5 秒（[ASSUMPTION]），仅缓存读取、写操作后主动失效。worker 与 backend 各自独立缓存，故供应方变更对双方“下一次缓存过期后”即生效（≤5 秒），满足“即时生效”（REQ-NFUNC-99）。

### MOD-408：管理端配置 HTTP
| IFC | 方法路径 | 权限及请求 | 响应/校验 |
|---|---|---|---|
| IFC-418 | GET `/api/v1/admin/cyber/provider-config` | `IsAdmin`；无请求体 | 200 `ProviderConfigOut`；`configured`=四类供应方 base_url 与 api_key 均非空且 hosts 非空；api_key 永不返回明文（经 IFC-424）。非管理员→401/403。 |
| IFC-419 | PUT `/api/v1/admin/cyber/provider-config` | `IsAdmin`；`ProviderConfigIn`（JSON） | 200 返回保存后的 `ProviderConfigOut`。校验：base_url 非空时须以 `https://` 开头且长度 ≤ 2048；model ≤ 128；hosts ≤ 4096（逗号分隔）；capacity 范围见 ADR-409，越界→400 `{code:'INVALID_CAPACITY',...}`。api_key 空/省略=保持原值；非空=替换（长度 ≤ 1024）。保存后失效 IFC-422 缓存并写 `CyberConfigAudit`（api_key 记 `[REDACTED]`，不记明文）。任一字段非法→400，不落库。 |

输入校验与错误：非法 URL/越界容量→400；非管理员→403/401；保存成功→200。`configured` 计算：hosts 非空 且 四类均有 base_url 与 api_key（model 可为空但建议填写）。

### MOD-409：重启与状态 HTTP + 内部
| IFC | 方法路径 | 权限及请求 | 响应/校验 |
|---|---|---|---|
| IFC-420 | POST `/api/v1/admin/cyber/provider-config/restart` | `IsAdmin`；JSON `{target: RestartTarget}` | 202 `{accepted: true, target}`。防抖：距上次成功受理 < 30 秒→429 `{code:'RESTART_COOLDOWN', retry_after:秒}`。调用 IFC-425 触发后台重启；写 `CyberConfigAudit`（目标、受理结果）。target 非法→400。 |
| IFC-421 | GET `/api/v1/admin/cyber/services/status` | `IsAdmin`；无请求体 | 200 `ServiceStatus`；`active` 来自 `systemctl is-active <unit>`（`active`→true，其余→false）。无需 sudo。 |
- IFC-425 `restart_service(target: RestartTarget) -> None`（内部；`subprocess.run(['sudo','/usr/local/sbin/ocap-cyber-restart', target], timeout=10)`；脚本后台化故近瞬时返回；非 0 退出→记录失败审计并向上抛错使 IFC-420 返回 5xx，不显示成功）。鉴权：仅 IFC-420 调用；命令与参数白名单在脚本内强制，后端不拼接任意字符串。
- 防抖存储：`CyberConfigAudit` 最近一条 `action='RESTART'` 且 `result='ACCEPTED'` 的 `created_at`，或进程内缓存；冷却 30 秒（[ASSUMPTION]）。
- 目标机脚本契约（部署落地，非产品代码）：`/usr/local/sbin/ocap-cyber-restart` 接收单个参数 `worker` 或 `all`，白名单校验后：worker→后台 `systemctl restart ocap-cyber-worker`；all→后台依次重启 `ocap-cyber-worker` 与 `ocap-backend`；非法参数→退出 2。sudoers：`<运行用户> ALL=(root) NOPASSWD: /usr/local/sbin/ocap-cyber-restart`。

### MOD-410：前端页面与导航
- 路由：在 `frontend/src/router/index.js` 的 admin 子路由新增 `{ path: 'cyber/provider-config', component: () => import('@/admin/CyberProviderConfig.vue') }`（既有 `/admin/cyber` 不变，[router/index.js:80](file:///C:/Users/胖子熊/MyProject/ocap/frontend/src/router/index.js#L80)）。
- 菜单：修改 `frontend/src/layout/menus.js` 的 `ADMIN_MENU`，把 `admin.cyber` 由叶子项改为含 `children` 的父项：子项 1“知识与审计”→`/admin/cyber`（既有），子项 2“供应方配置”→`/admin/cyber/provider-config`（新增）。父项 label 可保持“赛博”或“赛博知识与审计”，子项 label 区分。沿用既有 `AdminLayout` 与 `visibleFor(roles)` 过滤（[menus.js:32-35](file:///C:/Users/胖子熊/MyProject/ocap/frontend/src/layout/menus.js#L32-L35)），仅 `isAdmin` 渲染整组。
- 页面 `CyberProviderConfig.vue`：进入时调 IFC-418 填充表单（api_key 显示掩码 + 占位“留空表示不修改”）；保存调 IFC-419，成功提示并刷新；展示“已配置/未配置”状态；提供“重启 Worker”与“重启全部”按钮调 IFC-420，成功后每 2 秒轮询 IFC-421 直到两个服务 active 或超时（约 60 秒），冷却时按钮禁用并显示倒计时。
- API 封装：在 `frontend/src/shared/api.js` 新增 `getCyberProviderConfig / putCyberProviderConfig / restartCyber / getCyberServicesStatus`，走既有 `request` 封装（`admin/Cyber.vue:6` 同模式），baseURL 不变。
- 鉴权：前端不另做权限判断，依赖后端 401/403 与菜单可见性；非管理员看不到入口，直链访问被后端拦截（US-425）。

## 数据迁移

新增 `backend/apps/cyber/migrations/0002_provider_config.py`，依赖 `0001_initial`（不得依赖其他 app）。新增两张表（均在 ocap 库，不动业务表）：

- `CyberProviderSetting`（单行配置，`id` 固定为 1 并在应用层/迁移中约束唯一）：`hosts: CharField(max_length=4096, blank=True)`、`llm_base_url/llm_api_key/llm_model`、`embed_*`、`asr_*`、`ocr_*`（base_url `CharField(2048)`、api_key `CharField(1024)`、model `CharField(128)`，均 `blank=True, default=''`）、`max_file_bytes/max_chunks/max_queued: IntegerField`（默认 10485760/5000/20，见 ADR-409）、`updated_by: FK AdminAccount(null=True)`、`updated_at`。api_key 以明文存 DB（与现有 env 明文同级别；[ASSUMPTION] 不在本专题做静态加密，如要求加密见开放问题）。
- `CyberConfigAudit`：`actor: FK AdminAccount`、`action: CharField(32)`（`SAVE_CONFIG`/`RESTART`）、`target: CharField(16, blank=True)`、`result: CharField(16)`（`ACCEPTED`/`SUCCESS`/`FAILED`）、`detail: TextField(blank=True)`（字段名清单，api_key 记 `[REDACTED]`）、`created_at`。索引：`(action, created_at)`。

迁移可逆：删表（`RemoveModel`），回退丢供应方配置与审计；回退前先停 worker 与入口。不做“把现有 env 密钥自动迁入 DB”的数据迁移（安全：不自动搬运明文密钥；由管理员经 UI 录入，env 保留回退）。

## 受影响的运行单元 / 构建

- `ocap-backend`：重启（加载新代码 + 应用 0002 迁移）；需能 sudo 调用白名单脚本（目标机配置）。
- `ocap-cyber-worker`：重启（读取新 conf 逻辑；容量变更也靠此）。
- Web 前端：重新构建并原子发布（新增路由/页面/菜单）。
- 目标机一次性：部署 `/usr/local/sbin/ocap-cyber-restart` 脚本与 sudoers 规则（E2 落地，回滚时移除）。
- 不影响：Freeark 的 uvicorn/nginx/frpc、其端口/目录/配置/数据库；小程序无改动（供应方配置仅后台 Web）。

## 需求覆盖表

| REQ | US | MOD |
|---|---|---|
| REQ-FUNC-440 | US-419 | MOD-407 / MOD-408 / MOD-410 |
| REQ-FUNC-441 | US-419 | MOD-410 |
| REQ-FUNC-442 | US-420 | MOD-407 |
| REQ-FUNC-443 | US-421 | MOD-409 / MOD-410 |
| REQ-FUNC-444 | US-422 | MOD-407 / MOD-408 / MOD-410 |
| REQ-FUNC-445 | US-423 | MOD-408 / MOD-409 |
| REQ-FUNC-446 | US-424 | MOD-407 / MOD-408 |
| REQ-FUNC-447 | US-419/425 | MOD-408 / MOD-409 / MOD-410 |
| REQ-FUNC-448 | US-421 | MOD-409 |
| REQ-NFUNC-98 | US-422 | MOD-407 / MOD-408 / MOD-409 |
| REQ-NFUNC-99 | US-420/421 | MOD-407 / MOD-409 |
| REQ-NFUNC-100 | US-425 | MOD-409 |

## 依赖关系

MOD-410 →（IFC-418/419）MOD-408 →（IFC-422/423/424）MOD-407；MOD-410 →（IFC-420/421）MOD-409 →（IFC-422）MOD-407；MOD-408/MOD-409 写审计依赖 MOD-407 的 `CyberConfigAudit` 模型。已检查无循环依赖；MOD-407 不依赖前端/HTTP。

## 领域与外部依赖出处

画像 P11 = 无，本节不适用。引用的现有代码均已打开核对：
- 管理权限：[CODE: backend/apps/core/permissions.py:19]（IsAdmin，AdminAccount + is_active）
- 认证：[CODE: backend/apps/accounts/authentication.py:7]（Bearer TokenAuthentication）
- 现有配置读取：[CODE: backend/apps/cyber/conf.py:17-24]、[CODE: backend/apps/cyber/providers.py:41]
- 现有路由/菜单：[CODE: frontend/src/router/index.js:80]、[CODE: frontend/src/layout/menus.js:82]
- 现有 API 契约：承接 ../ocap_cyber_agent/architecture/module_design.md（IFC-401~417）
