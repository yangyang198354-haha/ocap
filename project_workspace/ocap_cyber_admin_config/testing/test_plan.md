<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-05T13:43:34+08:00</timestamp>
  <project_name>ocap_cyber_admin_config</project_name>
  <version>1.0.0</version>
  <input_files><file>requirements/user_stories.md</file><file>development/implementation_plan.md</file><file>development/code_review_report.md</file></input_files>
  <phase>PHASE_07</phase>
  <status>APPROVED</status>
</file_header>

## 测试策略

**被测改动（INCREMENTAL，在已部署 ocap_cyber_agent 之上）：**
- 后端：`CyberProviderSetting`（单行 id=1）+ `CyberConfigAudit` 两表与迁移 0002；`conf.get_provider_config` 改读 DB（5s 缓存 + env 回退）、容量常量 PEP 562 懒加载（重启生效）；`serializers`（掩码/校验）、`services`（白名单重启 + 状态探测 + 30s 冷却）、`views` 新增 3 端点（ProviderConfig GET/PUT、Restart POST、ServicesStatus GET，均 IsAdmin）、`providers._request` 未配置→503 降级。
- 前端：`cyberApi` +4 封装、`router` 子路由、`menus` “赛博”改父项 + “供应方配置”子项、新建 `CyberProviderConfig.vue`。

**范围 in scope：** 上述 4 个新端点的 API 契约、conf 读取/缓存/懒加载、services 重启/冷却/状态、密钥掩码与审计 [REDACTED]、权限边界、前后端契约（api.js ↔ 路由）、critical path 旅程。

**范围 out of scope：** 既有 ocap_cyber_agent 的问答/解析/风险旅程（不在本专题改动）；Freeark 共存服务（仅人工验证不被波及）；真实 LLM/ASR/OCR 网络调用（一律 mock）；生产环境。

**环境：**
- 本地 Windows 开发机：`backend/` 下 `python manage.py test <label> --settings=config.test_settings`（SQLite 内存库，按模型建表不执行迁移 → 迁移回填类 AC 转人工验证，M-TE-047）；Python 3.14、Django 6。
- 前端：`frontend/` 下 `npx vitest run`（GROUP_C 已全量 753 通过，本专题仅 4 个既有断言随契约演进更新，无新增前端用例）。
- Linux 测试机 192.168.31.51（免密 SSH，`backend/venv` 含 Django + pypdfium2）：用于复核 2 个本地环境性异常在 Linux 通过。注意：该机部署树为 backend-only（无 `frontend/` 源码、无 `project_workspace/` 文档），故全量套件中依赖前端源码/文档的契约与编号测试会因缺文件报错——属部署树环境产物，非本专题回归（详见 e2e 报告“全量回归”）。

**判定模式与阈值（INCREMENTAL = baseline 模式）：**
- 每层：新写用例 100% 通过 **且** 全量回归相对基线零新增失败 → 进入下一层。
- 单元 → 集成 → E2E → 全量回归，层间串行门控。
- 基线来源：本地全量 `1367 run / failures=1, errors=1, skipped=2`（2 项均为环境性：①本地缺 pypdfium2；②Windows spawn 不继承 monkeypatch），Linux 全量套件在完整 repo（D4）为 0 失败（ocap_cyber_agent 报告）。前端基线 753 通过。

## AC 映射

> 运行方式列：本项目非硬件项目（画像 P11 不适用），统一为“不适用”。级别 U=单元 / I=集成 / E=E2E。现有=已有用例覆盖（未新写）。

