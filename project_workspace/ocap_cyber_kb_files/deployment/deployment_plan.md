<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-12-18T17:03:33.8018270+08:00</timestamp>
  <project_name>ocap_cyber_kb_files</project_name>
  <version>1.0.0</version>
  <input_files><file>requirements/requirements_spec.md</file><file>architecture/architecture_design.md</file><file>architecture/module_design.md</file><file>architecture/tech_stack.md</file><file>development/implementation_plan.md</file><file>testing/test_plan.md</file><file>testing/e2e_test_report.md</file></input_files>
  <phase>PHASE_11a</phase>
  <status>APPROVED</status>
</file_header>

# 部署计划 — 赛博知识库文件夹/文件结构管理（ocap_cyber_kb_files）

## 0. 目标与约束
- **目标**：把赛博知识库管理升级为「多级文件夹树 + 资料归档/重命名/移动/删除 + 标题搜索 + 审计」，发布到**测试环境**（托盘树莓派 192.168.31.51）；无生产环境。
- **目标环境**：测试环境（内网 192.168.31.51 / 外网同一主机经 frp，环境名“测试环境”）；用户 `yangyang`，免密 SSH；MySQL `ocap` @ `192.168.31.98:3306`。
- **硬约束（违反即终止并回滚）**：
  1. 仅测试环境；**不得触碰 Freeark**（uvicorn:8000、nginx:80/8080、frpc、其目录/DB/服务）；OCAP 与 Freeark 共用 `/etc/nginx/sites-available/freeark` 的反代，仅可备份/校验，不改动。
  2. 禁用项（画像 P8）：Docker/容器化、`pscp` 逐文件上传、全量 `makemigrations` 产物、生产库/账号；部署只使用物理机 tar + scp（打包整目录，禁止逐文件覆盖，画像 P10）。
  3. 禁止 `git reset`/`git clean`/`git stash`/覆盖式同步；回滚只用目标机 `snapshots/` tar/SQL 锚点（M-DE-006/M-DE-046）。
  4. 迁移 `cyber.0008_kb_folders` 反向不可逆（会 DROP `cyber_cyberfolder`/丢失资料归属），标 `[MANUAL_ROLLBACK_REQUIRED]`（M-DE-017）。
  5. nginx 本特性**预计无需改动**（新 API 落在现有反代规则内），仅做备份、`nginx -t` 与差异核对；若改动必须 `reload` 不用 `restart`。
  6. 凭据只从目标机 `/home/yangyang/ocap/backend/.env` 读取，不写入本文件/输出/命令行；`mysqldump` 用 `MYSQL_PWD` 子进程环境传递，`--skip-ssl`（M-DE-008）。
  7. **E2 授权**：本计划不是部署授权；GROUP_E2 必须具备 PM 写入 invocation 的 `PRODUCTION_DEPLOY_CONFIRM=true` 与目标环境“测试环境”（画像 P7 部署需用户确认=是），且不得来自文件/记忆推导。
  8. **发布范围门控**：本地当前工作树仅含本专题产品/测试文件（见 §1）+ `project_workspace` 文档；E2 执行前以 `git status --short` 复核，如出现其它在途产品改动，PM 必须与用户确认范围后再打包。当前本地 HEAD `c21996b0a97d97d8a4b82c8b4547b39b6d5b1b92`（未授权 push）。
  9. 测试门控：GROUP_D 已 APPROVED（后端全量 `Ran 1831 tests in 294.072s / OK (skipped=4)`；前端全量 89 文件/828 用例；构建 exit 0；新增失败 0）。
- **版本锚点**：本地 HEAD + 工作树状态 + `backend-{TS}.tar.gz`/`web-{TS}.tar.gz` SHA256 + `TS`；目标回滚锚点为 `snapshots/{backend,web}-{TS}.tar.gz`、`snapshots/db-{TS}.sql`、nginx 备份（`{TS}=YYYYMMDDHHMMSS` 本地生成后全程复用）。

## 1. 变更摘要

| 组件 | 文件（相对仓库根） | 迁移 | 构建 | 需重启/发布的运行单元 |
|---|---|---|---|---|
| 后端模型/迁移 | `backend/apps/cyber/models.py`（M）；`backend/apps/cyber/migrations/0008_kb_folders.py`（A，手写 scoped，依赖 `cyber.0007_audit_checkpoint`，含 `CyberFolder` 建表 + `CyberDocument.folder/version` 加列 + `UniqueConstraint(parent,name)`，无 `RunPython`） | **是**：`cyber.0008_kb_folders` | 无（Python 源码） | `ocap-backend`、`ocap-cyber-worker`（共用 `/home/yangyang/ocap/backend` 代码，需同步重启统一进程版本） |
| 后端服务 | `backend/apps/cyber/kb_folders.py`（A，文件夹/资料组织服务：校验、CAS、循环/重名/非空、`record_kb_audit`）；`backend/apps/cyber/views.py`（M，IFC-473~482 端点与列表过滤/字段扩展）；`backend/apps/cyber/urls.py`（M，4 条路由）；`backend/apps/core/audit.py`（M，追加 9 个 `AUDIT_ACTIONS`） | 否 | 无 | 同上 |
| 后端测试 | `backend/tests/unit/test_cyber_kb_files_unit.py`（A，3）；`backend/tests/integration/test_cyber_kb_files.py`（A，12）；`backend/tests/e2e/test_cyber_kb_files_journey.py`（A，2）；`backend/tests/integration/test_cyber_boundaries.py`（M，契约解析器整型 folders 路由替换） | 否 | 无 | 随 `backend/` 一起打包（不影响线上运行） |
| 前端 | `frontend/src/shared/api.js`（M，6 新方法 + `remove(id,params)`）；`frontend/src/admin/cyberAdmin.js`（M，4 纯函数）；`frontend/src/admin/Cyber.vue`（M，目录树/搜索/对话框/所属文件夹）；`frontend/src/admin/cyberAdmin.css`（M，目录与对话框样式）；`frontend/src/admin/AdminAudit.vue`（M，末尾“详情”列）；`frontend/tests/cyber_admin.spec.js`（M，契约同步）；`frontend/tests/cyber_kb_files.spec.js`（A，8） | 否 | **是**：`VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/` → `frontend/dist` | Web 静态目录 `/home/yangyang/ocap/web/ocap`（nginx 静态，原子替换） |
| 依赖/配置/系统单元 | 无新增 pip/npm 依赖；无新环境变量；无新 systemd 单元/定时器/端口/任务类型；`ocap-cyber-worker` 复用 backend 代码 | 否 | 同前 | 无新增，仅重启既有 `ocap-backend`、`ocap-cyber-worker` |

