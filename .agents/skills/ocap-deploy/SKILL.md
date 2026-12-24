---
name: ocap-deploy
description: 把 ocap 后端（Django/gunicorn）和 Web 前端（Vue SPA 静态产物）部署到树莓派测试环境，或按 tar 快照锚点回滚。用于"部署到测试环境/树莓派""更新测试机""回滚测试环境"。不适用：生产环境（画像 P7 中不存在）、微信小程序构建与发布（RU-4）、Freeark 自身的部署、任何容器化部署。skill 本身不构成部署授权，必须有用户当轮明确授权。
---

# ocap-deploy：ocap 测试环境部署与回滚

依据：`project_workspace/ocap/deployment/deployment_plan.md`（1.1.0，含 DEPLOY-009 timer）、`cicd_pipeline.md`（1.2.0），以及 `deployment_report.md`（1.0.0）的实际执行经验。步骤编号 DEPLOY-NNN / ROLLBACK-NNN 与计划一一对应。

## 0. 授权与安全（先读）

- 部署只能在用户**当轮**消息明确授权后执行（画像 P7：测试环境"部署需用户确认=是"）。skill 被加载、被引用、出现在文档里，都不构成授权。没有授权就只做预检的阅读与方案说明，不连接目标机。
- 不写入任何凭据值。`.env` 只引用路径 `/home/yangyang/ocap/backend/.env` 与键名（如 `DB_SSL_DISABLED`、`SMS_GATEWAY_BACKEND`、`WECHAT_*`），不 `cat` 它，不把内容贴进输出或文档。
- 画像 P8 禁用，不得使用：
  - Docker / 任何容器化方案；
  - pscp 逐文件上传（必须整包 tar 后 scp）；
  - 提交 `makemigrations` 全量产物（迁移必须手写、单 app 范围）；
  - 测试连接生产数据库（本项目无生产环境）。
- 回滚不得使用 `git reset --hard`、`git clean`、`git stash`（目标机无 git，也不应有）；只用 tar 快照解包。
- 画像 P9：除 E2 外子代理不得 ssh / 部署；E2 须用户当轮授权，每条 ssh/scp 仍经 ask 规则确认。
- 用户未授权 push 时，不得以“提交已在远端”为前置；以本地 HEAD/工作树打包，记录 `git rev-parse HEAD` 与 `git status --short` 摘要作为版本标识，部署后建议用户提交并推送。

## 1. 适用范围与前置条件

- 范围：后端代码 + 依赖 + 迁移 + 重启；前端构建产物替换；按需更新 ocap 自己的 nginx 站点；确保 `ocap-run-due-jobs` timer（RU-2，DEPLOY-009）。不含小程序（RU-4）。不改 Freeark nginx 配置。
- 前置：
  1. 版本标识已记录：`git rev-parse HEAD` 与 `git status --short` 摘要（未授权 push 时以本地工作树打包；已授权 push 时再要求与 `git ls-remote origin main` 一致）。
  2. 能通过 SSH 免密登录目标机并有 sudo。
  3. 目标机 `/home/yangyang/ocap/backend/.env` 已存在（含 `DB_SSL_DISABLED=1`、数据库连接、`SMS_GATEWAY_BACKEND=console`），且 `DJANGO_SECRET_KEY` 非空（代码缺该键时拒绝启动，见 §4 第 12 项）。
  4. 本地迁移无漂移（见 §4 第 7 项）。

## 2. 接入方式与变量

SSH/scp 目标写成变量，先设置再执行。两种接入方式二选一：

```bash
# 方式 A：外网（Claude 主会话/开发机在内网之外，默认用这条）
# 阿里云 VPS + frp → 树莓派:22，密钥认证。首次连接必须核对主机 ED25519 指纹：
#   SHA256:TfpCSrSLuK1UspD2mpikebK0bE0IFnPH8bSigERWnmk
# 指纹不一致 → 停止并上报，不得接受。
OCAP_HOST=47.109.197.217
OCAP_PORT=57279

# 方式 B：内网（开发机在 192.168.31.x 网段）
# OCAP_HOST=192.168.31.51
# OCAP_PORT=22

# 注意：ocap 已使用独立域名 https://www.cyber-maple.site/，不再走 https://ai-freeark.xin/ocap/。
# 不要把 ai-freeark.xin/ocap 作为部署后验证入口，也不要修改 Freeark 的 nginx 配置。
# ai-freeark.xin:9999 不可用（2026-11-08 实测 Connection refused），不要使用。

OCAP_USER=yangyang
OCAP_SSH="ssh -p $OCAP_PORT $OCAP_USER@$OCAP_HOST"
OCAP_SCP="scp -P $OCAP_PORT"          # scp 的端口参数是大写 -P
OCAP_DEST="$OCAP_USER@$OCAP_HOST"
```

