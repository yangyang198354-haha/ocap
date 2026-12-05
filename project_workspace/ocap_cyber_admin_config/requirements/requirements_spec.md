<file_header>
  <author_agent>requirement-analyst</author_agent>
  <timestamp>2026-12-05T12:05:33.2955209+08:00</timestamp>
  <project_name>ocap_cyber_admin_config</project_name>
  <version>1.0.0</version>
  <input_files>
    <file>../ocap_cyber_agent/requirements/requirements_spec.md</file>
    <file>../../backend/apps/cyber/conf.py</file>
    <file>../../backend/apps/cyber/providers.py</file>
    <file>../../backend/apps/cyber/views.py</file>
    <file>../../frontend/src/layout/menus.js</file>
    <file>../../frontend/src/router/index.js</file>
    <file>../../frontend/src/admin/Cyber.vue</file>
  </input_files>
  <phase>PHASE_01</phase>
  <status>APPROVED</status>
</file_header>

## 执行摘要

用户原话：“所有关于cyber 供应方的链接和key 在管理后台配置.在管理后台导航栏加项“赛博” 里面可以配置。还可以对相应业主进行重启生效”。PM 理解“相应业主”为“相应服务”笔误（重启 ocap-cyber-worker / ocap-backend 使配置生效）；如理解有误待用户纠正（见待确认推断项 I-03）。

本专题为 INCREMENTAL，基线为已部署的 ocap_cyber_agent（revision 4b2127f，GROUP_A–D/E1 已 APPROVED，E2 已部署待验收）。目标：把赛博供应方配置从目标机 `worker.env` 手动编辑，迁移为管理后台 UI 配置（持久化到 ocap 独立数据库），并在后台“赛博”导航内提供配置页与“重启生效”操作。

共 9 条功能、3 条非功能；2 条 [INFERRED]（密钥脱敏展示、重启受理时限），2 ÷ 12 = 16.7%，低于画像 20% 上限。优先级默认规则：用户明确提到的功能为 Must Have，其余建议为 Should Have；本批 8 条功能 + 3 条非功能为 Must Have，1 条建议为 Should Have。所有条目相对基线为新增或变更，不重开已批准的赛博产物。

## 决策记录（2026-12-05，来源：用户答复 PM 澄清）

| 问题 | 用户决策 | 受影响位置 |
|---|---|---|
| Q1 配置存储 | 数据库新表：供应方连接/密钥与容量参数持久化到 ocap 独立库；provider_config 改读库，供应方密钥改后立即生效，容量改后重启生效 | REQ-FUNC-440/442、C-431 |
| Q2 重启机制 | 免密 sudo 限定命令：测试机为服务运行用户配 sudoers，仅允许 NOPASSWD 执行 `systemctl restart ocap-cyber-worker` / `ocap-backend`；后端调用、写审计、防抖 | REQ-FUNC-443/445/448、C-432、REQ-NFUNC-98 |
| Q3 权限 | 所有管理员（IsAdmin）可见可操作供应方配置与重启，与现有赛博管理页一致 | REQ-FUNC-447 |
| Q4 推进 | 新专题 ocap_cyber_admin_config 走 A→B→C→D→E1→E2 全流程并部署测试环境；E2 部署需用户本轮单独授权 | 全专题 |

## 现有系统基线

| 事实 | 证据 |
|---|---|
| 赛博供应方配置当前来自环境变量，`provider_config(kind)` 每次调用读 `CYBER_<KIND>_BASE_URL/API_KEY/MODEL` | `backend/apps/cyber/conf.py:22-24` |
| 供应方主机白名单 `CYBER_PROVIDER_HOSTS` 在每次请求时读取 | `backend/apps/cyber/providers.py:41` |
| 容量参数 `CYBER_MAX_FILE_BYTES/MAX_CHUNKS/MAX_QUEUED` 在模块导入时读取一次，改后需重启进程 | `backend/apps/cyber/conf.py:17-19` |
| 管理端赛博接口用 `IsAdmin` 鉴权 | `backend/apps/cyber/views.py:64`（Documents）、`:324`（Audits）、`:358`（Review） |
| 后台导航已有 `admin.cyber` 项“赛博知识与审计”→ `/admin/cyber` → `Cyber.vue`（仅资料 CRUD + 问答审计，无供应方配置 / 重启） | `frontend/src/layout/menus.js:82`、`frontend/src/router/index.js:80`、`frontend/src/admin/Cyber.vue` |
| 供应方未配置时问答 / 上传 / ASR 返回 503（现有设计，不崩溃） | 部署验证 V-09 记录；`backend/apps/cyber/providers.py` 缺配置即报错 |
| 与 Freeark 共存：不得占用其端口 / 服务 / 目录 / 数据库；ocap 用独立 MySQL 库 `ocap` | 画像 P7、P8 |