> 注：上表仅列源码/测试；`project_workspace/ocap_cyber_kb_files/` 为 SDLC 文档，不进入后端 tar 与 Web 构建产物.

## 2. 目标环境与策略
- **环境**：测试环境（树莓派 192.168.31.51；访问方式内网 `ssh -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL yangyang@192.168.31.51`；如主会话不在内网则经外网 frp/VPS，使用前需核对 known_hosts ED25519 指纹与画像记录，不把私钥/口令写入文件）。
- **策略**：`recreate`（单实例、无冗余；画像 P7 测试环境策略）。组件顺序：快照/备份 → 后端代码 → 依赖 → 数据层迁移 → 服务重启 → Web 静态 → nginx 核验。
- **预计停机**：`ocap-backend`/`ocap-cyber-worker` 重启约 1–3 秒 [INFERRED]；迁移 `ALTER/CREATE` 在 MySQL `ocap` 库预计数秒 [INFERRED]；静态替换为目录原子 `mv`，近零停机；建议在低流量时段执行（E2 未授权前不执行）。
- **命令执行约定**：下文 `{TS}` 为本地实例化值，**执行前先在本地替换/展开并 echo 核对完整命令**；不要依赖远端单引号内 `$TS` 展开；远程命令无 `sudo` 只能执行 `systemctl is-active` 等只读检查，重启/nginx 使用既有免密 sudo 策略（如存在）或按目标已登记运维方式执行；所有失败立即停止并进入 §5 回滚。

## 3. 预检清单（PRECHECK，全部 PASS 方可 DEPLOY；任何一项失败 → BLOCKED/停止，目标尚未变更时无需回滚）

| # | 检查项 | 命令（本地或目标，标注位置） | 通过标准 |
|---|---|---|---|
| P-01 | SSH 可达（内网） | 本地：`ssh -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL -o ConnectTimeout=10 yangyang@192.168.31.51 'echo SSH_OK'` | 输出 `SSH_OK`，非交互、exit 0 |
| P-02 | 目标资源 | 目标：`df -h / /home /tmp; free -m` | `/home` 可用 > 2G、`/tmp` 可用 > 500M、Mem available > 300M（[INFERRED] 本次快照含 backend 全目录、db 备份较小） |
| P-03 | 配置存在且 Django 配置可加载（不打印内容） | 目标：`test -f /home/yangyang/ocap/backend/.env && echo ENV_OK; test -f /home/yangyang/ocap/cyber/worker.env && echo WENV_OK; cd /home/yangyang/ocap/backend && set -a && . ./.env 2>/dev/null; set +a; venv/bin/python -c "import os,django; os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings'); django.setup(); from django.conf import settings; assert settings.DATABASES['default']['ENGINE']=='django.db.backends.mysql'; assert settings.SECRET_KEY; print('SETTINGS_OK')"` | `ENV_OK`、`WENV_OK`、`SETTINGS_OK`；无凭据输出 |
| P-04 | 目标目录/权限/快照可写 | 目标：`for d in backend web snapshots cyber; do test -d /home/yangyang/ocap/$d && echo "$d OK"; done; touch /home/yangyang/ocap/snapshots/.write_test && rm /home/yangyang/ocap/snapshots/.write_test && echo SNAP_WRITE_OK` | 4 个目录存在；`SNAP_WRITE_OK` |
| P-05 | 当前服务/端口与 Freeark 基线 | 目标：`systemctl is-active ocap-backend ocap-cyber-worker nginx; ss -lntp | grep -E ':(9000|8090|8000|8080|80)\b'; curl -s -o /dev/null -w 'FREEROOT:%{http_code}\n' http://127.0.0.1:8080/; curl -s -o /dev/null -w 'OCAPWEB:%{http_code}\n' http://127.0.0.1:8090/ocap/` | 三服务 active；端口归属既有进程，无新增冲突；FREEROOT=200（或画像既有状态）；OCAPWEB=200 |
| P-06 | nginx 语法与 Freeark 隔离现状 | 目标：`sudo nginx -t; curl -s -o /dev/null -w 'OCAP:%{http_code}\n' http://127.0.0.1:8000/` | syntax OK；Freeark 8000 返回既有状态（200），不触碰 8000/8080/80 |
| P-07 | 迁移基线与既有资料计数（只读） | 目标：`cd /home/yangyang/ocap/backend && set -a && . ./.env 2>/dev/null; set +a; venv/bin/python manage.py showmigrations cyber; venv/bin/python manage.py shell -c "from apps.cyber.models import CyberDocument; print('DOC_COUNT', CyberDocument.objects.count())"` | 记录 cyber 迁移列表（预期最新已应用 `0007_audit_checkpoint`，无 `0008_kb_folders`）；记录 `DOC_COUNT` 基线；任何异常/已存在 0008 → STOP 并请 PM 澄清 |
| P-08 | 本地代码/测试/制品前置 | 本地仓库根：`python -m compileall -q backend/apps backend/config backend/tests`；`cd backend && python manage.py test tests.unit.test_cyber_kb_files_unit tests.integration.test_cyber_kb_files tests.e2e.test_cyber_kb_files_journey --settings=config.test_settings`；`cd .. && git rev-parse HEAD && git status --short`；`test -f backend/apps/cyber/migrations/0008_kb_folders.py` | compileall exit 0；本地新测试 `Ran 17 tests ... OK`；记录 HEAD 与工作树清单，确认仅本专题产品/测试文件；迁移文件存在并包含 `dependencies` 到 `cyber.0007_audit_checkpoint`、无 `RunPython`（GROUP_C 已用 MigrationLoader/Autodetector 验证 `PENDING_CYBER_CHANGES {}`；注意 `config.test_settings` 禁用迁移 M-TE-047，不运行 `makemigrations --check`） |
| P-09 | 本地构建工具可用 | 本地仓库根：`node --version; npm --version; test -d frontend/node_modules && echo NODE_MODULES_OK` | 命令 exit 0；记录版本（预期 Node 20 或本地既有可用版本）；`NODE_MODULES_OK` |
| P-10 | 版本/范围/授权核对 | 本地：`git status --short`；PM 核对 E2 invocation 含 `PRODUCTION_DEPLOY_CONFIRM=true` 与环境名“测试环境” | 仅有本专题变更；授权字面完整、环境名一致；否则 BLOCKED（不执行任何部署命令） |