引号规则（出错会让回滚静默失效）：

- `$OCAP_SSH '<远端命令>'`：单引号内的 `$VAR` 在**远端**展开（通常为空）。远端命令里要用本地变量（尤其是锚点 `TS`）时，用双引号包住远端命令，或先 `echo` 出完整命令核对再执行。
- `$OCAP_SSH` 不加引号使用（依赖分词），不要写成 `"$OCAP_SSH"`。
- 远端命令里自己要展开的东西（如 `$(date ...)`、远端环境变量）在双引号中写 `\$`。
- scp 目标写 `"$OCAP_DEST:/tmp/"`。

## 3. 环境常量与同机共存约束

| 项 | 值 |
|---|---|
| 部署根 / 后端 / 前端静态 / 快照 | `/home/yangyang/ocap` / `.../backend` / `.../web/maple`（独立域名根）与 `.../web/ocap`（内网 8090 `/ocap/` 兼容路径） / `.../snapshots` |
| 后端服务 | `ocap-backend.service`（gunicorn `127.0.0.1:9000`） |
| Cyber 任务 worker | `ocap-cyber-worker.service`（`run_cyber_worker`，实际执行问答复核；代码更新后必须同步重启，否则进程内仍是旧模块） |
| ocap nginx 站点 | `/etc/nginx/sites-available/ocap`（监听 8090；含内网 server 与 `www.cyber-maple.site` server，后者 `root /home/yangyang/ocap/web/maple`、`rewrite ^/ocap/(.*)$ /$1 last;`） |
| Freeark nginx | `/etc/nginx/sites-enabled/freeark`（**不再修改**，仅做共存基线检查） |
| 数据库 | MySQL `192.168.31.98:3306`，库 `ocap` |
| 访问入口 | 内网 `http://192.168.31.51:8090/ocap/`；外网 `https://www.cyber-maple.site/`（无 `/ocap/` 前缀，已弃用 `https://ai-freeark.xin/ocap/`） |
| 前端构建参数 | `VITE_API_BASE=/ocap/api/v1`，`--base=/ocap/`；独立域名 server 通过 `rewrite ^/ocap/(.*)$ /$1 last;` 将 `/ocap/api/...`、`/ocap/assets/...` 映射到 `/api/...`、`/assets/...` |

Freeark 同机共存（画像 P7，不得违反）：

- 目标机上同时运行 Freeark（uvicorn:8000、nginx:80/8080、frpc、`freeark-*` 服务与 timer）。ocap 不得占用 8000/8080/80，不得占用其服务名、代码目录、数据库库名。
- 只允许改：`/home/yangyang/ocap/**`、`/etc/nginx/sites-available/ocap`、`ocap-backend.service`。**不要修改 `/etc/nginx/sites-enabled/freeark`**；旧版曾要求在其中加 `location ^~ /ocap/`，因 ocap 已改用独立域名，该做法已废弃。
- 禁止重启/停止任何 `freeark-*` 服务；禁止改 Freeark 代码、数据库、nginx 配置。
- nginx 只用 `reload`，不用 `restart`；只有在 `/etc/nginx/sites-available/ocap` 有改动时才需要更新并 reload。
- 独立域名依赖 `/etc/nginx/sites-available/ocap` 中 `www.cyber-maple.site` server 块的 `^~ /api/`、`^~ /assets/` 与 `/ocap/` rewrite；不要删改这些规则。

## 4. 预检

在目标机执行（`$OCAP_SSH '...'`，均为只读命令；需要时逐条执行）：

