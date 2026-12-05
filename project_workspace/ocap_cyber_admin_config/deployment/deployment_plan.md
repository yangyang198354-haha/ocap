---
feature: ocap_cyber_admin_config
phase: PHASE_11a 部署计划
doc_type: deployment_plan
status: APPROVED
version: 1.0.0
created_at: 2026-12-05T13:50:00+08:00
updated_at: 2026-12-05T13:50:00+08:00
owner: sdlc-devops-engineer
invocation: cyber-admin-GROUP_E1-001
---

# 部署计划 — ocap_cyber_admin_config

## 0. 目标与约束

**目标**：把赛博供应方配置迁入管理后台（DB 单行 `CyberProviderSetting` + `CyberConfigAudit`），在管理后台导航新增「赛博」菜单及供应方配置页，提供对 worker/backend 的重启生效动作；发布到 **测试环境**。

**目标环境**：192.168.31.51，用户 `yangyang`，免密 SSH（`ssh -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL yangyang@192.168.31.51`）。MySQL `ocap` @ 192.168.31.98。无生产环境。

**硬约束**（违反即终止并回滚）：
1. 仅测试环境；不得触碰 Freeark（uvicorn:8000、nginx:80/8080、frpc、其目录/DB/服务）。
2. 禁用 Docker、pscp、`makemigrations` 全量输出（仅 scoped）。
3. 不做 `git reset`/`git clean`；回滚用 tar 快照恢复（M-DE-006）。
4. 迁移 0002 标 `[MANUAL_ROLLBACK_REQUIRED]`（M-DE-017）。
5. nginx 仅在确需改动时 `reload`（不用 `restart`），改前必备份；本特性 **预计无需 nginx 改动**。
6. E2 执行需用户当轮明确授权（逐字复述发布动作并等待确认）。
7. **发布范围门控**：当前工作树含本特性之外的在途改动；`ocap-deploy` tar 会整体发布 `backend/`。E2 前 PM 必须与用户确认发布范围（commit 本特性 vs 接受在途改动一并发布），以确认后的文件清单/提交为制品来源。

**版本锚点**：本地 HEAD `4b2127f` + 工作树状态 + 后端/前端 tar 的 SHA256 + 部署时间戳 `$TS`（M-DE-006）。目标当前后端 `deployed_backend_commit` 为 `435812f`（`4b2127f` 祖先）。

## 1. 受影响运行单元与制品

| 运行单元 | 制品 | 路径（目标） | 服务 |
|---|---|---|---|
| 后端 Django（gunicorn） | `backend/` 源码（含 cyber app + 本特性） | `/home/yangyang/ocap/backend` | `ocap-backend`（127.0.0.1:9000） |
| 赛博 worker | 同后端源码（worker 复用 backend 目录） | `/home/yangyang/ocap/backend` | `ocap-cyber-worker` |
| Web 静态 | `frontend/dist` 构建产物 | `/home/yangyang/ocap/web/ocap`（M-DE-046） | nginx 静态 |
| 数据库 | 迁移 0002 | MySQL `ocap` 库 | — |
| 运维 | sudo 包装脚本 + sudoers | `/usr/local/sbin/ocap-cyber-restart`、`/etc/sudoers.d/ocap-cyber-restart` | — |

**worker 复用 backend 代码**：`ocap-cyber-worker.service` 的 `WorkingDirectory=/home/yangyang/ocap/backend`、`ExecStart=/home/yangyang/ocap/cyber/venv/bin/python manage.py run_cyber_worker`。后端代码覆盖即同时更新 worker 逻辑，无需单独发布 worker 代码。

## 2. 预检清单（PRECHECK，DEPLOY 前全部 PASS 方可继续）

