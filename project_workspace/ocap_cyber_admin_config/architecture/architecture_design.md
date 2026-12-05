<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-05T12:15:39.0763155+08:00</timestamp>
  <project_name>ocap_cyber_admin_config</project_name>
  <version>1.0.0</version>
  <input_files>
    <file>requirements/requirements_spec.md</file>
    <file>requirements/user_stories.md</file>
    <file>../ocap_cyber_agent/architecture/architecture_design.md</file>
    <file>../ocap_cyber_agent/architecture/module_design.md</file>
  </input_files>
  <phase>PHASE_03,PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

## 架构概览

本专题为已部署 `ocap_cyber_agent`（A–D/E1 已 APPROVED，E2 已部署待验收）的增量：把赛博供应方配置（主机白名单 + LLM/EMBED/ASR/OCR 各自 base_url/api_key/model + 容量参数）从目标机 `worker.env` 手动编辑，迁移为管理后台 UI 配置并持久化到 ocap 独立数据库；在后台“赛博”导航内新增供应方配置页；提供“重启生效”操作。继承 ADR-401~404 与 MOD-401~406，仅做增量，不重开已批准产物。

关键质量属性：REQ-NFUNC-98（密钥不回显/不写日志、重启限定命令）、REQ-NFUNC-99（供应方密钥即时生效、重启 60 秒内受理）、REQ-NFUNC-100（不影响 Freeark）。PM 理解用户原话“相应业主”为“相应服务”笔误（重启 ocap-cyber-worker / ocap-backend），见开放问题 A-03。

## 部署视图

仅画像 P7 测试环境（192.168.31.51）：
- `ocap-backend`：新增供应方配置 GET/PUT 与重启/状态接口（`/api/v1/admin/cyber/...`），`IsAdmin` 鉴权；`conf.py`/`providers.py` 改读数据库配置（带环境变量回退）。
- `ocap-cyber-worker`：同一进程读取同一张配置表，供应方密钥变更即时生效，容量变更需重启。
- 数据：ocap MySQL 库新增 `cyber_provider_setting`（单行）与 `cyber_config_audit`（审计）表，与 Freeark 库隔离。
- 目标机一次性配置：新增白名单包装脚本 `/usr/local/sbin/ocap-cyber-restart` 与 sudoers 免密规则（仅允许该脚本）；由 E2 部署步骤落地并核验，Freeark 的 sudoers/服务/端口/目录不动。
- 无新增监听端口；重启仅作用于 `ocap-cyber-worker` 与 `ocap-backend`。

## ADR

### ADR-405：供应方配置从环境变量迁移到数据库
- Status: Proposed
- Type: constraint-driven
- Context: REQ-FUNC-440/442、澄清 Q1（用户决策=数据库新表）。现状：`backend/apps/cyber/conf.py:22-24` 的 `provider_config(kind)` 每次调用读 `CYBER_<KIND>_BASE_URL/API_KEY/MODEL`，`providers.py:41` 读 `CYBER_PROVIDER_HOSTS`，容量在 `conf.py:17-19` 导入时读一次。
- 被排除方案及约束来源：(a) 继续编辑目标机 `worker.env`——无 UI、需 SSH，不满足 REQ-FUNC-440/441；(b) 后台直接写 `worker.env` 文件再重启——后端需写文件权限、每次改密钥都必须重启、密钥明文落共享文件，违反 REQ-FUNC-442（即时生效）与 C-431；约束来源=用户 Q1 决策 + 协议 §L。
- Decision: 新增单行配置表持久化供应方连接/密钥与容量参数；`provider_config` 与容量读取改走“数据库优先、环境变量回退”（短时缓存）。供应方密钥/白名单变更对下一个请求即时生效；容量参数变更后由管理员点“重启生效”。环境变量保留作为未配置时的回退与首启动引导，保证未配置→503 的既有降级（REQ-FUNC-446）不变。
- Consequences: 正向：配置持久化不随重部署丢失、可审计、密钥即时切换；负向：需新增迁移与读取层；数据库成为供应方配置的权威源，DB 不可用时须优雅回退到 env 或 503（见 ADR-407 风险）。

### ADR-406：供应方密钥脱敏读 + 空白保持写
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-444（[INFERRED] 建议，门控条件默认采纳）、REQ-NFUNC-98。
- Options: A 完整回显 api_key 明文：实现最简，但界面/截屏/日志可泄露；B 读取返回掩码（保留末 4 位），写入时 api_key 为空/省略表示“保持不变”、非空表示替换：不泄露明文，编辑体验可接受；C 每次都要求重输全部密钥：最安全但可用性差。
- Decision: B。GET 永不返回 api_key 明文；PUT 时 api_key 字段为空或省略=不修改该密钥，非空=替换。日志与审计中 api_key 一律 `[REDACTED]`。
- Consequences: 正向：满足密钥不回显/不写日志；负向：前端需区分“未填写=保持”与“清空=置空”，契约需明确（本设计不支持通过 UI 清空已存密钥为非空之外的空值——如需清空走重置，见开放问题）。