| # | 检查 | 命令 | 通过标准 |
|---|---|---|---|
| 1 | 版本标识 | 本地：`git rev-parse HEAD`；`git status --short` | 已记录（未授权 push 时不要求与远端一致） |
| 2 | 磁盘 | `df -h /home` | 可用 ≥ 2 GB |
| 3 | 内存 | `free -m` | 可用 ≥ 500 MB |
| 4 | 端口归属 | `ss -ltn` | 8000/8080/80 非 ocap 占用；9000/8090 仅 ocap |
| 5 | 目标机目录 | `ls -la /home/yangyang/ocap` | 仅 `backend/`、`web/`、`snapshots/`（无未纳入快照的东西） |
| 6 | env 文件 | `test -f /home/yangyang/ocap/backend/.env && echo OK` | `OK`（不打印内容） |
| 7 | 迁移无漂移 | 本地 `backend/`：`python manage.py makemigrations --check --dry-run --settings=config.test_settings` | 退出码 0。非 0 说明模型有未反映到迁移的变更：**停止**，交回开发修复（手写 scoped 迁移，提交推送后再部署）。不得在目标机上生成迁移，也不得提交 makemigrations 全量产物 |
| 8 | 依赖可装 | `cd /home/yangyang/ocap/backend && venv/bin/pip install --dry-run -r requirements.txt`（DEPLOY-002 解包新 requirements 之后、DEPLOY-003 之前执行） | 退出码 0 |
| 9 | 迁移状态 | 同目录：`set -a && . ./.env && set +a && venv/bin/python manage.py showmigrations --plan > /tmp/mig_before.txt; grep -c "^\[ \]" /tmp/mig_before.txt` | 无报错；未应用条数为 0（与“自 a7d7fcd 无新增迁移”一致）。本地 `git diff --name-status a7d7fcd HEAD -- backend/apps \| grep migrations` 应无 `A` |
| 10 | nginx 语法 | `sudo nginx -t` | `syntax is ok` / `test is successful` |
| 11 | Freeark 基线 | `curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080/` | `200` |
| 12 | SECRET_KEY 非空（不打印值） | `grep -Eq "^DJANGO_SECRET_KEY=.+" /home/yangyang/ocap/backend/.env && echo SECRET_KEY_SET` | 输出 `SECRET_KEY_SET`；不 `cat .env`。`DJANGO_ALLOWED_HOSTS` 同理 |
| 13 | timer 当前状态 | `systemctl list-unit-files "ocap-run-due-jobs*" --no-legend` | 已存在且 `enabled/active` 时记录状态，DEPLOY-009 跳过安装；无输出时由 DEPLOY-009 新安装 |

预检或 DEPLOY-001 失败、目标机尚无变更 → 停止，报告 `DEPLOYMENT_FAILED`，无需回滚。

## 5. 部署步骤

### DEPLOY-001：生成回滚锚点（目标机）　回滚：ROLLBACK-001

锚点 = 时间戳 `TS`。在**本地**取得一次并在后续所有步骤复用，避免多次 `date` 产生不同值：

```bash
TS=$($OCAP_SSH 'date +%Y%m%d%H%M%S')
echo "ANCHOR_TS=$TS"                       # 记录到会话/报告中，回滚全靠它
$OCAP_SSH "mkdir -p /home/yangyang/ocap/snapshots \
 && sudo tar czf /home/yangyang/ocap/snapshots/backend-$TS.tar.gz -C /home/yangyang/ocap backend \
 && sudo tar czf /home/yangyang/ocap/snapshots/web-$TS.tar.gz -C /home/yangyang/ocap web \
 && sudo cp /etc/nginx/sites-available/ocap /etc/nginx/sites-available/ocap.bak_$TS"
# 核验：快照可列出、大小非零
$OCAP_SSH "tar tzf /home/yangyang/ocap/snapshots/backend-$TS.tar.gz | head -3; tar tzf /home/yangyang/ocap/snapshots/web-$TS.tar.gz | head -3; ls -l /home/yangyang/ocap/snapshots/*-$TS.tar.gz /etc/nginx/sites-available/ocap.bak_$TS"
```

这里用双引号，`$TS` 在本地展开，是有意为之。预期：2 份 tar 快照 + 1 份 ocap nginx 备份；不备份也不修改 Freeark 配置。快照与备份保留 ≥ 7 天。

### DEPLOY-002：打包并上传后端（开发机 → 目标机）　回滚：ROLLBACK-002