## 4. 部署步骤（DEPLOY）

> 严格顺序执行；任一步失败立即 STOP 并从 §5 逆序回滚（`[MANUAL_ROLLBACK_REQUIRED]` 失败时暂停并等人工决定）。每步记录命令、开始/结束时间、耗时、输出尾部、结果。

### DEPLOY-001：目标机回滚锚点快照（目标机）`[MANUAL_ROLLBACK_REQUIRED: 无，仅快照]`
- 组件：既有 backend/web/DB/nginx 状态（M-DE-006/M-DE-046/M-DE-017）
- 位置：目标机
- 命令（逐条；`$TS` 先本地替换为 `{TS}`）：
  - 后端与 Web 完整快照（含 venv/.env/var 以确保完整可恢复）：
    `cd /home/yangyang/ocap && tar -czf snapshots/backend-{TS}.tar.gz backend && tar -czf snapshots/web-{TS}.tar.gz web && ls -lh snapshots/backend-{TS}.tar.gz snapshots/web-{TS}.tar.gz`
  - 数据库一致性快照（凭据仅在子进程 `MYSQL_PWD`，不打印；`--skip-ssl`，M-DE-008）：
    ```bash
    cd /home/yangyang/ocap/backend && set -a && . ./.env 2>/dev/null; set +a; umask 077; TS={TS} venv/bin/python manage.py shell -c 'import os,subprocess; from django.conf import settings; d=settings.DATABASES["default"]; assert d["ENGINE"]=="django.db.backends.mysql"; e=dict(os.environ,MYSQL_PWD=d["PASSWORD"]); a=["mysqldump","--skip-ssl","--single-transaction","--no-tablespaces","--host="+(d["HOST"] or "localhost"),"--port="+str(d["PORT"] or 3306),"--user="+d["USER"],d["NAME"]]; f=open("/home/yangyang/ocap/snapshots/db-"+os.environ["TS"]+".sql","xb"); subprocess.run(a,env=e,stdout=f,check=True); f.close(); print("DB_DUMP_OK")'
    ```
  - nginx 备份（两个站点配置）：
    `sudo cp -a /etc/nginx/sites-available/ocap /home/yangyang/ocap/snapshots/nginx-ocap-{TS}.bak && sudo cp -a /etc/nginx/sites-available/freeark /home/yangyang/ocap/snapshots/nginx-freeark-{TS}.bak`
  - 记录 SHA256 与快照校验：
    `cd /home/yangyang/ocap && tar -tzf snapshots/backend-{TS}.tar.gz >/dev/null && tar -tzf snapshots/web-{TS}.tar.gz >/dev/null && test -s snapshots/db-{TS}.sql && stat -c '%a %s %n' snapshots/backend-{TS}.tar.gz snapshots/web-{TS}.tar.gz snapshots/db-{TS}.sql && sha256sum snapshots/backend-{TS}.tar.gz snapshots/web-{TS}.tar.gz snapshots/db-{TS}.sql`
- 预期：`DB_DUMP_OK`；DB SQL 非空、权限 `600`；两 tar 可列目录且非空；nginx 备份存在；hash 记录到 deployment_report。任一失败 → STOP（目标无业务变更，无需回滚业务步骤）。
- 回滚：ROLLBACK-001（锚点核验）

