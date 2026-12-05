<file_header>
  <author_agent>requirement-analyst</author_agent>
  <timestamp>2026-12-05T12:05:33.2955209+08:00</timestamp>
  <project_name>ocap_cyber_admin_config</project_name>
  <version>1.0.0</version>
  <input_files><file>requirements/requirements_spec.md</file></input_files>
  <phase>PHASE_02</phase>
  <status>APPROVED</status>
</file_header>

编号说明：本批 AC 独立续号，US 号 +24 偏移作为 AC 前缀（与 cyber 批一致，避免与全仓已有 AC 冲突）：US-419 对应 AC-443-nn，依次至 US-425 对应 AC-449-nn。全局最大 AC=442，故 443 起为空闲；US 从 419 起（全局最大 US=418）。

## 角色 × 功能矩阵

| 角色 | 供应方配置 | 配置即时生效 | 重启生效 | 密钥与审计安全 | 未配置降级 |
|---|---|---|---|---|---|
| 后台管理员（IsAdmin） | US-419（查看/编辑）、US-422（脱敏） | US-420 | US-421、US-425-03（不影响 Freeark） | US-422、US-423 | US-424（查看未配置状态） |
| 非管理员 / 普通注册用户 | 不可见入口、接口 403（US-419-03、US-425-02） | 不涉及 | 不可操作（US-425-02） | 不可查审计（US-423-03） | 不涉及 |
| 获准前台问答用户 | 不涉及（配置为后台能力） | 受益于配置即时生效（US-420） | 受益于容量重启生效（US-421） | 不涉及 | 收到 503 降级（US-424） |

“管理员”统一指满足后台 `IsAdmin` 的账号（与现有赛博管理页 Documents/Audits/Review 一致，见 `backend/apps/cyber/views.py:64`）。故事点均为 [ESTIMATE] 相对估算，不承诺工期。REQ-FUNC-444（密钥脱敏）为 [INFERRED] 建议（Should Have），其余为 Must Have。

## 用户故事

### US-419：供应方配置查看与编辑
- 故事：As a 后台管理员, I want to 在管理后台“赛博”里查看和编辑供应方连接与密钥, so that 不用登录服务器改文件就能配置赛博所用的 AI 服务。
- 关联：REQ-FUNC-440、REQ-FUNC-441、REQ-FUNC-447；Must Have；5 [ESTIMATE]。
- AC-443-01：Given 管理员已登录后台且供应方配置已存在 / When 进入“赛博 → 供应方配置”页 / Then 页面显示供应方主机白名单与 LLM、EMBED、ASR、OCR 四类的 base_url、model 字段当前值；api_key 不显示明文（REQ-FUNC-444 生效时显示掩码，否则为空占位）。
- AC-443-02：Given 管理员修改任一供应方字段并提交保存 / When 保存请求成功返回 / Then 配置持久化，再次进入页面显示保存后的值，且保存操作写入审计（见 US-423）。
- AC-443-03：Given 未登录或非管理员账号 / When 访问供应方配置页或直接调用保存接口 / Then 前端不显示该入口，接口返回 403，配置未变更。
- AC-443-04：Given 某供应方必填字段（base_url 或 api_key）留空 / When 提交保存 / Then 校验失败并提示具体字段，不写入空配置。

### US-420：供应方配置即时生效
- 故事：As a 后台管理员, I want to 改完供应方密钥后立刻对新请求生效, so that 切换供应方或更新密钥不必重启服务。
- 关联：REQ-FUNC-442、REQ-NFUNC-99；Must Have；3 [ESTIMATE]。
- AC-444-01：Given 供应方 api_key 或 base_url 已变更并保存成功 / When 发起下一个赛博问答或上传解析请求 / Then 该请求使用新保存的配置，不使用旧环境变量值，且服务进程未重启。
- AC-444-02：Given 配置变更保存成功 / When 立即检查 worker 与 backend 进程未重启 / Then 新请求仍读取到新配置（即时生效），不出现旧配置残留。