## 功能需求

| ID | 系统应当 | 来源 | 优先级 | 增量类型 |
|---|---|---|---|---|
| REQ-FUNC-440 | 管理员在管理后台“赛博”中查看与编辑赛博供应方配置：供应方主机白名单，以及 LLM、EMBED、ASR、OCR 四类供应方各自的 base_url、api_key、model；保存后持久化 | 用户：“所有关于cyber 供应方的链接和key 在管理后台配置”；澄清 Q1/Q3；基线 `conf.py:22-24`、`providers.py:41` | Must Have | 新增 |
| REQ-FUNC-441 | 管理后台导航栏“赛博”项下提供供应方配置入口（页面或子页），管理员可进入配置；现有“赛博知识与审计”（资料 CRUD 与问答审计）入口保留不变 | 用户：“在管理后台导航栏加项赛博 里面可以配置”；基线 `menus.js:82` 已有 `admin.cyber` | Must Have | 变更（`admin.cyber` 由单页扩展为含供应方配置子项） |
| REQ-FUNC-442 | 供应方配置保存后，后端与 worker 读取持久化配置；供应方主机白名单与四类供应方的 base_url / api_key / model 变更后，对新请求与新任务立即生效，无需重启服务 | 澄清 Q1（`provider_config` 改读持久化配置）；基线 `providers.py` 每次请求调 `provider_config` | Must Have | 变更（配置来源：环境变量 → 持久化存储） |
| REQ-FUNC-443 | 管理员可在管理后台触发“重启生效”，重启赛博 worker 与后端服务，使容量参数等需重启的配置生效；操作后显示受理结果与服务状态 | 用户：“重启生效”；澄清 Q2 | Must Have | 新增 |
| REQ-FUNC-444 | 供应方 api_key 在管理后台展示时脱敏（不回显明文，仅显示掩码或末几位），编辑时可重新输入；保存、传输与日志中不出现明文密钥 | [INFERRED] 为密钥安全而建议，需用户确认 | Should Have | 新增 |
| REQ-FUNC-445 | 供应方配置的每次变更与每次重启操作写入审计日志（操作人、时间、变更项、重启目标与结果），仅管理员可查 | 澄清 Q2（写审计）；基线 `apps/cyber/audit.py` 现有审计模式 | Must Have | 新增 |
| REQ-FUNC-446 | 供应方未配置（缺 base_url 或 api_key 或白名单为空）时，赛博问答、上传解析、ASR、OCR 返回 503 且不崩溃；管理后台供应方配置页显示“未配置”状态 | 基线现有行为（部署验证 V-09）；配置迁移后须保持降级 | Must Have | 继承（行为保持，配置来源变更） |
| REQ-FUNC-447 | 仅管理员（IsAdmin）可访问供应方配置页、调用配置保存与重启接口；非管理员调用接口返回 403，前端不显示配置入口与重启按钮 | 澄清 Q3；基线 `views.py:64` IsAdmin 模式 | Must Have | 新增 |
| REQ-FUNC-448 | 重启操作有防抖 / 冷却：短时间内重复点击不重复触发重启；重启执行失败时返回错误信息，不显示操作成功 | 澄清 Q2（防抖）；[INFERRED] 操作可靠性 | Must Have | 新增 |

## 非功能需求