### DEPLOY-002：后端打包 + 上传 + 解包覆盖（开发机 → 目标）
- 组件：后端 Django + cyber app + 新迁移/服务/测试（架构部署视图 + MOD-465~468）
- 位置：开发机打包/scp；目标机解包
- 命令：
  - 本地打包（保留工作树内容，排除 venv/.env/var/缓存/本地库）：
    `cd C:\Users\yanggyan\MyProject\OCAP && tar -czf backend-{TS}.tar.gz -C backend . --exclude=venv --exclude=.env --exclude=var --exclude=__pycache__ --exclude='*.pyc' --exclude=db.sqlite3 --exclude='*.sqlite3'`
  - 本地 sha256 与必需文件核验（PowerShell 可用 `tar -tzf backend-{TS}.tar.gz | Select-String -Pattern 'apps/cyber/(kb_folders\.py|migrations/0008_kb_folders\.py)$'`）：
    `sha256sum backend-{TS}.tar.gz`（或 PowerShell `Get-FileHash -Algorithm SHA256 backend-{TS}.tar.gz`）
  - 上传（整包一个文件，禁止逐文件）：`scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL backend-{TS}.tar.gz yangyang@192.168.31.51:/tmp/`
  - 目标校验与解包覆盖（`.env`/`venv`/`var` 不在 tar 内，不被覆盖）：
    目标先核验 `sha256sum /tmp/backend-{TS}.tar.gz` 与本地一致；记录 `.env`/`venv/bin/python` mtime；执行 `tar -xzf /tmp/backend-{TS}.tar.gz -C /home/yangyang/ocap/backend`；校验 `test -f /home/yangyang/ocap/backend/apps/cyber/kb_folders.py && test -f /home/yangyang/ocap/backend/apps/cyber/migrations/0008_kb_folders.py && echo BACKEND_UNPACK_OK`；确认 `.env`/`venv/bin/python` mtime 未变化。
  - 目标系统检查（加载 .env）：
    `cd /home/yangyang/ocap/backend && set -a && . ./.env 2>/dev/null; set +a; venv/bin/python manage.py check --settings=config.test_settings`（或目标既有正式 settings，若需要；输出无 issues）
- 预期：SHA256 本地=远端；`BACKEND_UNPACK_OK`；`.env`/`venv` 未被改动；Django check 无 error。失败 → STOP 并回滚 ROLLBACK-002。
- 回滚：ROLLBACK-002

### DEPLOY-003：同步 Python 依赖（目标机，预期无变化）
- 组件：后端虚拟环境（无新增依赖；`requirements.txt` 未变）
- 位置：目标机
- 命令：
  - `cd /home/yangyang/ocap/backend && venv/bin/python -m pip install --dry-run -r requirements.txt`
  - `cd /home/yangyang/ocap/backend && venv/bin/python -m pip install -r requirements.txt`
  - `venv/bin/python -c "import django; print('DJANGO', django.get_version())"`
- 预期：全部 `Requirement already satisfied`（无新增/升级/卸载）；Django 5.2.x。若出现任何依赖新增/升级 → STOP（异常）并报告，由人工评估（rollback 使用 ROLLBACK-002 恢复含 venv 的快照）。
- 回滚：ROLLBACK-003

### DEPLOY-004：迁移门控 + 应用 `cyber.0008_kb_folders`（目标机）`[MANUAL_ROLLBACK_REQUIRED: 迁移反向会 DROP cyber_cyberfolder 与新列，丢失组织数据；须人工确认]`
- 组件：MySQL `ocap`（MOD-465 迁移 `0008_kb_folders`）
- 位置：目标机
- 命令：
  - 只读门控（**代码覆盖后、任何 schema 改动前**，P-DE-050）：加载 `.env` 后 `venv/bin/python manage.py migrate --plan > /tmp/ocap-kb-migrate-plan-{TS}.txt && cat /tmp/ocap-kb-migrate-plan-{TS}.txt`
  - **门控标准**：计划中恰好只有一条未应用迁移：`cyber.0008_kb_folders`（如出现其他 app/迁移或为空 → STOP，不执行迁移并回滚 ROLLBACK-002）。
  - 执行：`venv/bin/python manage.py migrate --noinput`
  - 验证：`venv/bin/python manage.py showmigrations cyber`（`[X] 0007_audit_checkpoint`、`[X] 0008_kb_folders`）；`venv/bin/python manage.py migrate --check`（exit 0）；schema 断言（Django shell，不打印凭据）：
    ```bash
    cd /home/yangyang/ocap/backend && set -a && . ./.env 2>/dev/null; set +a; venv/bin/python manage.py shell -c 'from django.db import connection; c=connection.cursor(); c.execute("SHOW TABLES LIKE %s", ["cyber_cyberfolder"]); print("NEW_TABLE", c.fetchone()); c.execute("SHOW COLUMNS FROM cyber_cyberdocument LIKE %s", ["folder_id"]); print("FOLDER_COL", c.fetchone()); c.execute("SHOW COLUMNS FROM cyber_cyberdocument LIKE %s", ["version"]); print("VERSION_COL", c.fetchone()); c.execute("SHOW INDEX FROM cyber_cyberfolder WHERE Key_name=%s", ["cyber_folder_sibling_unique"]); print("UNIQUE_INDEX", c.fetchall())'
    ```
    预期输出均非 None/非空（表、`folder_id`、`version`、唯一索引）。
- 预期：门控恰 1 行新迁移；migrate exit 0；0008 `[X]`；`migrate --check` exit 0；schema 断言通过。
- 回滚：ROLLBACK-004 `[MANUAL_ROLLBACK_REQUIRED]`