| # | 检查 | 命令（目标机，免密 ssh） | 期望 |
|---|---|---|---|
| P-01 | SSH 免密可达 | `ssh ... yangyang@192.168.31.51 'echo OK'` | OK，非交互 |
| P-02 | 磁盘/内存 | `df -h /home /tmp; free -m` | /home 剩余 >2G |
| P-03 | 后端 .env 存在 | `test -f /home/yangyang/ocap/backend/.env && echo ENV_OK` | ENV_OK |
| P-04 | worker.env 存在 | `test -f /home/yangyang/ocap/cyber/worker.env && echo WENV_OK` | WENV_OK（保留作 env fallback） |
| P-05 | Django 系统检查 | `cd backend && set -a && . ./.env 2>/dev/null; set +a; ./venv/bin/python manage.py check --settings=config.test_settings` | 无 error |
| P-06 | nginx 语法 | `sudo nginx -t` | syntax OK |
| P-07 | Freeark 基线 | `curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/` | 200（或 Freeark 既有状态） |
| P-08 | 当前服务状态 | `systemctl is-active ocap-backend ocap-cyber-worker` | 均 active |
| P-09 | 迁移基线 | `cd backend && ... ./venv/bin/python manage.py showmigrations cyber --settings=config.test_settings` | 记录当前 cyber 迁移状态（0001 已应用，0002 未应用） |
| P-10 | gunicorn 运行用户（用于 sudoers） | `systemctl show ocap-backend -p User --value` | 记录运行用户 `$RUNUSER`（预期 `yangyang` 或 `www-data`） |
| P-11 | 发布范围确认 | PM 与用户确认制品来源（工作树/提交） | 有用户确认记录 |

P-09 仅记录基线；0002 的「恰为新迁移 1 行」门控放到代码覆盖之后（P-DE-050）。

## 3. 部署步骤（DEPLOY）

> `$TS` = 部署时间戳（如 `20261205140000`）。`$BACKEND_TAR` / `$WEB_TAR` = 本地制品路径。每步记录 stdout/stderr 到 deployment_report；失败立即 STOP 并进入第 5 节回滚。

### DEPLOY-001：回滚锚点快照（目标机）
- 后端代码快照：`tar -czf /home/yangyang/ocap/snapshots/backend-$TS.tar.gz -C /home/yangyang/ocap backend --exclude=backend/venv --exclude=backend/.env --exclude=backend/var`
- Web 静态快照：`tar -czf /home/yangyang/ocap/snapshots/web-$TS.tar.gz -C /home/yangyang/ocap web/ocap`
- 数据库快照（仅 cyber 相关表 + 全库兜底，M-DE-017）：
  - `mysqldump --skip-ssl -h 192.168.31.98 ... ocap > /home/yangyang/ocap/snapshots/db-$TS.sql`（凭据取自 backend/.env；`--skip-ssl` 因目标自签证书，M-DE-008）
  - 如可枚举，额外 `mysqldump ... ocap cyber_providersetting cyber_configaudit > /home/yangyang/ocap/snapshots/db-cyber-$TS.sql`（表不存在则跳过，不阻断）
- nginx 备份：`sudo cp -a /etc/nginx/sites-available/ocap /home/yangyang/ocap/snapshots/nginx-ocap-$TS.bak`
- 记录快照清单与 tar SHA256。

### DEPLOY-002：后端打包 + 上传 + 解包覆盖（开发机 → 目标）
- 开发机打包（排除 venv/.env/var/缓存）：
  `tar -czf backend-$TS.tar.gz -C backend . --exclude=venv --exclude=.env --exclude=var --exclude=__pycache__ --exclude='*.pyc'`
- `scp backend-$TS.tar.gz yangyang@192.168.31.51:/tmp/`
- 目标解包覆盖：`tar -xzf /tmp/backend-$TS.tar.gz -C /home/yangyang/ocap/backend`
- 校验制品存在：`test -f /home/yangyang/ocap/backend/apps/cyber/migrations/0002_provider_config.py && test -f /home/yangyang/ocap/backend/apps/cyber/services.py && echo BACKEND_OK`