### ADR-407：服务重启触发=白名单包装脚本 + 限定免密 sudo + 后台化
- Status: Proposed
- Type: constraint-driven
- Context: REQ-FUNC-443/448、REQ-NFUNC-99/100、澄清 Q2、约束 C-432。关键技术约束：若后端在请求线程内同步 `systemctl restart ocap-backend`，gunicorn 进程被杀会导致 HTTP 响应无法送达客户端。
- 被排除方案及约束来源：(a) 后端进程获通用 sudo 执行任意命令——违反 C-432；(b) 标记文件 + 特权 cron/systemd 路径单元轮询——更安全但实现与排障更重，用户 Q2 明确选免密 sudo 限定命令；(c) 不自动重启仅提示——不满足“一键生效”。
- Decision: 目标机新增白名单包装脚本 `/usr/local/sbin/ocap-cyber-restart <target>`（target ∈ {worker, all}，脚本内白名单校验后执行 `systemctl restart`，并将实际重启放到后台 `(sleep 1; systemctl restart ...) &` 后立即退出 0）；sudoers 仅允许服务运行用户 NOPASSWD 执行该脚本。后端 `restart_service(target)` 用 `subprocess` 调用 `sudo /usr/local/sbin/ocap-cyber-restart <target>`，设置短超时；因脚本立即返回，HTTP 响应可在后端自重启前送达。防抖：记录最近重启时间，冷却期内重复请求返回 429。每次重启写审计（操作人/目标/结果）。服务状态查询用 `systemctl is-active`（无需 sudo）。
- Consequences: 正向：限定命令防任意执行、后台化保证响应送达、防抖防误触；负向：需目标机一次性配置 sudoers 与脚本（由 E2 落地并回滚可移除）；web 进程具备重启自身与 worker 的能力，风险由 IsAdmin + 白名单脚本 + 审计三重约束缓解。

### ADR-408：后台“赛博”导航扩展为带子项的菜单
- Status: Proposed
- Type: decision
- Context: REQ-FUNC-441。现状：`frontend/src/layout/menus.js:82` 的 `ADMIN_MENU` 已有 `admin.cyber`（“赛博知识与审计”→`/admin/cyber`→`admin/Cyber.vue`），`frontend/src/router/index.js:80` 已注册该路由。
- Options: A 把供应方配置做成 `/admin/cyber` 页面内的 Tab：改动小，但无法深链、刷新丢失、与既有“知识与审计”单页耦合；B 新增子路由 `/admin/cyber/provider-config` + 新组件 `CyberProviderConfig.vue`，并把 `admin.cyber` 菜单扩展为含“知识与审计”“供应方配置”两个子项：路由/菜单/权限三者形成闭环（见项目召回经验），可深链、权限独立可见。
- Decision: B。沿用现有 `AdminLayout` 与 `ADMIN_MENU` 渲染机制；两个子项均仅 `IsAdmin` 可见（非管理员不渲染）；路由 meta 与菜单 label 一致。
- Consequences: 正向：入口可达、可深链、与现有页解耦；负向：需同步改路由注册、菜单数据源、（若有）权限过滤三处，遗漏任一处会出现“有页无入口”或“有入口 404”——开发与测试须覆盖三者闭环。

### ADR-409：容量参数上下限与默认值（ASSUMPTION）
- Status: Proposed
- Type: constraint-driven
- Context: 需求开放问题“容量参数可配置上下限是否沿用 10MiB/5000/20”。现状：`conf.py:17-19` 容量由环境变量注入，当前目标机值 10485760 / 5000 / 20；nginx `client_max_body_size` 实际为 60m（部署偏差 D-03）。
- Decision（[ASSUMPTION]，待用户确认）：UI 可配范围与默认——`max_file_bytes` ∈ [1048576 (1MiB), 62914560 (60MiB)]，默认 10485760（10MiB，不超 nginx 60m）；`max_chunks` ∈ [100, 20000]，默认 5000；`max_queued` ∈ [1, 100]，默认 20。越界保存返回 400。变更后需重启生效（容量在进程启动时读取）。
- Consequences: 正向：有界防误配、与 nginx 上限对齐避免 413；负向：上限为推断值，若用户需要更大上传须同步调整 nginx（C-431/部署偏差 D-03）。

## 开放问题 / ASSUMPTION
- A-01 [ASSUMPTION] 采纳 I-01：api_key 默认脱敏展示、不回显明文（ADR-406）。如用户要求明文可见，须在 C 前推翻并重新评估安全。
- A-02 [ASSUMPTION] 采纳 I-02：重启操作 60 秒内返回受理结果（ADR-407 后台化实际近瞬时返回）。
- A-03 [ASSUMPTION] PM 理解“相应业主”为“相应服务”笔误，重启目标=ocap-cyber-worker / ocap-backend。如理解有误，本专题范围与 ADR-407 需调整。
- A-04 [ASSUMPTION] 容量上下限见 ADR-409，待用户确认；“清空已存密钥”的 UI 动作暂不支持（仅支持替换），如需请提出。
- 供应方实际兼容性/连通性不在本专题保证范围（沿用 ADR-401 开放问题：未配置返回 503，兼容性需真实探针）。