### DEPLOY-005：重启服务（目标机）
- 组件：`ocap-backend`（gunicorn 127.0.0.1:9000）、`ocap-cyber-worker`（共用 backend 代码，无新任务/端口但需同步重启统一进程版本；架构部署视图与 ocap-deploy 经验）
- 位置：目标机
- 命令：`sudo systemctl restart ocap-backend && sudo systemctl restart ocap-cyber-worker && sleep 3 && systemctl is-active ocap-backend ocap-cyber-worker && journalctl -u ocap-backend -u ocap-cyber-worker -n 30 --no-pager`
- 预期：两服务 `active`；日志尾部无 Traceback/ERROR 新错误；本地直连 `/api/v1/admin/cyber/folders` 未认证返回 401/403（非 404/500）。失败 → STOP 并回滚 ROLLBACK-002→005（及如需 ROLLBACK-004）。
- 回滚：ROLLBACK-005

### DEPLOY-006：前端构建 + 上传 + 原子替换（开发机 → 目标机）
- 组件：Web 静态产物（MOD-469）
- 位置：开发机构建打包/scp；目标机原子替换
- 命令：
  - 本地构建（在仓库根）：
    PowerShell：`$env:VITE_API_BASE='/ocap/api/v1'; npm --prefix frontend run build -- --base=/ocap/`
  - 构建证据：检查 `frontend/dist/index.html` 引用路径以 `/ocap/assets/` 开头；`frontend/dist/assets/*.js` 命中新中文文案（`Select-String -Path frontend\dist\assets\*.js -Pattern '新建文件夹|搜索标题|根目录'` 或 `grep -c`）计数 > 0；记录 `built in` 行。
  - 打包（整包一个 tar）：`tar -czf web-{TS}.tar.gz -C frontend/dist .`；本地 sha256。
  - 上传：`scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL web-{TS}.tar.gz yangyang@192.168.31.51:/tmp/`；目标核验 sha256。
  - 目标原子替换（M-DE-046，`ocap` 与 `ocap.new`/`ocap.old.{TS}` 同文件系统）：
    ```bash
    mkdir -p /home/yangyang/ocap/web/ocap.new && tar -xzf /tmp/web-{TS}.tar.gz -C /home/yangyang/ocap/web/ocap.new && test -f /home/yangyang/ocap/web/ocap.new/index.html && test ! -e /home/yangyang/ocap/web/ocap.old.{TS} && mv /home/yangyang/ocap/web/ocap /home/yangyang/ocap/web/ocap.old.{TS} && mv /home/yangyang/ocap/web/ocap.new /home/yangyang/ocap/web/ocap && test -f /home/yangyang/ocap/web/ocap/index.html && echo WEB_SWAP_OK
    ```
  - 校验：新 index 与 assets 可读（`ls -l /home/yangyang/ocap/web/ocap/index.html`）。
- 预期：构建 exit 0；tar 校验一致；`WEB_SWAP_OK`；旧目录保留为 `ocap.old.{TS}` 作为回滚锚点。失败 → STOP 并回滚 ROLLBACK-006（若仅解包失败则保留原目录并清理 `ocap.new` 后重试一次；仍失败即回滚）。
- 回滚：ROLLBACK-006

### DEPLOY-007：nginx 现状与隔离核验（目标机，本特性预计不改 nginx）
- 组件：nginx（8090 `/ocap/` 反代 + 静态；Freeark 共用站点配置）
- 位置：目标机
- 命令（只读，不改配置）：
  - `sudo nginx -t`
  - `diff -u /home/yangyang/ocap/snapshots/nginx-ocap-{TS}.bak /etc/nginx/sites-available/ocap && diff -u /home/yangyang/ocap/snapshots/nginx-freeark-{TS}.bak /etc/nginx/sites-available/freeark` → 均无差异
  - `curl -s -o /dev/null -w 'OCAPWEB:%{http_code}\n' http://127.0.0.1:8090/ocap/`；`curl -s -o /dev/null -w 'FREEROOT:%{http_code}\n' http://127.0.0.1:8080/`；`curl -s -o /dev/null -w 'FREEPORT:%{http_code}\n' http://127.0.0.1:8000/`
- 预期：nginx -t OK；配置无差异；OCAPWEB=200；Freeark 8080/8000 既有 200 不受影响。如发现必须改动 nginx（不应发生）→ STOP，先补充备份/变更单再 `nginx -t` + `sudo systemctl reload nginx`（仅 reload，不 restart）。
- 回滚：ROLLBACK-007

## 5. 回滚步骤（逆序；实际执行顺序受迁移依赖约束：见下方“执行顺序”）

> 触发条件：任一 DEPLOY 失败、V-* 验证失败、或用户要求回滚。**禁止 `git reset`/`git clean`/`git stash`**。所有路径变量 `{TS}` 使用本次部署同一值，执行前回显核对。

### ROLLBACK-007：回滚 DEPLOY-007（nginx）
- 类型：正式回滚（仅当曾改动 nginx）
- 命令：本次未改 nginx → 无需执行，记录“未改动”。如曾改动：`sudo cp -a /home/yangyang/ocap/snapshots/nginx-ocap-{TS}.bak /etc/nginx/sites-available/ocap && sudo cp -a /home/yangyang/ocap/snapshots/nginx-freeark-{TS}.bak /etc/nginx/sites-available/freeark && sudo nginx -t && sudo systemctl reload nginx`
- 变量取值与核验：`{TS}` 来自部署开始记录；`diff -u` 确认恢复后配置等于锚点；`curl 127.0.0.1:8090/ocap/` 200、Freeark 8080/8000 200。
- 预期：nginx -t OK、新配置生效、Freeark 未受影响。