### DEPLOY-003：安装 sudo 包装脚本 + sudoers（目标机，本特性新增运维件）
- 写入 `/usr/local/sbin/ocap-cyber-restart`（root 所有，755），内容（白名单校验，防注入）：
  ```bash
  #!/bin/bash
  set -euo pipefail
  TARGET="${1:-}"
  case "$TARGET" in
    worker) systemctl restart ocap-cyber-worker ;;
    all)    systemctl restart ocap-cyber-worker ocap-backend ;;
    *) echo "invalid target: $TARGET" >&2; exit 2 ;;
  esac
  systemctl is-active --quiet ocap-cyber-worker || { echo "worker not active after restart" >&2; exit 1; }
  echo "restarted: $TARGET"
  ```
  写入方式：`sudo tee /usr/local/sbin/ocap-cyber-restart >/dev/null <<'EOF' ... EOF`，然后 `sudo chmod 755 /usr/local/sbin/ocap-cyber-restart`。
- 写入 sudoers（仅授权后端运行用户 `$RUNUSER` 免密执行该脚本，限命令精确匹配）：
  `echo '$RUNUSER ALL=(root) NOPASSWD: /usr/local/sbin/ocap-cyber-restart *' | sudo tee /etc/sudoers.d/ocap-cyber-restart`，`sudo chmod 440 /etc/sudoers.d/ocap-cyber-restart`。
- 校验 sudoers 语法：`sudo visudo -cf /etc/sudoers.d/ocap-cyber-restart` → 必须 OK。
- 冒烟：以 `$RUNUSER` 身份非交互验证可用 `sudo -n /usr/local/sbin/ocap-cyber-restart worker`（注意：此步会真实重启 worker，放在迁移与服务就绪之后执行；若担心，可仅做 `sudo -n true` 不可行 → 改用 `sudo -l -U $RUNUSER` 列出权限确认，不在部署中真实触发）。**实际重启验证留给 DEPLOY-006 / V-04。**

### DEPLOY-004：同步 Python 依赖（目标机，预期无变化）
- `cd /home/yangyang/ocap/backend && ./venv/bin/pip install -r requirements.txt`
- 本特性无新增依赖，预期无变化；若出现失败则 STOP。

### DEPLOY-005：应用迁移 0002（目标机）`[MANUAL_ROLLBACK_REQUIRED]`
- 先只读预览门控：`cd backend && set -a && . ./.env; set +a; ./venv/bin/python manage.py migrate --plan --settings=config.settings`（或正式 settings）→ 预期恰 1 行新迁移 `cyber.0002_provider_config`（P-DE-050：此门控在代码覆盖后）。
- 执行：`./venv/bin/python manage.py migrate --noinput`
- 验证：`./venv/bin/python manage.py showmigrations cyber` → 0002 标 `[X]`；`./venv/bin/python -c "import django; django.setup(); from apps.cyber.models import CyberProviderSetting, CyberConfigAudit; print(CyberProviderSetting._meta.db_table, CyberConfigAudit._meta.db_table)"`（需正确 settings）→ 输出表名。
- 标记 MANUAL_ROLLBACK_REQUIRED：反向 `migrate cyber 0001` 会 DROP 新表，若部署后已产生配置/审计数据则丢失，回滚需人工评估。

### DEPLOY-006：重启服务（目标机）
- `sudo systemctl restart ocap-cyber-worker`
- `sudo systemctl restart ocap-backend`
- `sleep 3; systemctl is-active ocap-backend ocap-cyber-worker` → 均 active；否则 STOP 查 journal 并回滚。

### DEPLOY-007：前端构建 + 上传 + 原子替换（开发机 → 目标）
- 开发机构建（M-DE-047）：`$env:VITE_API_BASE='/ocap/api/v1'; npm --prefix frontend run build -- --base=/ocap/` → 记录 `built in` 行。
- 制品正确性证据：`grep -c '赛博' frontend/dist/assets/*.js`（或 `Select-String`）→ 命中 >0（供应方配置页/菜单文案）。
- 打包：`tar -czf web-$TS.tar.gz -C frontend/dist .`
- `scp web-$TS.tar.gz yangyang@192.168.31.51:/tmp/`
- 目标原子替换（M-DE-046）：
  - `mkdir -p /home/yangyang/ocap/web/ocap.new && tar -xzf /tmp/web-$TS.tar.gz -C /home/yangyang/ocap/web/ocap.new`
  - `rm -rf /home/yangyang/ocap/web/ocap.old.$TS; mv /home/yangyang/ocap/web/ocap /home/yangyang/ocap/web/ocap.old.$TS; mv /home/yangyang/ocap/web/ocap.new /home/yangyang/ocap/web/ocap`
