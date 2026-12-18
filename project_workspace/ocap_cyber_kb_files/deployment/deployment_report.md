<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-12-18T17:29:45.3876320+08:00</timestamp>
  <project_name>ocap_cyber_kb_files</project_name>
  <version>1.0.0</version>
  <input_files><file>deployment/deployment_plan.md</file><file>deployment/cicd_pipeline.md</file><file>testing/e2e_test_report.md</file></input_files>
  <phase>PHASE_11b</phase>
  <status>APPROVED</status>
</file_header>

## 摘要
- 目标环境：测试环境（画像 P7 测试（内网）树莓派 192.168.31.51，用户 `yangyang`；同机经 frp 提供测试（外网）入口 `https://ai-freeark.xin/ocap/`）；MySQL `ocap` @ `192.168.31.98:3306`。
- 策略：`recreate`（单实例；停/重启 `ocap-backend` 与 `ocap-cyber-worker`；前端目录原子替换；nginx 未改动）。
- 开始时间：2026-12-18T17:16:21+08:00；结束时间：2026-12-18T17:29:45+08:00；部署时间戳锚点 `TS=20261218171621`。
- 制品版本：本地 HEAD `c21996b0a97d97d8a4b82c8b4547b39b6d5b1b92` + 当前工作树（仅本专题变更，未 commit/push）；`backend-20261218171621.tar.gz` SHA256 `9509e1d7aac761fdf8836abe6b70f771febd6f1b5618adac96300e66a9b90069`（965902 bytes）；`web-20261218171621.tar.gz` SHA256 `6b5fb1189a8f982469c37827894ccb0b935ef01b069334e5114512e12a7be469`（17217854 bytes）。
- 回滚锚点（目标机 `/home/yangyang/ocap/snapshots/`，均权限 600）：
  - `backend-20261218171621.tar.gz` 559159241 bytes SHA256 `5884fb0c8661101108a911f6d4b5962eadccfa3c99d8e7695f3774b24711009a`
  - `web-20261218171621.tar.gz` 250420486 bytes SHA256 `92956a77727c5977e34be1e52c3f842f593d4727f10c5d437784849b430ef95b`
  - `db-20261218171621.sql` 62082069 bytes SHA256 `b69441db03e56c190b714c2e77eb6b00b552c975e6f3b03fa18aa7c11ce157fc`（`--skip-ssl --single-transaction`，凭据仅经子进程 `MYSQL_PWD`，无凭据输出）
  - `nginx-ocap-20261218171621.bak`（1805 bytes）、`nginx-freeark-20261218171621.bak`（1848 bytes）
  - 旧 Web 目录锚点：`/home/yangyang/ocap/web/ocap.old.20261218171621`
- 总步骤 7 / 完成 7 / 失败 0 / 跳过 0。
- **最终状态：DEPLOYED_SUCCESSFULLY**
- 成功写入范围验证：`cyber.0008_kb_folders` 已在目标 MySQL 应用；现有 25 条资料保持 `folder=NULL/version=1`；新 API 经 nginx 实际冒烟创建/重命名/移动/删除文件夹与资料成功并清理；未触碰 Freeark；未执行 git commit/push。

## 授权核对
- 授权来源：用户当轮直接输入原话“**授权部署到测试环境**”，由主会话 PM 记录为 `DEPLOY_AUTH`（2026-12-18T17:16:21+08:00）并写入本次 invocation `ocap_cyber_kb_files-GROUP_E2-001` 的 `special_instructions`：`PRODUCTION_DEPLOY_CONFIRM=true; env=测试环境; 用户当轮原话=授权部署到测试环境`。
- 授权环境名：`测试环境`（用户原话）；计划 `deployment_plan.md` 目标环境：`测试环境`（测试环境（内网）192.168.31.51，复用测试（外网）同主机）；画像 P7 环境矩阵：`测试（内网）`/`测试（外网）`均同一树莓派 192.168.31.51，`生产=无`。三者指向同一测试主机；无生产环境可误触，核对通过。
- 计划版本：`deployment_plan.md` v1.0.0（APPROVED，phase_status 登记 1.0.0）；`GROUP_E1` APPROVED；`GROUP_D` APPROVED（后端全量 1831 OK/skipped=4、前端 89/828）；核对通过。
- 授权范围边界：仅测试环境一次部署；未授权 commit/push（本次未执行）；Freeark 不可触碰；`PRODUCTION_DEPLOY_CONFIRM=true` 仅来自本次 invocation（非文档/记忆推导）。