### ROLLBACK-006：回滚 DEPLOY-006（前端静态）
- 类型：正式回滚
- 命令：`test -d /home/yangyang/ocap/web/ocap.old.{TS} && rm -rf /home/yangyang/ocap/web/ocap.failed.{TS} && mv /home/yangyang/ocap/web/ocap /home/yangyang/ocap/web/ocap.failed.{TS} && mv /home/yangyang/ocap/web/ocap.old.{TS} /home/yangyang/ocap/web/ocap && test -f /home/yangyang/ocap/web/ocap/index.html && echo WEB_ROLLBACK_OK`；若 `ocap.old` 不存在（例如仅在 `ocap.new` 阶段失败），则直接 `rm -rf /home/yangyang/ocap/web/ocap.new` 并核验原 `web/ocap/index.html` 仍在。
- 变量取值与核验：执行前 `ls -ld web/ocap web/ocap.old.{TS} web/ocap.new` 确认；`curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8090/ocap/` 预期 200。
- 预期：`WEB_ROLLBACK_OK`，页面恢复旧版本。

### ROLLBACK-005：回滚 DEPLOY-005（重启旧服务）
- 类型：正式回滚
- 命令：在 ROLLBACK-002 恢复旧代码后执行：`sudo systemctl restart ocap-backend && sudo systemctl restart ocap-cyber-worker && sleep 3 && systemctl is-active ocap-backend ocap-cyber-worker`；如恢复前服务处于停止状态，按 P-05 记录的原状态还原（不强行启动原本停止的服务）。
- 变量取值与核验：先读取 P-05 记录的部署前服务状态 `PRE_STATE`；`journalctl` 检查无新错误；未认证请求新接口返回 404/旧路由按旧版本行为（若保留新迁移列，旧代码不读取，仍正常）。
- 预期：服务状态与部署前一致且 active（原本 active 则 active）。

### ROLLBACK-004：回滚 DEPLOY-004（迁移 0008）`[MANUAL_ROLLBACK_REQUIRED: 反向迁移会删除新建表与组织数据，必须人工确认]`
- 类型：正式回滚（默认**不自动执行**，由用户/PM 明确决定）
- 数据风险：`venv/bin/python manage.py migrate cyber 0007_audit_checkpoint` 将 DROP `cyber_cyberfolder`、移除 `cyber_cyberdocument.folder_id/version` 列，**会丢失升级后创建的所有文件夹结构、资料归属与 version 值**（AuditLog 中已有审计记录保留）。若仅需回滚应用代码而保留已有组织数据，推荐**保留新 schema 不反向迁移**（新增列为可空/有默认，旧代码可兼容；但旧代码无法访问文件夹树；此策略须用户/PM 明确同意并在部署报告记录）。
- 命令（仅当决定反向且已保留 db-{TS}.sql 锚点）：
  1. 先停新服务（停止写入）：`sudo systemctl stop ocap-backend ocap-cyber-worker`
  2. 在仍为新代码的 backend 目录执行：`cd /home/yangyang/ocap/backend && set -a && . ./.env 2>/dev/null; set +a && venv/bin/python manage.py migrate cyber 0007_audit_checkpoint`
  3. 核验：`venv/bin/python manage.py showmigrations cyber` → `0008_kb_folders` 变为 `[ ]` 或已不存在（文件仍在新代码中直到 ROLLBACK-002），`0007_audit_checkpoint` 为 `[X]`；`SHOW TABLES LIKE 'cyber_cyberfolder'` 为空。
- 变量取值与核验：`{TS}` 对应 DEPLOY-001 备份；执行前 `test -s /home/yangyang/ocap/snapshots/db-{TS}.sql`；若迁移失败或数据异常，暂停并人工从 `db-{TS}.sql` 恢复（仅在人工确认后）：`mysql --skip-ssl ... ocap < snapshots/db-{TS}.sql`（凭据从 `.env` 读取，不写命令行）。
- 预期：schema 回到 0007；目标处于安全停止/可恢复状态；随后按 ROLLBACK-002→005 完成代码/服务回滚。

### ROLLBACK-003：回滚 DEPLOY-003（依赖）
- 类型：正式回滚（预期无操作）
- 命令：本专题 `requirements.txt` 未变且 DEPLOY-003 预期全部 already satisfied；无需单独操作。若部署中发现异常依赖变更，先 STOP，禁止继续；依赖恢复通过 ROLLBACK-002 从 `backend-{TS}.tar.gz` 完整恢复 venv，或人工按 pip 差异卸载（须用户/PM 确认，**不自动卸载**）。
- 变量取值与核验：对比本地与目标 `sha256sum requirements.txt` 应一致；`venv/bin/pip freeze` 记录。
- 预期：实际无依赖变化；否则目标机 venv 随 ROLLBACK-002 恢复到锚点。

### ROLLBACK-002：回滚 DEPLOY-002（后端代码与 venv/env）
- 类型：正式回滚
- 命令（目标机；先停服务避免半旧半新写入，恢复后由 ROLLBACK-005 启动）：
  `sudo systemctl stop ocap-backend ocap-cyber-worker || true; cd /home/yangyang/ocap && rm -rf backend.failed.{TS} && mv backend backend.failed.{TS} && tar -xzf snapshots/backend-{TS}.tar.gz -C /home/yangyang/ocap && test -f backend/apps/cyber/models.py && test -f backend/.env && test -x backend/venv/bin/python && echo BACKEND_ROLLBACK_OK`
  说明：`backend-{TS}.tar.gz` 保存的是完整 `backend/`（含 `.env`、`venv`、`var`），恢复后本地状态不变；`backend.failed.{TS}` 保留用于排障，确认后再人工清理。