- 校验：`ls /home/yangyang/ocap/web/ocap/index.html` 存在。

### DEPLOY-008：nginx（本特性无改动）
- 新端点 `/api/v1/admin/cyber/*` 与前端 SPA 路由均落在已有 `^~ /ocap/` / `/api/v1` 反代段内，**无需改 nginx**。P-06 已 `nginx -t` 确认现状。记录「未改动」。

### DEPLOY-009：部署后专项冒烟（目标机）
- 目标为 backend-only（无 `frontend/` 源码），**集成契约测试 TC-INT-PC-015 会因缺 `frontend/src/shared/api.js` 报错**，故冒烟排除集成层，只跑本特性单元 + E2E：
  - `cd /home/yangyang/ocap/backend && set -a && . ./.env 2>/dev/null; set +a; ./venv/bin/python manage.py test tests.unit.test_cyber_provider_config tests.e2e.test_cyber_admin_config_journey --settings=config.test_settings`
  - 预期 `Ran 19 tests` / OK / exit 0（16 单元 + 3 E2E）。
- 远程 shell 对含管道/括号的 grep 易 mangled（见错误与解决）：把测试输出重定向到文件后 `scp` 回本地用 Grep 工具分析；以 `Ran N tests` + `OK` + exit 0 判定，忽略 PowerShell RemoteException 噪声。
- 若需全量回归，另行在全仓 Linux 环境跑（目标 backend-only 树的 86 失败为部署树产物，非本特性回归，见 testing/e2e_test_report.md）。

### DEPLOY-010：人工验证 M-01 ~ M-05（见第 6 节）

## 4. 部署后验证（VERIFY）

| # | 验证 | 方式 | 期望 |
|---|---|---|---|
| V-01 | 服务存活 | `systemctl is-active ocap-backend ocap-cyber-worker` | 均 active |
| V-02 | 配置接口（脱敏） | admin token `curl GET /api/v1/admin/cyber/provider-config` | 200，`api_key` 字段为 mask，`configured` 布尔 |
| V-03 | 写入配置生效 | admin `PUT` 一个合法配置 → 再 `GET` 见更新 | 200/200，缓存即时失效（hosts 类即时生效） |
| V-04 | 重启动作 | admin `POST /api/v1/admin/cyber/provider-config/restart {"target":"worker"}` | 202 `{accepted:true}`；30s 内再发 → 429 cooldown |
| V-05 | 状态接口 | `GET /api/v1/admin/cyber/services/status` | 200 `{worker:{active:true},backend:{active:true}}` |
| V-06 | 容量需重启断言 | `PUT` 改容量 → 不重启时 worker 仍用旧容量常量（进程生命周期缓存） | 与 E2E TC-E2E-PC-002 一致；重启后生效 |
| V-07 | 审计落库 | 上述操作后查 `cyber_configaudit` 表 | 有 SUCCESS/FAILED 记录，api_key 记为 `[REDACTED]` |
| V-08 | 前端入口 | 浏览器登录管理后台 → 导航见「赛博」→ 进入供应方配置页 → 表单可保存 | 页面渲染、保存成功 |
| V-09 | Freeark 隔离 | `curl 127.0.0.1:8000` 200；`systemctl --failed` 无 freeark 相关 failed；nginx 80/8080 正常 | Freeark 未受影响 |
| V-10 | 非管理员边界 | 普通成员 token 访问 3 个端点 | 403；未认证 → 401 |

## 5. 回滚计划（ROLLBACK，逆序）

任一 DEPLOY 步骤失败或 V-* 不通过，按以下逆序回滚到 `$TS` 锚点：