### US-421：重启服务生效
- 故事：As a 后台管理员, I want to 在后台点“重启生效”重启赛博服务, so that 容量参数等需重启的配置改动生效，而不必登录服务器。
- 关联：REQ-FUNC-443、REQ-FUNC-448、REQ-NFUNC-99；Must Have；5 [ESTIMATE]。
- AC-445-01：Given 管理员在供应方配置页点击“重启生效” / When 重启请求被受理 / Then 在 60 秒内返回受理结果，并显示 ocap-cyber-worker 与 ocap-backend 的活跃状态；容量参数新值在重启完成后对新请求生效。
- AC-445-02：Given 重启执行失败（如 sudo 被拒、服务启动失败） / When 点击重启 / Then 返回错误信息，页面不显示“重启成功”，且该失败写入审计（见 US-423）。
- AC-445-03：Given 距上次成功受理重启不足冷却时间 / When 重复点击“重启生效” / Then 不重复触发重启，提示操作过于频繁。

### US-422：密钥脱敏与传输安全
- 故事：As a 后台管理员, I want api_key 不在界面和日志里明文出现, so that 密钥不会被旁观或日志泄露。
- 关联：REQ-FUNC-444、REQ-NFUNC-98；Should Have（[INFERRED] 建议）；3 [ESTIMATE]。
- AC-446-01：Given 供应方 api_key 已配置非空 / When 管理员查看供应方配置页 / Then api_key 输入框显示掩码（如保留末 4 位，其余以 `*` 替代），不回显完整明文。
- AC-446-02：Given 发生配置保存或重启操作 / When 查看应用日志与审计记录 / Then 其中不出现 api_key 明文（以 `[REDACTED]` 或掩码替代）。

### US-423：配置与重启审计
- 故事：As a 后台管理员, I want 供应方配置变更和重启操作都被记录, so that 事后可追溯谁在何时改了什么、重启了什么。
- 关联：REQ-FUNC-445；Must Have；3 [ESTIMATE]。
- AC-447-01：Given 管理员保存供应方配置 / When 保存成功 / Then 审计日志新增一条记录，含操作人、时间、变更的字段名；api_key 的值记为 `[REDACTED]`，不记明文。
- AC-447-02：Given 管理员触发重启 / When 重启受理完成（成功或失败） / Then 审计日志新增一条记录，含操作人、时间、重启目标（worker/backend）与结果。
- AC-447-03：Given 非管理员 / When 请求供应方配置或重启的审计记录 / Then 被拒绝（仅管理员可查），不泄露操作记录。

### US-424：未配置降级与状态展示
- 故事：As a 后台管理员, I want 供应方没配好时系统明确降级并提示, so that 不会静默失败或崩溃。
- 关联：REQ-FUNC-446；Must Have；2 [ESTIMATE]。
- AC-448-01：Given 供应方未配置（base_url 或 api_key 为空，或白名单为空） / When 发起赛博问答或上传解析 / Then 接口返回 503 且进程不崩溃；供应方配置页显示“未配置”状态标识。
- AC-448-02：Given 供应方配置完整（四类供应方 base_url/api_key/model 与白名单均非空） / When 发起赛博问答 / Then 不返回 503，按正常流程受理（供应方实际网络可达性不在此断言）。

### US-425：权限边界与 Freeark 隔离
- 故事：As a 系统运维者, I want 只有管理员能配置和重启，且重启不波及 Freeark, so that 敏感操作受控且共存服务不受影响。
- 关联：REQ-FUNC-447、REQ-NFUNC-100；Must Have；3 [ESTIMATE]。
- AC-449-01：Given 非管理员（普通注册用户）已登录 / When 查看管理后台导航 / Then 不出现“赛博 → 供应方配置”入口与“重启生效”按钮。
- AC-449-02：Given 非管理员 / When 直接调用供应方配置保存接口或重启接口 / Then 返回 403，配置未变更、服务未重启。
- AC-449-03：Given 管理员触发重启 / When 重启执行 / Then 仅重启 ocap-cyber-worker 与 ocap-backend；Freeark 的 uvicorn、nginx、frpc 服务状态不受影响（仍为 active）。

## 汇总

| 优先级 | 故事数 | 故事点合计 |
|---|---|---|
| Must Have | 6（US-419/420/421/423/424/425） | 21 |
| Should Have | 1（US-422，[INFERRED] 建议） | 3 |
| 合计 | 7 | 24 |

AC 共 19 条（AC-443-01～04、AC-444-01～02、AC-445-01～03、AC-446-01～02、AC-447-01～03、AC-448-01～02、AC-449-01～03），覆盖 9 条功能需求与 3 条非功能需求。