| AC | 用例 ID | 级别 | 现有/新写 | 位置（文件::类::方法） | 前置 | 动作 | 预期 | 测试数据 |
|---|---|---|---|---|---|---|---|---|
| AC-443-01 | TC-INT-PC-001, TC-INT-PC-002, TC-UNIT-PC-002 | I/U | 新写 | test_cyber_provider_config_api.py / test_cyber_provider_config.py | 管理员登录 | GET/PUT 配置 | 200；掩码回显无明文 | FULL_CFG |
| AC-443-01（前端渲染） | layout/theme QA spec（既有） | — | 现有 | frontend/tests/**（页面计数 20、菜单文案） | — | 渲染扫描 | “赛博”父项 + 供应方配置页可达 | — |
| AC-443-02 | TC-INT-PC-002, TC-INT-PC-003, TC-E2E-PC-001 | I/E | 新写 | 同上 + test_cyber_admin_config_journey.py | 已存配置 | PUT 保存 / 空 api_key | 持久化；空串不擦除；写审计 | FULL_CFG |
| AC-443-03 | TC-INT-PC-008, TC-E2E-PC-003 | I/E | 新写 | 同上 | 普通用户令牌 | GET/PUT/restart/status | 403；配置未变更 | FULL_CFG |
| AC-443-04 | TC-UNIT-PC-003, TC-UNIT-PC-006, TC-INT-PC-004/005/006 | U/I | 新写 | test_cyber_provider_config.py / test_cyber_provider_config_api.py | — | 非法 url / 越界容量 / 非对象体 | 400 + code/details | 见用例 |
| AC-444-01 | TC-UNIT-PC-012, TC-E2E-PC-001 | U/E | 新写 | 同上 | PUT 后同进程未重启 | 读 provider_config | 读到新密钥（≤5s 缓存失效） | FULL_CFG |
| AC-444-02 | TC-E2E-PC-001 | E | 新写 | journey | PUT 后 | 断言进程未重启仍读新值 | 即时生效无残留 | FULL_CFG |
| AC-445-01 | TC-UNIT-PC-007/010, TC-INT-PC-010/014, TC-E2E-PC-001/002 | U/I/E | 新写 | 三文件 | mock subprocess | POST 重启 / GET 状态 / 容量改后清缓存 | 202；200 active；容量重启后生效（人工 M-02） | — |
| AC-445-02 | TC-UNIT-PC-008, TC-INT-PC-012 | U/I | 新写 | 同上 | mock 抛 ApiError | POST 重启 | 500；ACCEPTED+FAILED 审计 | — |
| AC-445-03 | TC-UNIT-PC-016, TC-INT-PC-011 | U/I | 新写 | 同上 | 已存在 ACCEPTED 审计 | 30s 内重复 POST | 429 + retry_after | — |
| AC-446-01 | TC-UNIT-PC-001/002, TC-INT-PC-002 | U/I | 新写 | 同上 | — | mask/serialize | 掩码正确、无明文 | FULL_CFG |
| AC-446-02 | TC-INT-PC-002, TC-E2E-PC-001 | I/E | 新写 | 同上 | 保存/重启后 | 查审计 detail | 无 api_key 明文，含 [REDACTED] | FULL_CFG |
| AC-447-01 | TC-INT-PC-002/007, TC-E2E-PC-001 | I/E | 新写 | 同上 | 保存成功 | 查 CyberConfigAudit | SAVE_CONFIG/SUCCESS；[REDACTED] | FULL_CFG |
| AC-447-02 | TC-INT-PC-010/011/012, TC-E2E-PC-001 | I/E | 新写 | 同上 | 重启受理/失败 | 查审计 | ACCEPTED / FAILED 行 | — |
| AC-447-03 | 既有 Audits 端点测试（IsAdmin） | — | 现有 | tests/** 既有 cyber audit 用例 | — | 非管理员查审计 | 403（本专题未新增审计读端点，沿用既有） | — |
| AC-448-01 | TC-UNIT-PC-011/013/015, TC-INT-PC-001 | U/I | 新写 | 同上 | 未配置 | 调 providers / GET 配置 | PROVIDER_NOT_CONFIGURED→503；configured=False | — |
| AC-448-02 | TC-UNIT-PC-013, TC-E2E-PC-001 | U/E | 新写 | 同上 | 四类齐全 | is_configured | True（不再 503） | FULL_CFG |
| AC-449-01 | 既有 layout/menu 前端 spec（非管理员不见 admin 导航） | — | 现有 | frontend/tests/** | — | 非管理员渲染 | 无“赛博→供应方配置”入口 | — |
| AC-449-02 | TC-INT-PC-008, TC-E2E-PC-003 | I/E | 新写 | 同上 | 普通用户 | 直接调接口 | 403；无变更无审计 | FULL_CFG |
| AC-449-03 | TC-UNIT-PC-009, TC-INT-PC-013 | U/I | 新写 | 同上 | target=freeark/非法 | POST 重启 | 400 INVALID_TARGET；不调 sudo（Freeark 不波及=人工 M-03） | — |
| 契约（M-TE-010） | TC-INT-PC-015 | I | 新写 | test_cyber_provider_config_api.py | — | 解析 frontend api.js cyberApi | 4 调用均解析到对应视图 | — |

## 测试数据需求
- `FULL_CFG`：四类供应方（LLM/EMBED/ASR/OCR）base_url+api_key+model + hosts + capacity，构造于测试文件顶部；api_key 为虚构字符串，非真实凭据。
- 管理员/普通用户令牌：`tests/support.py` `ApiTestBase.make_admin/make_user` 工厂生成，SQLite 内存库隔离。
- `[DATA_REQUIRED]`：无（不依赖外部 golden data 或真实供应方）。

## 不可测项（自动化不可覆盖 → 转人工验证清单，见 e2e 报告）

| AC / 项 | 原因 |
|---|---|
| 迁移 0002 在真实 MySQL 建表与索引 | config.test_settings 按模型直建表、不执行迁移（M-TE-047）；须部署后对测试库实跑 `migrate` 验证 → M-01 |
| AC-445-01 真实重启（sudo 包装脚本 + 60s 受理 + 容量重启后生效） | 自动化 mock 了 subprocess；真实 systemctl/sudo 须在测试机验证 → M-02、M-04 |
| AC-449-03 Freeark 共存服务（uvicorn/nginx/frpc）重启后仍 active | 需测试机共存的 live 服务 → M-03 |
| AC-443-01 / AC-446-01 前端视觉（掩码输入框、容量 MiB 显示、冷却倒计时按钮） | jsdom 主题扫描覆盖结构与合规，像素级视觉为人工 → M-05 |

## 故事覆盖核对（每个 Must Have 故事一行，无空行）

| Must Have US | 用例 ID（已执行/映射） | 层 |
|---|---|---|
| US-419 供应方配置查看与编辑 | TC-INT-PC-001/002/003, TC-E2E-PC-001, TC-UNIT-PC-002 | I/E/U |
| US-420 供应方配置即时生效 | TC-UNIT-PC-012, TC-E2E-PC-001 | U/E |
| US-421 重启服务生效 | TC-INT-PC-010/011/012/014, TC-E2E-PC-001/002, TC-UNIT-PC-007/008/009/010/016 | I/E/U |
| US-423 配置与重启审计 | TC-INT-PC-002/007/010/011/012, TC-E2E-PC-001 | I/E |
| US-424 未配置降级与状态展示 | TC-UNIT-PC-011/013/015, TC-INT-PC-001, TC-E2E-PC-001 | U/I/E |
| US-425 权限边界与 Freeark 隔离 | TC-INT-PC-008/009/013, TC-E2E-PC-003, TC-UNIT-PC-009（+人工 M-03） | I/E/U |

> Should Have US-422（密钥脱敏）：由 TC-UNIT-PC-001/002、TC-INT-PC-002、TC-E2E-PC-001 覆盖，不计入 critical path 分母。