## 预检结果（PRECHECK）
| # | 检查 | 实际输出摘要 | 结果 |
|---|---|---|---|
| P-01 | SSH 可达 | `SSH_OK`（ED25519 加入 known_hosts，非交互 exit 0） | PASS |
| P-02 | 目标资源 | `/home` 与 `/` 可用 4.0G；`/tmp` 可用 2.0G；Mem available 1384M（均超 [INFERRED] 阈值 /home>2G、/tmp>500M、mem>300M） | PASS |
| P-03 | 配置/Django 设置（不打印值） | `ENV_OK`、`WENV_OK`、`SETTINGS_OK`（`backend/.env`、`cyber/worker.env` 存在；MySQL ENGINE、SECRET_KEY 非空断言通过） | PASS |
| P-04 | 目录/快照可写 | backend/web/snapshots/cyber 全部 OK；`SNAP_WRITE_OK` | PASS |
| P-05 | 服务/端口/Freeark 基线 | `ocap-backend`、`ocap-cyber-worker`、`nginx` 均 `active`；端口 80/8080/8090 nginx、8000 uvicorn、9000 gunicorn（127.0.0.1）；`FREEROOT:200`（8080）、`OCAPWEB:200` | PASS |
| P-06 | nginx 语法与 Freeark | `nginx: configuration file /etc/nginx/nginx.conf test is successful`；Freeark 8000 根路径返回 `OCAP:404`（既有行为，8080/80 200；记录基线，不作为失败） | PASS（记录既有 404） |
| P-07 | 迁移与资料计数基线 | cyber 迁移 `0001`~`0007_audit_checkpoint` 均 `[X]`，无 0008；`DOC_COUNT 25` | PASS |
| P-08 | 本地编译/新测试/范围 | `python -m compileall -q apps config tests` → `COMPILE_OK`；新测试 `Found 17 test(s) / Ran 17 tests in 0.716s / OK`；HEAD `c21996b...`；`git status` 仅本专题 11 个 M + 6 个未跟踪产品/测试文件 + workspace 文档/收件箱；迁移依赖含 `("cyber","0007_audit_checkpoint")`，无 `RunPython` | PASS |
| P-09 | 本地构建工具 | `node v24.11.0`、`npm 11.6.1`、`frontend/node_modules` 存在 | PASS |
| P-10 | 版本/范围/授权核对 | 见“授权核对”；发布范围仅本专题，无在途产品改动 | PASS |