- 变量取值与核验：执行前 `tar -tzf snapshots/backend-{TS}.tar.gz | head` 与 `ls -ld backend backend.failed.{TS}` 核对；恢复后 `sha256sum requirements.txt` 与部署前一致；不得触碰 Freeark 或 `web/`。
- 预期：`BACKEND_ROLLBACK_OK`；旧代码/旧 venv/旧 `.env` 回到部署前状态；接着执行 ROLLBACK-005 启动并验证。

### ROLLBACK-001：回滚 DEPLOY-001（锚点本身）
- 类型：兜底说明（无需撤销快照）
- 命令：无删改命令；保留 `snapshots/backend-{TS}.tar.gz`、`web-{TS}.tar.gz`、`db-{TS}.sql`、nginx 备份至少一个发布周期；核验 `tar -tzf ...`、`test -s db-{TS}.sql`、`stat -c '%a %n'` 为 600，记录到 deployment_report。
- 变量取值与核验：`TS` 同部署；若仅需清理临时包，删除 `/tmp/backend-{TS}.tar.gz`、`/tmp/web-{TS}.tar.gz` 不影响 snapshots 锚点。
- 预期：锚点完整保存，系统状态由 ROLLBACK-002/005/006 还原。

**回滚执行顺序（依赖约束，非编号顺序）**：
- 仅前端/nginx 失败：`ROLLBACK-007(如需) → ROLLBACK-006`。
- 后端代码/依赖/重启阶段失败且迁移未执行：`ROLLBACK-006(如已换前端) → ROLLBACK-002 → ROLLBACK-005`。
- 迁移已执行后失败（V-* 或 DEPLOY-005/006/007 失败）：
  1. `ROLLBACK-007(如需) → ROLLBACK-006(如已换前端)`；
  2. 若决定撤销迁移：先停新服务 → `ROLLBACK-004`（`[MANUAL_ROLLBACK_REQUIRED]`，需人工确认）；若保留 schema 则跳过并记录；
  3. `ROLLBACK-002` 恢复旧 backend 快照（含旧 venv/.env）；
  4. `ROLLBACK-005` 启动旧服务；
  5. `ROLLBACK-003` 核验依赖已随快照恢复；`ROLLBACK-001` 核验锚点。
- 回滚失败 → 停止回滚，报告 `ROLLBACK_FAILED` 与当前系统状态（哪些步骤已/未还原），给人工干预步骤；不得继续尝试破坏性命令。

## 6. 不可逆步骤汇总

| 步骤 | 不可逆内容 | 数据风险 | 人工处理要求 |
|---|---|---|---|
| DEPLOY-004 应用 `cyber.0008_kb_folders` | 反向迁移 `migrate cyber 0007_audit_checkpoint` 会 DROP `cyber_cyberfolder` 与移除 `folder_id/version` 列（M-DE-017） | 升级后创建的所有文件夹结构、资料归属、version、以及文件夹审计对象映射关系丢失；部署后产生的业务数据不在 `db-{TS}.sql` 内（恢复整库会丢失新数据） | 回滚前必须确认保留/放弃组织数据；默认推荐保留新 schema 仅回滚代码；如需反向迁移必须人工确认并先备份 `db-before-rollback-*.sql` |
| DEPLOY-005/006 后产生的写入 | 迁移后到回滚前通过新 UI/API 创建/移动/上传的数据、审计记录、上传的私有文件 | 代码/静态回滚不会自动删除 DB 中新数据与 `CYBER_PRIVATE_ROOT` 文件；旧代码可能看不到 folder 结构 | 回滚报告记录保留的数据与文件；是否清理由用户/PM 决定；不自动删数据/私有文件 |
| DEPLOY-001 备份文件 | 快照含 `.env`、venv、数据库全库 SQL（敏感） | 若权限或保留失当可能泄露 | 全程 `umask 077`/0600、在 `/home/yangyang/ocap/snapshots/` 私有目录；不复制到仓库/报告/聊天；至少保留一个发布周期后人工清理 |

## 7. 部署后验证（VERIFY，全部执行并记录；失败按 §5 回滚或按状态上报）