| 顺序 | 步骤 | 操作 |
|---|---|---|
| RB-01 | 前端回滚 | `mv /home/yangyang/ocap/web/ocap /home/yangyang/ocap/web/ocap.failed.$TS; mv /home/yangyang/ocap/web/ocap.old.$TS /home/yangyang/ocap/web/ocap` |
| RB-02 | 重启服务（回旧代码） | `sudo systemctl restart ocap-backend ocap-cyber-worker` |
| RB-03 | 反向迁移 `[MANUAL_ROLLBACK_REQUIRED]` | 若已应用 0002 且确认无需保留的配置/审计数据：`migrate cyber 0001`；否则保留新表、仅回滚代码（人工评估，M-DE-017） |
| RB-04 | 后端代码回滚 | `rm -rf /home/yangyang/ocap/backend.bak.$TS; mv /home/yangyang/ocap/backend /home/yangyang/ocap/backend.failed.$TS; mkdir /home/yangyang/ocap/backend; tar -xzf /home/yangyang/ocap/snapshots/backend-$TS.tar.gz -C /home/yangyang/ocap`（保持 .env/venv 不被覆盖：快照已排除二者，解包到 backend 目录时需先保留原 .env/venv —— 实际操作：先 `mv backend backend.failed`，再从快照解包，再把 `.env`、`venv`、`var` 从 `backend.failed` 移回） |
| RB-05 | 移除 sudo 包装 + sudoers | `sudo rm -f /usr/local/sbin/ocap-cyber-restart /etc/sudoers.d/ocap-cyber-restart`；`sudo visudo -cf /etc/sudoers` 确认语法 |
| RB-06 | 数据库（必要时） | 从 `snapshots/db-$TS.sql` / `db-cyber-$TS.sql` 恢复（仅在迁移造成数据问题时，人工确认） |
| RB-07 | nginx | 本特性未改 nginx，无需恢复；如曾改动则 `sudo cp snapshots/nginx-ocap-$TS.bak /etc/nginx/sites-available/ocap && sudo nginx -t && sudo systemctl reload nginx` |
| RB-08 | 验证回滚 | 重跑 V-01 / V-09（Freeark）/ 一个基线接口 200；服务 active |

回滚后写入 deployment_report 的 ROLLBACK 段，标注触发原因与最终状态。**禁止 `git reset`/`git clean`。**

## 6. 人工验证清单（M-01 ~ M-05）

来自 e2e_test_report 人工验证清单（test_settings 禁用迁移，迁移类 AC 走人工）：

| ID | 验证项 | 操作 | 通过标准 |
|---|---|---|---|
| M-01 | 迁移 0002 应用 | 目标 `showmigrations cyber` | 0002 `[X]`；`cyber_providersetting` / `cyber_configaudit` 表与索引存在 |
| M-02 | 导航「赛博」入口 | 管理后台浏览器 | 侧边栏出现「赛博」父菜单，含供应方配置子项 |
| M-03 | 配置保存与脱敏 | 页面填 hosts/base_url/api_key/model 保存 | 保存成功；刷新后 api_key 显示脱敏值；空 api_key 保留原值 |
| M-04 | 重启生效动作 | 页面点重启 worker | 返回成功（202）；worker 重启后容量类配置生效；30s 内重复触发提示冷却 |
| M-05 | Freeark 未受影响 | 检查 Freeark 服务/端口/nginx | 无异常 |

## 7. 部署后清理
- `/tmp/backend-$TS.tar.gz`、`/tmp/web-$TS.tar.gz` 部署成功后可保留 24h 再清理（或立即删除，不影响锚点——锚点在 `snapshots/`）。
- `snapshots/` 保留至少一个发布周期，用于回滚。

## 8. 变更记录
- 1.0.0（2026-12-05）：初版。沿用 ocap-deploy tar 发布模板；新增 DEPLOY-003（sudo 包装脚本 + sudoers）、DEPLOY-005（迁移 0002，MANUAL_ROLLBACK_REQUIRED）；nginx 无改动；冒烟排除集成契约测试（目标 backend-only 缺 frontend 源码）；明确发布范围门控与 Freeark 隔离约束。