```bash
# 开发机仓库根
tar --exclude='__pycache__' --exclude='venv' --exclude='.env' --exclude='var' --exclude='db.sqlite3' \
    -czf /tmp/ocap_backend.tar.gz -C backend .
$OCAP_SCP /tmp/ocap_backend.tar.gz "$OCAP_DEST:/tmp/"
$OCAP_SSH 'tar xzf /tmp/ocap_backend.tar.gz -C /home/yangyang/ocap/backend'
```

预期：源码更新，`venv/` 与 `.env` 未被覆盖。注意：解包只覆盖与新增，**不会删除**已从仓库移除的旧文件。

### DEPLOY-003：同步依赖（目标机）　回滚：ROLLBACK-003

```bash
$OCAP_SSH 'cd /home/yangyang/ocap/backend && venv/bin/pip install -r requirements.txt'
```

预期：`Requirement already satisfied` 或 `Successfully installed …`，退出码 0。

### DEPLOY-004：数据库迁移（目标机）　回滚：ROLLBACK-004
`[MANUAL_ROLLBACK_REQUIRED: 迁移的逆向操作；删除表/字段/改类型会丢失数据，迁移后写入的数据也会丢失。执行回滚前必须由人确认库内无业务数据或已 mysqldump 备份]`

```bash
$OCAP_SSH 'cd /home/yangyang/ocap/backend && set -a && . ./.env && set +a && venv/bin/python manage.py migrate --noinput'
```

预期：`No migrations to apply` 或 `Applying … OK`。执行前**先记录当前迁移状态**以便回滚定位：`showmigrations --plan`（同样需先加载 `.env`）输出存入会话。若出现"检测到模型变更未生成迁移"之类提示，按 §4 第 7 项处理，不要在目标机生成迁移。

### DEPLOY-005：重启后端（目标机）　回滚：ROLLBACK-005

```bash
$OCAP_SSH 'sudo systemctl restart ocap-backend && sudo systemctl restart ocap-cyber-worker && sleep 2 && systemctl is-active ocap-backend ocap-cyber-worker'
$OCAP_SSH 'sudo journalctl -u ocap-backend -n 30 --no-pager; sudo journalctl -u ocap-cyber-worker -n 20 --no-pager'
```

预期：两者均 `active`；日志无 `Traceback`。

`ocap-cyber-worker` 必须重启：问答复核等 cyber 任务在该独立进程内运行，Python 模块不会随源码替换自动重新加载，只重启 `ocap-backend` 会让 worker 继续执行旧代码。

### DEPLOY-006：构建并替换前端静态（开发机 → 目标机）　回滚：ROLLBACK-006

```bash
# 开发机仓库根（bash；Windows PowerShell 用 $env:VITE_API_BASE='/ocap/api/v1' 设置变量，其余相同）
VITE_API_BASE=/ocap/api/v1 npm --prefix frontend run build -- --base=/ocap/
tar -czf /tmp/frontend_dist.tar.gz -C frontend/dist .
$OCAP_SCP /tmp/frontend_dist.tar.gz "$OCAP_DEST:/tmp/"
# 先更新内网兼容目录 web/ocap，再以它生成独立域名目录 web/maple，并保留 maple 上一版备份
$OCAP_SSH "rm -rf /home/yangyang/ocap/web/ocap/* && tar xzf /tmp/frontend_dist.tar.gz -C /home/yangyang/ocap/web/ocap \
 && rm -rf /home/yangyang/ocap/web/maple.new && cp -a /home/yangyang/ocap/web/ocap /home/yangyang/ocap/web/maple.new \
 && mv /home/yangyang/ocap/web/maple /home/yangyang/ocap/web/maple.previous-$TS \
 && mv /home/yangyang/ocap/web/maple.new /home/yangyang/ocap/web/maple"
```

预期：`web/ocap/index.html` 与 `web/maple/index.html` 均存在且内容一致，资源路径以 `/ocap/assets/` 开头。独立域名 server 通过 `/ocap/` rewrite 提供 `/assets/` 与 `/api/` 静态/接口访问；`web/maple` 为新域名实际 root，必须与 `web/ocap` 同步更新。vite 对大 chunk 的体积警告不影响功能。

### DEPLOY-007：更新 nginx 配置（目标机，仅配置有改动时）　回滚：ROLLBACK-007