| # | 检查项 | 命令/URL（目标或本地） | 成功标准 |
|---|---|---|---|
| V-01 | 服务存活 | 目标：`systemctl is-active ocap-backend ocap-cyber-worker nginx` | 三个均 `active` |
| V-02 | 日志无新错误 | 目标：`journalctl -u ocap-backend -u ocap-cyber-worker --since '5 minutes ago' -p err --no-pager`；并看尾部 | 无 Traceback/未处理异常/新 ERROR（既有无关历史除外，需对比部署前样本） |
| V-03 | 迁移与 schema | 目标：`showmigrations cyber`、`migrate --check`、DEPLOY-004 的 schema 断言 | 0008 `[X]`；migrate --check exit 0；表 `cyber_cyberfolder`、列 `folder_id/version`、唯一索引 `cyber_folder_sibling_unique` 存在 |
| V-04 | 既有资料数据兼容 | 目标 Django shell：`venv/bin/python manage.py shell -c "from apps.cyber.models import CyberDocument; print('DOC_COUNT', CyberDocument.objects.count(), 'ROOT', CyberDocument.objects.filter(folder__isnull=True).count(), 'V1', CyberDocument.objects.filter(version=1).count())"` | `DOC_COUNT` 与 P-07 基线相等；全部既有资料 `folder=NULL`、`version=1`；无数据丢失（若部署后已有新操作，记录变更） |
| V-05 | 新路由可达与权限（未认证，不写数据） | 目标：`curl -s -o /dev/null -w 'FOLDERS:%{http_code}\n' http://127.0.0.1:9000/api/v1/admin/cyber/folders`；`curl -s -o /dev/null -w 'AUDIT:%{http_code}\n' http://127.0.0.1:9000/api/v1/admin/audit-logs`；外部/8090 nginx：`curl -s -o /dev/null -w 'NGINX_FOLDERS:%{http_code}\n' http://127.0.0.1:8090/ocap/api/v1/admin/cyber/folders` | 均返回 401（未认证）或 403，**不是 404/500**（证明路由已装载且 IsAdmin 生效） |
| V-06 | 目标机代码冒烟（后端测试子集，无前端源码依赖） | 目标：`cd /home/yangyang/ocap/backend && set -a && . ./.env 2>/dev/null; set +a; venv/bin/python manage.py test tests.unit.test_cyber_kb_files_unit tests.e2e.test_cyber_kb_files_journey --settings=config.test_settings` | `Found 5 test(s)`、`Ran 5 tests`、`OK`、exit 0（unit 3 + e2e 2；注意排除 `test_cyber_kb_files.py` 因目标树无 `frontend/src/shared/api.js` 契约用例会失败；如目标含 frontend 源码可另行跑全量集成） |
| V-07 | 管理后台功能冒烟（浏览器，写数据唯一后缀并清理） | 浏览器打开测试环境 `/ocap/` → 管理员登录 → 赛博 → 知识库；执行：新建 `kb-smoke-{TS}` 及子文件夹；上传一份小资料到子文件夹（记录唯一标题 `smoke-{TS}`）；树计数与文件夹筛选出现；按标题搜索命中；重命名资料（RAG 检索来源标题若可达则确认）；移动到另一文件夹/根目录；编辑标题/分类排队；删除非空文件夹应提示不可删；删除资料（确认带版本优化锁，UI 自动带）；删除空文件夹；检查审计页“详情”列显示动作与对象名 | 所有操作 UI 成功/错误提示符合预期；树与列表刷新一致；非空删除被拒；清理后无 `smoke-{TS}` 残留；记录浏览器/分辨率与截图（如可） |
| V-08 | 既有旧资料页面与根目录 | 浏览器同管理员流程：查看“根目录（未分类）”/全部资料列表 | P-07 基线的既有资料全部可见、可打开详情、标题/分类正确；无 500/空白异常 |
| V-09 | 写入接口与审计冒烟（可选 API 复核） | 管理员登录后通过 UI 或已授权管理员令牌请求新接口完成最小写入（文件夹创建/重命名/移动/删除、资料上传/重命名/移动/删除），不记录令牌；或直接查看 V-07 的结果 | UI 操作对应生成 9 类审计动作（可查 `/admin/audit-logs` 或管理审计页），detail 含对象 name/title；失败请求无成功审计；审计页普通用户不可见/接口 403（可用普通账号抽查） |
| V-10 | 外部可达性（如环境具备外网入口） | 本地：`curl -I -s https://ai-freeark.xin/ocap/`；`curl -s -o /dev/null -w '%{http_code}' https://ai-freeark.xin/ocap/api/v1/admin/cyber/folders` | `/ocap/` 200/302 到登录；API 未认证 401/403（非 404/5xx）；若本次仅内网验证且外网 frp 未启用，记录 N/A 并说明 |
| V-11 | Freeark 隔离回归 | 目标：`curl -s -o /dev/null -w 'FREEROOT:%{http_code}\n' http://127.0.0.1:8080/; curl -s -o /dev/null -w 'FREEPORT:%{http_code}\n' http://127.0.0.1:8000/; systemctl --failed --no-legend`；`sudo nginx -t` | Freeark 8080/8000 保持既有 200；无 freeark 相关 failed；nginx OK；80/8080 正常 |
| V-12 | 人工清单 M-01~M-04 闭环 | 对应 `testing/e2e_test_report.md`：M-01 迁移；M-02 真实浏览器视觉/交互；M-03 并发冲突（可用两管理员窗口/脚本验证 409）；M-04 真实 PDF/DOCX/OCR 与旧数据抽查 | 逐项记录通过/失败/阻塞与证据；M-03 并发若脚本受限可记录人工结果；全部通过才可宣告 `DEPLOYED_SUCCESSFULLY`，部分失败则 `DEPLOYED_WITH_ISSUES` 并请 PM/用户决定是否回滚 |

## 8. 部署后清理
- `/tmp/backend-{TS}.tar.gz`、`/tmp/web-{TS}.tar.gz`、`/tmp/ocap-kb-migrate-plan-{TS}.txt` 成功验证后可保留 24h 再删或立即删（锚点在 `snapshots/`）。
- `web/ocap.old.{TS}`、`backend.failed.{TS}`（回滚产生）保留至少一个发布周期用于排查/回滚；确认稳定后人工清理。
- `snapshots/` 快照含敏感信息，目录权限私有、文件 0600，保留至少一个发布周期；不要提交入仓库。

## 9. 变更记录
- 0.1.0（2026-12-18）：初版（PHASE_11a）。沿用 `ocap-deploy` 物理机 tar 流程与画像 P7 测试环境；覆盖 `cyber.0008_kb_folders` 迁移、后端/worker 重启、前端静态原子替换、nginx 预计不改动；预检含迁移基线/资料计数/迁移 plan 门控；回滚逆序含 `[MANUAL_ROLLBACK_REQUIRED]` 迁移风险与数据保留策略；无生产环境、无 Docker/逐文件部署。