| ID | 系统应当／验收口径 | 来源 | 优先级 | 增量类型 |
|---|---|---|---|---|
| REQ-NFUNC-98 | 供应方配置接口与重启接口仅管理员可用；api_key 字段不写入应用日志、不回显明文；重启通过限定 sudo 命令执行，不授予通用 root 权限、不执行任意 shell | 澄清 Q2/Q3；协议 §L；安全 | Must Have | 新增 |
| REQ-NFUNC-99 | 供应方密钥 / 白名单变更后对下一个新请求即生效（即时）；重启操作应在 60 秒内返回受理结果（服务实际启动由 systemd 负责，后台可轮询活跃状态）[60 秒为 INFERRED] | 澄清 Q1；[INFERRED] 时限建议需确认 | Must Have | 新增 |
| REQ-NFUNC-100 | 不破坏与 Freeark 的共存：重启仅限 `ocap-cyber-worker` 与 `ocap-backend`，不得重启或影响 Freeark 服务；配置持久化在 ocap 独立数据库，不写入 Freeark 配置或共享文件 | 画像 P7、P8；澄清 Q1 | Must Have | 新增 |

## 约束

- C-431：供应方配置持久化在 ocap 独立数据库（MySQL 库 `ocap`），与 Freeark 数据隔离；密钥不得写入 Freeark 配置或目标机共享明文文件（`CYBER_PRIVATE_ROOT` 等部署路径仍走环境变量，不进 UI 配置）—— 来源：澄清 Q1；画像 P7。
- C-432：重启只允许 `systemctl restart ocap-cyber-worker` 与 `systemctl restart ocap-backend`（或等价的限定命令），通过目标机 sudoers 免密且仅限该命令；不得执行任意 shell 或授予通用 sudo —— 来源：澄清 Q2；安全。
- C-433：本批编号接续全仓已有最大值且不复用：REQ-FUNC 从 440、REQ-NFUNC 从 98、US 从 419、AC 从 443（US 号 +24 偏移，与 cyber 批一致）、C 从 431 起；避免 CI 编号断言 TC-INT-478（REQ/US/AC 定义行零重复）与 TC-INT-480（C-NN 除已知两组外零重复）失败 —— 来源：记忆 P-PM-006；全仓规格扫描（全局最大 C=430、AC=442、FUNC=439、NFUNC=97、US=418）。
- C-434：供应方 api_key 等敏感值在任何文档、日志、汇报、审计展示中以 `[REDACTED]` 或掩码表示，不得出现真实值 —— 来源：协议 §L；安全。

## 超出范围（Won't Have，不占 REQ-FUNC 编号，不写用户故事与 AC）

- 多套供应方配置切换或按环境隔离：仅一套生效配置（用户未要求）。
- 在小程序提供供应方配置入口：仅管理后台 Web（用户明确“管理后台”）。
- 自动探测供应方连通性 / 健康检查：仅保存配置，连通性在实际问答时验证（[INFERRED] 建议后续迭代）。
- 把 `CYBER_PRIVATE_ROOT` 等部署路径改为 UI 可配：保留环境变量。

## 待确认推断项

| ID | 推断内容 | 推断依据 | 需谁确认 |
|---|---|---|---|
| I-01 | 供应方 api_key 在 UI 脱敏展示、不回显明文（REQ-FUNC-444） | 密钥安全最佳实践；用户未明示 | 用户 |
| I-02 | 重启操作 60 秒内返回受理结果（REQ-NFUNC-99） | `systemctl restart` 通常秒级返回；用户未给阈值 | 用户 |
| I-03 | PM 理解“相应业主”为“相应服务”笔误 | 上下文为重启服务使配置生效 | 用户（如理解有误请纠正） |

## 开放问题

- 容量参数（`MAX_FILE_BYTES` / `MAX_CHUNKS` / `MAX_QUEUED`）的可配置上下限是否沿用当前 10 MiB / 5000 / 20，还是允许管理员调整？（Q1 已确认容量进 UI 可配，上限值待设计阶段定或沿用现状）
- 重启是否提供“仅重启 worker”与“重启 worker + backend”两个选项，还是单一按钮重启两者？（Q2 提到两个服务，交互形式待设计）