配置未变则跳过（上次部署即跳过）。改动前确认 DEPLOY-001 已备份。**只允许改 `/etc/nginx/sites-available/ocap`，不得修改 Freeark 配置。**要点：

- `/etc/nginx/sites-available/ocap` 内网 server：`listen 8090; root /home/yangyang/ocap/web;`；`location = /` → `302 /ocap/`；`location /ocap/api/` 与 `location /api/` → `proxy_pass http://127.0.0.1:9000;`；`location /ocap/` → `try_files $uri $uri/ /ocap/index.html;`
- `/etc/nginx/sites-available/ocap` 独立域名 server：`server_name www.cyber-maple.site cyber-maple.site; root /home/yangyang/ocap/web/maple;`；`rewrite ^/ocap/(.*)$ /$1 last;`；`location ^~ /api/`、`location ^~ /assets/` 及 SPA 回退 `try_files $uri $uri/ /index.html;`。
- 历史上曾要求在 `/etc/nginx/sites-enabled/freeark` 增加 `location ^~ /ocap/`，该方案已废弃；不要恢复或添加这段。
- 校验：`$OCAP_SSH 'sudo nginx -t'`，预期 `syntax is ok` / `test is successful`。校验失败不得 reload，直接 ROLLBACK-007。

### DEPLOY-008：reload nginx（目标机，随 007）　回滚：ROLLBACK-008

```bash
$OCAP_SSH 'sudo systemctl reload nginx && systemctl is-active nginx'
```

预期：`active`。不得 `restart`（会中断 Freeark 连接）。

### DEPLOY-009：确保 ocap-run-due-jobs timer（目标机）　回滚：ROLLBACK-009

模板在仓库 `deploy/systemd/ocap-run-due-jobs.{service,timer}`（service 为 oneshot，User=yangyang，WorkingDirectory 为 backend，用 venv python，`EnvironmentFile` 指向 `backend/.env`；timer 每分钟，Persistent=true）。放在最后一步：新代码和重启验证完成后再启用。

若预检第 13 项显示 timer 已安装且 `enabled/active`，跳过安装步骤，只核验运行状态；若不存在，再执行安装：

```bash
tar -czf /tmp/ocap_systemd.tar.gz -C deploy/systemd ocap-run-due-jobs.service ocap-run-due-jobs.timer
$OCAP_SCP /tmp/ocap_systemd.tar.gz "$OCAP_DEST:/tmp/"
$OCAP_SSH 'rm -rf /tmp/ocap_systemd && mkdir /tmp/ocap_systemd && tar xzf /tmp/ocap_systemd.tar.gz -C /tmp/ocap_systemd \
  && sudo install -m 644 /tmp/ocap_systemd/ocap-run-due-jobs.service /tmp/ocap_systemd/ocap-run-due-jobs.timer /etc/systemd/system/ \
  && sudo systemd-analyze verify /etc/systemd/system/ocap-run-due-jobs.service /etc/systemd/system/ocap-run-due-jobs.timer \
  && sudo systemctl daemon-reload && sudo systemctl enable --now ocap-run-due-jobs.timer'
$OCAP_SSH 'systemctl is-enabled ocap-run-due-jobs.timer; systemctl is-active ocap-run-due-jobs.timer; systemctl list-timers --no-pager | grep ocap-run-due-jobs'
```

预期：`enabled`、`active`，list-timers 有 NEXT。只 enable timer，不 enable service。

## 6. 部署后验证