## 分步执行（DEPLOY）
| DEPLOY | 命令（摘要） | 开始 | 耗时 | 结果 | 输出摘要 |
|---|---|---|---|---|---|
| DEPLOY-001 | 目标：tar 快照 `backend/`、`web/`；Django settings+`MYSQL_PWD`+`mysqldump --skip-ssl --single-transaction --no-tablespaces` 写 `db-{TS}.sql`；sudo 备份 nginx ocap/freeark 配置；tar -tzf/stat/sha256 校验；sudo chmod 600 | 17:18 | 约 1–2 分钟 | **PASS** | `DB_DUMP_OK`；`BACKEND_TAR_OK`、`WEB_TAR_OK`、`DB_SQL_OK`；backend tar 559159241B、web tar 250420486B、db 62082069B；nginx 备份存在；全部快照权限 600；hash 已记录于摘要 |
| DEPLOY-002 | 本地 Python tarfile 打包 backend（排除 venv/.env/var/__pycache__/*.pyc/*.sqlite3）；SHA256 核验；scp `/tmp/`；目标 sha256 一致；tar 解包覆盖；验证新文件、.env/venv mtime 未变、Django check | 17:22–17:24 | 约 2 分钟 | **PASS** | 本地 hash `9509e1d7...` = 远端；归档含 `apps/cyber/kb_folders.py`、`apps/cyber/migrations/0008_kb_folders.py`，无 `.env/venv/var` 条目；`BACKEND_UNPACK_OK`；`.env` mtime `1797433829` 与 `venv/bin/python` `1794104932` 前后一致；`System check identified no issues (0 silenced).`。注：首次用 Windows bsdtar 排除参数报错（空路径无法访问）产生部分 tar，未上传；改用 Python tarfile 重新打包并通过校验，目标未受影响 |
| DEPLOY-003 | 目标：`pip install --dry-run -r requirements.txt`；`pip install -r requirements.txt`；打印 Django 版本 | 17:25 | 数秒 | **PASS** | 全部 `Requirement already satisfied`（无新增/升级/卸载）；`DJANGO 5.2.19` |
| DEPLOY-004 | 目标（代码覆盖后）：`manage.py migrate --plan` 门控；`migrate --noinput`；`showmigrations cyber`；`migrate --check`；MySQL schema/索引断言 | 17:25 | 约 10 秒 | **PASS** | 门控计划恰 1 项：`cyber.0008_kb_folders`（Create model CyberFolder / Add field folder / Add field version）；`Applying cyber.0008_kb_folders... OK`；`[X] 0008_kb_folders`；`MIGRATE_CHECK_OK`；`NEW_TABLE ('cyber_cyberfolder',)`；`FOLDER_COL ('folder_id','bigint','YES','MUL',...)`；`VERSION_COL ('version','int unsigned','NO',...)`；`UNIQUE_INDEX` 含 `cyber_folder_sibling_unique`（parent_id,name） |
| DEPLOY-005 | 目标：`systemctl restart ocap-backend`、`ocap-cyber-worker`；sleep 3；`is-active`；journalctl 错误扫描；未认证路由 curl 检查 | 17:25 | 约 5 秒 | **PASS** | `active` / `active` / `active`；日志无 `Traceback/ERROR/Error/Exception` 新行；`FOLDERS:401`、`AUDIT:401`、`NGINX_FOLDERS:401` |
| DEPLOY-006 | 本地 `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/`；验证 dist/index 引用 `/ocap/assets/` 与中文文案（3 处）；tar 打包 Web；scp；目标 sha256 一致；解包 `ocap.new`；原子 `mv` 旧 `ocap`→`ocap.old.{TS}`、新→`ocap` | 17:26–17:27 | 约 1–2 分钟 | **PASS** | `✓ built in 11.28s`（仅有既有 CSS 语法/大 chunk 告警）；index 引用 `/ocap/assets/index-DE0w-t53.js`、`/ocap/assets/index-C1eYlGtW.css`；文案命中 3；tar sha256 `6b5fb118...` 本地=远端；`WEB_SWAP_OK`；目标 index 1128 bytes，引用 `/ocap/assets/index-DE0w-t53.js` |
| DEPLOY-007 | 目标：`sudo nginx -t`；`sudo diff -q` 两个站点配置备份 vs 现网；curl 8090 `/ocap/` 与资产、Freeark 8080/8000 | 17:27 | 约 5 秒 | **PASS** | nginx 语法 OK；`NGINX_OCAP_UNCHANGED`、`NGINX_FREEROOT_UNCHANGED`（未改 nginx）；`OCAPWEB:200`、`ASSET:200`、`FREEROOT:200`、`FREEPORT:404`（既有基线） |

## 验证结果（VERIFY）
| # | 检查项 | 实际结果 | 通过 |
|---|---|---|---|
| V-01 | 服务存活 | `ocap-backend`、`ocap-cyber-worker`、`nginx` 均 `active` | PASS |
| V-02 | 日志无新错误 | `journalctl -u ocap-backend -u ocap-cyber-worker --since '15 minutes ago' -p err` → `-- No entries --` | PASS |
| V-03 | 迁移与 schema | `showmigrations cyber` 0008 `[X]`；`migrate --check` OK；`cyber_cyberfolder` 表、`cyber_cyberdocument.folder_id/version` 列、唯一索引 `cyber_folder_sibling_unique` 均存在 | PASS |
| V-04 | 既有资料数据兼容 | 部署后 `DOC_COUNT 25 ROOT 25 V1 25`，与 P-07 基线 `DOC_COUNT 25` 一致；无数据丢失；全部旧资料 folder=NULL/version=1 | PASS |
| V-05 | 新路由与权限（未认证） | 直连 9000 与经 nginx 8090：`FOLDERS:401`、`AUDIT:401`、`NGINX_FOLDERS:401`（非 404/500，路由已装载且 IsAdmin 生效） | PASS |
| V-06 | 目标机后端冒烟测试 | `manage.py test tests.unit.test_cyber_kb_files_unit tests.e2e.test_cyber_kb_files_journey --settings=config.test_settings` → `Found 5 test(s)` / `Ran 5 tests in 0.300s` / `OK` | PASS |
| V-07 | 真实数据库 API 功能冒烟（经 nginx 8090 真实管理员令牌，不打印令牌；脚本与临时文件用后删除） | 真实 DB 基线 25 条旧资料列表字段 `version/folder_id/folder_name` 存在；创建 `kb-smoke-20261218171621` 及子文件夹、树计数、创建/重命名/移动/删除资料（标题 `smoke-doc-...`，执行后 `version` 1→2→3→4、`revision=1` 不变、无新 CyberJob）、在根目录按标题搜索命中、软删后搜索为空、资料重命名/移动/删除 API；文件夹重命名/移动/非空删除 409 `FOLDER_NOT_EMPTY`/删除空文件夹成功；全部 HTTP 状态与预期一致（201/200/409/200）；清理后 DB `DOC_COUNT 25`、`FOLDER_COUNT 0`、`SMOKE_DOCS 0`、`SMOKE_FOLDERS 0`。注：脚本用 ORM 在真实 DB 创建临时资料以驱动资料 API，未触发真实解析/模型；未执行真实浏览器点击（见遗留问题 M-02） | PASS（API 功能；浏览器视觉见 M-02） |
| V-08 | 旧资料根目录兼容 | 根目录查询返回 25 条旧资料且响应字段完整（`version/folder_id/folder_name` 存在）；旧资料未变 | PASS |
| V-09 | 写入接口与审计冒烟 | 经真实管理员请求审计查询：`CYBER_FOLDER_CREATED/RENAMED/MOVED/DELETED`、`CYBER_DOCUMENT_RENAMED/MOVED/DELETED` 7 类动作均产生 AuditLog，rename 记录含 `detail.title=smoke-doc-...-r` 及 `occurred_at/actor_type/actor_id/actor_label/action/object_type/object_id/result/detail`；`UPLOADED/UPDATED` 两类由本地全量（1831 通过）与目标 E2E 套件覆盖，真实 DB 未上传新文件 | PASS（7 类真实 DB；2 类由测试套件覆盖） |
| V-10 | 外部可达性 | 本地 `curl.exe -I https://ai-freeark.xin/ocap/` → `HTTP/1.1 200 OK`（nginx/1.20.1，index 1128B）；`https://ai-freeark.xin/ocap/api/v1/admin/cyber/folders` 未认证 → `401` | PASS |
| V-11 | Freeark 隔离 | `FREEROOT:200`（8080）、`FREEPORT:404`（8000 既有基线）、`nginx -t` OK、`systemctl --failed` 无输出；两个站点配置与备份逐字节一致（未改 nginx） | PASS |
| V-12 | 人工验证 M-01~M-04 | M-01 迁移 0008：本次已自动执行并验证通过（表/列/索引/数据计数）；M-02 浏览器视觉/交互、M-03 并发锁竞争、M-04 真实 PDF/DOCX/OCR/RAG 旧数据抽查：**未在本次自动执行，留待用户在测试环境人工验证**（未发现失败证据；不阻断部署成功状态） | 部分（M-01 完成；M-02~M-04 人工待验证） |

## 回滚记录
| ROLLBACK | 命令 | 结果 | 输出摘要 |
|---|---|---|---|
| — | — | 未触发 | 无 DEPLOY/V 失败，未执行任何回滚；回滚锚点保留在 `/home/yangyang/ocap/snapshots/`（600）及 `/home/yangyang/ocap/web/ocap.old.20261218171621` |

## 当前系统状态与人工干预建议
- 当前状态：已部署成功；`ocap-backend`/`ocap-cyber-worker`/`nginx` active；MySQL `ocap` 已应用 `cyber.0008_kb_folders`；Web `ocap` 指向新构建（`index-DE0w-t53.js`）；旧 Web 目录保留为 `ocap.old.20261218171621`；快照齐全（600）。Freeark 未受影响。
- 回滚建议（如后续发现严重问题，需用户/PM 授权后执行）：按已批准 `deployment_plan.md` ROLLBACK 顺序执行；迁移 0008 反向 `[MANUAL_ROLLBACK_REQUIRED]` 会删除文件夹表/组织数据，默认建议保留 schema 仅回滚代码（须人工确认）；不得使用 `git reset/clean/stash`。
- 人工验证建议：
  1. 浏览器打开测试环境（内网 `http://192.168.31.51:8090/ocap/` 或外网 `https://ai-freeark.xin/ocap/`），管理员登录 → 赛博 → 知识库，确认左侧目录树/新建/重命名/移动/删除文件夹、上传/编辑所属文件夹、标题搜索、资料重命名/移动/删除与空状态/错误提示视觉正常（M-02）。
  2. 如需验证并发：两个管理员窗口同时重命名/移动同一文件夹或资料，后提交者应收到“版本已变化，请刷新后重试”（409）（M-03）。
  3. 放入真实 PDF/DOCX 到文件夹或替换旧资料，确认解析/问答检索命中且来源标题为新标题、业主端问答不受影响（M-04）。

## 遗留问题
1. **M-02 浏览器视觉/交互未自动化**：本次 V-07 通过真实 HTTP/DB API 验证功能与审计；Element Plus 页面视觉/交互需人工浏览器验收（本地 jsdom 组件测试 8+13 已绿）。
2. **M-03 真实并发锁竞争未执行**：并发冲突由本地集成测试/版本 CAS 代码覆盖；MySQL 真实并发窗口留待人工或后续脚本验证。
3. **M-04 真实上传解析/OCR/RAG 样本未在测试环境执行**：本次冒烟避免触发真实模型/worker 队列副作用，未上传新文件；上传与解析回归由本地全量测试（1831 OK）及目标机 E2E 子集（5 OK，模拟 providers）覆盖。
4. **部署辅助脚本/临时文件**：本地 `%TEMP%\ocap_kb_deploy_20261218171621`、`make_kb_backend_tar.py`、`kb_smoke_e2.py` 为临时文件（未入库）；目标机 `/tmp/kb_smoke_e2.py` 已删除；目标机 `/tmp/backend-20261218171621.tar.gz`、`/tmp/web-20261218171621.tar.gz` 保留（按计划可保留 24h 后清理）；无凭据写入任何文件或输出（冒烟令牌仅在内存中签发并已在脚本 finally 删除对应 AuthToken 行）。
5. 未 commit/push（本次授权仅部署；本地 HEAD 不变）。
6. 既有构建 CSS 语法告警与大 chunk 提示为项目既有现象，不影响构建 exit 0 与新资源加载。

## 变更记录
- 0.1.0（2026-12-18）：E2 首次部署报告；测试环境（192.168.31.51）部署 7/7 DEPLOY 成功，V-01~V-11 自动化验证通过（V-12 M-01 完成、M-02~M-04 人工待验证）；无回滚；最终状态 DEPLOYED_SUCCESSFULLY；锚点 TS=20261218171621。