| 检查 | 命令 / URL | 成功标准 |
|---|---|---|
| 后端存活 | `$OCAP_SSH 'systemctl is-active ocap-backend'` | `active` |
| Cyber worker 存活 | `$OCAP_SSH 'systemctl is-active ocap-cyber-worker'` | `active` |
| 后端日志 | `$OCAP_SSH "sudo journalctl -u ocap-backend --since '-5 min' --no-pager"` | 无 `Traceback` / `ERROR` |
| 管理端 API 可达 | 目标机上 `curl -s -o /dev/null -w '%{http_code}' -X POST http://127.0.0.1:9000/api/v1/admin/auth/login`（错误凭据，不使用真实口令） | 400/401（非 5xx/连接失败） |
| DEF-006 后登录接口可用 | `$OCAP_SSH "curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d '{\"identifier\":\"nobody_$TS\",\"password\":\"wrong\"}' http://127.0.0.1:9000/api/v1/auth/login/password"` | `400`（`LOGIN_FAILED`） |
| timer 已注册 | `$OCAP_SSH 'systemctl list-timers --no-pager \| grep ocap-run-due-jobs'` | 有一行，NEXT 非 `n/a` |
| 手动执行一次任务 | `$OCAP_SSH 'sudo systemctl start ocap-run-due-jobs.service; echo exit=$?; systemctl show ocap-run-due-jobs.service -p Result -p ExecMainStatus'` | `exit=0`，`Result=success`，`ExecMainStatus=0`；此次执行会真实运行到期任务/清理，在报告中记录 |
| 内网前端 | `GET http://192.168.31.51:8090/ocap/` | 200，`text/html` |
| 内网静态 | `GET http://192.168.31.51:8090/ocap/assets/<构建产物>.js` | 200，非空 |
| 外网前端 | `GET https://www.cyber-maple.site/` | 200，返回最新构建的 index.html |
| 外网静态 | `GET https://www.cyber-maple.site/ocap/assets/<构建产物>.js` | 200，非空（独立域名 server rewrite 到 `/assets/`） |
| SPA 回退 | `GET https://www.cyber-maple.site/admin/login` | 200，返回 index.html |
| 独立域名接口 | `GET https://www.cyber-maple.site/api/v1/cyber/meditations` | 401（未登录，表示已代理到后端）；`/ocap/api/v1/...` 同样可用 |
| 独立域名 root 一致性 | 目标机比较 `web/maple/index.html` 与 `web/ocap/index.html` | sha256 一致 |
| Freeark 未受影响 | `GET https://ai-freeark.xin/` 或目标机 `http://127.0.0.1:8080/` | 200（不再验证 ai-freeark.xin/ocap） |
| Freeark 服务 | `$OCAP_SSH 'systemctl --state=failed --no-pager'` | 无 `freeark-*`、`ocap-*` 失败单元 |
| 端口归属 | `$OCAP_SSH 'ss -ltnp'` 过滤 8000/8080/8090/9000 | 8000/8080 属 Freeark，8090/9000 属 ocap |

写库的冒烟（如登录以外的写入）数据必须唯一化。全部通过 → `DEPLOYED_SUCCESSFULLY`；部分失败 → `DEPLOYED_WITH_ISSUES`，列出失败项，由用户决定是否回滚。

## 7. 回滚（逆序；锚点为 DEPLOY-001 的 `TS`）

任一 DEPLOY 步骤失败且目标机已有变更 → 立即停止后续步骤，从失败步骤起逆序执行对应 ROLLBACK。遇 `[MANUAL_ROLLBACK_REQUIRED]` 步骤（ROLLBACK-004，或 DEPLOY-009 之后已生成/已清理的数据）→ 暂停，由人决定，不自行处理。

**执行前核验锚点变量**（必须做）：

```bash
TS=<DEPLOY-001 记录的值>
echo "$TS" | grep -Eq '^[0-9]{14}$' || { echo "TS 非法，停止"; }
$OCAP_SSH "ls -l /home/yangyang/ocap/snapshots/backend-$TS.tar.gz /home/yangyang/ocap/snapshots/web-$TS.tar.gz /etc/nginx/sites-available/ocap.bak_$TS"
```

三个文件都存在才继续。下面所有远端命令用双引号，使 `$TS` 在本地展开；执行前可先 `echo` 命令核对。

- **ROLLBACK-009**（仅当 timer 由本次 DEPLOY-009 新安装时执行；部署前已存在则跳过并保留）：
  ```bash
  $OCAP_SSH 'sudo systemctl disable --now ocap-run-due-jobs.timer; sudo systemctl stop ocap-run-due-jobs.service; \
    sudo rm -f /etc/systemd/system/ocap-run-due-jobs.timer /etc/systemd/system/ocap-run-due-jobs.service; \
    sudo systemctl daemon-reload; sudo systemctl reset-failed "ocap-run-due-jobs*"'
  $OCAP_SSH 'systemctl list-unit-files "ocap-run-due-jobs*" --no-legend | wc -l'    # 期望 0
  ```
  已生成的报表/已清理的过期数据不随之撤销（见部署计划“不可逆步骤汇总”）。
- **ROLLBACK-008**（对应 DEPLOY-008）：无持久状态，真正恢复由 007 完成。
- **ROLLBACK-007**（恢复 ocap nginx 配置；不动 Freeark）：
  ```bash
  $OCAP_SSH "sudo cp /etc/nginx/sites-available/ocap.bak_$TS /etc/nginx/sites-available/ocap \
   && sudo nginx -t && sudo systemctl reload nginx"
  $OCAP_SSH 'curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8080/'    # Freeark 期望 200
  ```
- **ROLLBACK-006**（恢复前端；只动 `web/`，同时恢复 `web/ocap` 与 `web/maple`）：
  ```bash
  $OCAP_SSH "sudo rm -rf /home/yangyang/ocap/web/ocap /home/yangyang/ocap/web/maple && sudo tar xzf /home/yangyang/ocap/snapshots/web-$TS.tar.gz -C /home/yangyang/ocap"
  $OCAP_SSH 'ls -l /home/yangyang/ocap/web/ocap/index.html /home/yangyang/ocap/web/maple/index.html'
  ```
- **ROLLBACK-005**（重启回旧代码）：须在 ROLLBACK-002 恢复代码之后执行 `$OCAP_SSH 'sudo systemctl restart ocap-backend && sleep 2 && systemctl is-active ocap-backend'`，并查日志无 Traceback。
- **ROLLBACK-004**（撤销迁移）`[MANUAL_ROLLBACK_REQUIRED: 删表/删字段不可恢复，迁移后写入的数据会丢失；确认库无业务数据或已 mysqldump 备份后，由人决定]`：
  ```bash
  $OCAP_SSH 'cd /home/yangyang/ocap/backend && set -a && . ./.env && set +a && venv/bin/python manage.py migrate <app> <上一个迁移名>'
  ```
  `<app>` 与 `<上一个迁移名>` 取自 DEPLOY-004 前记录的 `showmigrations --plan`，按迁移清单逆序逐个 app 执行。注意：必须在旧代码恢复**之前**执行（旧代码里没有新迁移文件，无法反向迁移）；因此实际顺序为 004 → 002 → 005。收尾：确认应用与库结构一致。
- **ROLLBACK-003**（卸载新增依赖，通常不需要）：按 requirements 差异 `venv/bin/pip uninstall -y <包>`；恢复 backend 快照时 `venv/` 已随快照回到旧状态，一般无需单独做。
- **ROLLBACK-002**（恢复后端代码；禁止 git reset / clean）：
  ```bash
  $OCAP_SSH "sudo rm -rf /home/yangyang/ocap/backend && sudo tar xzf /home/yangyang/ocap/snapshots/backend-$TS.tar.gz -C /home/yangyang/ocap"
  ```
  `.env` 与 `venv/` 随快照恢复。随后执行 ROLLBACK-005 的重启。
- **ROLLBACK-001**：无需执行。

回滚失败 → 停止，写清各步骤已部署/已回滚/状态未知，交人工干预，报告 `ROLLBACK_FAILED`。

## 8. 记录要求

每个已执行步骤记录：命令、开始时间、耗时、输出尾部、结果；未执行的步骤不得标 SUCCESS。输出与报告中不含凭据。

## 9. 已知问题与缺口

已知问题 / 状态：

1. **CR-023**：已修复（0003 迁移改为手写，PM 以 AST 比对确认与原文件等价；自 `a7d7fcd` 无新增迁移文件）。预检第 7、9 项继续防止复发；不得用 Django 6.x 生成或校验迁移。
2. **CR-018**：已有模板 `deploy/systemd/ocap-run-due-jobs.{service,timer}`，由 DEPLOY-009 幂等确保（已存在则只核验）。`ocap-backend.service` 的受控模板仍不在仓库中（目标机现有单元为准）。

其他已知缺口：

- timer 频率按 IFC-140/ADR-013 为每分钟；负载高可改 `OnCalendar=hourly`。
- 目标机无 git，回滚锚点为时间戳 + tar 快照，无提交号对应；未授权 push 时版本标识为本地 HEAD + 工作树摘要。
- 短信为 `console` 替身，微信未配置，上线前需补齐 `WECHAT_*`。
- 外网 SSH 入口为 57279 通道（§2）；`ai-freeark.xin:9999` 不可用。
