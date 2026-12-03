<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-12-03T16:26:25.1835454+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>1.0.0</version>
  <input_files><file>architecture/architecture_design.md</file><file>architecture/module_design.md</file><file>architecture/tech_stack.md</file><file>development/implementation_plan.md</file><file>testing/unit_test_report.md</file><file>testing/integration_test_report.md</file><file>testing/e2e_test_report.md</file><file>phase_status.md</file><file>deployment/cicd_pipeline.md</file></input_files>
  <phase>PHASE_11a</phase>
  <status>APPROVED</status>
</file_header>

## 变更摘要

| 组件 | 文件 | 迁移 | 构建 | 需重启/发布的运行单元 |
|---|---|---|---|---|
| Django MOD-SIG01～04/08 | approval模型/服务/signatures/documents/pdf/views/urls/apps、config/settings、claims/views | 手写approval0004：nullable动作/实例快照字段、模板表；无旧记录回填 | 源码tar，无新产品包 | 既有ocap-backend |
| Vue MOD-SIG05/07 | shared签字/下载、portal及admin入口 | 无 | VITE_API_BASE=/ocap/api/v1；base=/ocap/ | 既有web/ocap静态文件 |
| mini MOD-SIG06/07 | components、pages、utils、package.json、scripts/uni.cjs | 无 | npm run build:mp-weixin | 独立微信开发者工具/原发布渠道人工操作 |

架构部署视图只含上述运行单元，不增加服务、端口、nginx配置、定时任务或数据库。approval0004确实为本次新迁移；不套用旧skill“无新迁移/未应用=0”或“timer尚不存在”的断言。

## 目标环境与策略

仅画像P7“测试”树莓派。沿用P7既有tar打包/scp/原目录解包/手写迁移/systemd重启的单实例就地更新；单既有服务在迁移及代码覆盖期间暂停，存在停机；不增加新部署策略/环境。[INFERRED] 维护窗口预算10分钟，超出即停止推进并由PM记录决定，不作可用性承诺。

本轮E1无SSH/scp/远端预检/部署/commit/push；以下为待批准和授权后执行的runbook，不是执行记录。E2须核对本计划APPROVED版本、phase_status及invocation中的测试环境授权。

发布协调：先在测试渠道准备新Web和mini（实际appid、合法HTTPS API及download域名、版本号），通知测试人员维护期间不审批。旧mini不发送签字会被新后端拒绝，必须升级后再开放审批，不设计免签过渡。MAN-SIG01～04、Django5.2及CJK目标检查未闭合前保持release hold；服务器受控部署后的检查不等于对用户正式放行。若无法协调两端，停止发布。回滚到旧后端会恢复旧版行为，因此回滚期间继续暂停审批，直到兼容签字版本恢复。

## 执行约定与制品

开发机用PowerShell，目标命令块用Linux shell。E2按skill核验主机指纹并选择P7已有SSH入口；不把命令串当PowerShell可执行程序。目标命令在同一受控shell运行，或每次显式重新设置并核验变量：

```sh
set -eu
ROOT=/home/yangyang/ocap
TS=$(date +%Y%m%d%H%M%S)
printf 'ANCHOR_TS=%s\n' "$TS"
# 后续步骤TS只能取部署报告已记录的这个值；重连时不能重新date。
test "$(printf %s "$TS" | wc -c)" -eq 14
case "$TS" in *[!0-9]*) exit 1;; esac
```

每次远端调用从报告取TS，先打印不含凭据的完整命令核对；目标变量在目标shell赋值，避免本地/远端引号混淆。命令中ROOT固定上述绝对路径；快照不可覆盖旧TS。

开发机授权后打包示例（仓库根；REV取本次manifest中已核验的完整HEAD或工作树版本标签）：

```powershell
$releaseRev = git rev-parse HEAD
git status --short
$env:VITE_API_BASE='/ocap/api/v1'
npm.cmd --prefix frontend run build -- --base=/ocap/
# exit非0立即停止；REV包放本机TEMP，排除全部运行状态。
$backendTar = Join-Path $env:TEMP "ocap-backend-$releaseRev.tar.gz"
$webTar = Join-Path $env:TEMP "ocap-web-$releaseRev.tar.gz"
tar --exclude=venv --exclude=.env --exclude=var --exclude=media --exclude=uploads --exclude=db.sqlite3 --exclude=__pycache__ -czf $backendTar -C backend .
tar -czf $webTar -C frontend/dist .
Get-FileHash -Algorithm SHA256 $backendTar,$webTar
```

同HEAD多次未提交变更必须用不同manifest/包摘要区分，不以HEAD单独认定制品相同。上传前检查tar清单无绝对路径/`..`/本地状态，逐文件目标冲突核对通过。E2使用P7/skill scp整包到目标`/tmp/`，目标校验`sha256sum`等于manifest；登记为`/tmp/ocap_backend.tar.gz`及`/tmp/frontend_dist.tar.gz`后才执行以下步骤。临时上传文件不属于运行部署，失败停止且保留证据。

## 预检清单

均未执行；远端项目须等E2授权。

| 检查项 | 命令/方法 | 通过标准 |
|---|---|---|
| 授权/版本 | phase_status、计划文件头、用户当轮授权及E2 invocation | 环境=测试，计划版本登记APPROVED，E2授权明确 |
| 源码远端/本地来源 | 开发机 `git rev-parse HEAD`、`git status --short`；已授权push时 `git ls-remote origin main` | push只由获用户授权的PM执行；无push授权按skill本地来源例外登记，E2前PM确认可追溯清单 |
| 门控 | 三测试报告、真实云端CI结果及签字专项 | 无新增失败；不能把本机5.1.15当5.2，旧失败不隐藏 |
| 当前版本/本地状态 | 记录上次部署报告、源文件hash清单、`showmigrations --plan`；`find`盘点backend/web及实际附件路径 | 旧快照和版本锚点可追溯；与本次覆盖源文件交集的目标本地修改经PM处理，否则停止；.env/venv/var/附件/db.sqlite3不入发布包且不被恢复覆盖 |
| 磁盘/内存 | `df -h /home /tmp`、`free -m` | skill≥2GB/≥500MB，额外足够代码/DB两份快照及PDF临时页；不足停止 |
| 共存/任务 | `ss -ltnp`、`systemctl is-active ocap-backend`、`systemctl list-timers --all --no-pager`、`systemctl is-active ocap-run-due-jobs.service` | 记录实际timer状态，不新增/卸载/更改timer；维护窗口无到期任务且service不运行，不能保证则暂停并由PM另定维护协调；Freeark80/8000/8080与ocap8090/9000归属正确 |
| 依赖/版本 | `cd "$ROOT/backend"; venv/bin/python -c "import django; assert django.VERSION[:2] == (5,2); print(django.get_version())"`; `venv/bin/pip check` | Django5.2、requirements满足；本次无依赖变化，不现场pip升级 |
| 字体 | 新包本地/CI产品探针通过；目标 `test -r /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc` 或部署配置的已有CJK路径 | 目标实际CJK可读且Pillow可载入；新代码解包后再运行resolve_pdf_font中文探针。缺失则停止，另行明确字体安装/配置方案，不复制Windows字体、不假定已装 |
| 配置 | 仅 `test -f "$ROOT/backend/.env"`、grep检查SECRET_KEY存在，不输出值 | 配置完整；新增字体配置可省略，仅当已有候选探针通过；不改.env |
| 迁移 | 本地Django5.2 `makemigrations --check --dry-run`仅检查；目标加载.env后 `showmigrations --plan`；新代码解包后 `migrate --plan` | approval0004是唯一预期新增；所有其他历史迁移状态明确；不在目标生成迁移；MySQL DDL可能非原子，失败不自动reverse |
| 备份 | DEPLOY001文件完整性及受控恢复演练记录 | DB快照可恢复、签字/模板含在全库dump；不是仅凭文件非空宣称可恢复；无恢复证据停止迁移 |
| 客户端协调 | 实际appid/API/download域名/开发者工具准备，维护通知 | 新mini已备妥且升级路径明确，MAN-SIG01～04责任人/设备就绪 |

## 部署步骤

### DEPLOY-001: 固定代码/静态/数据库锚点

- 组件：架构既有后端/Web/MySQL；位置：目标机。回滚：ROLLBACK-001。
- 命令（先确认写库维护窗口已建立；mysqldump从Django配置读取凭据，仅对子进程传递，不输出）：

```sh
mkdir -p "$ROOT/snapshots"
umask 077
test ! -e "$ROOT/snapshots/backend-$TS.tar.gz"
tar --exclude=backend/.env --exclude=backend/venv --exclude=backend/var --exclude=backend/media --exclude=backend/uploads --exclude=backend/db.sqlite3 --exclude=__pycache__ -czf "$ROOT/snapshots/backend-$TS.tar.gz" -C "$ROOT" backend
tar -czf "$ROOT/snapshots/web-$TS.tar.gz" -C "$ROOT" web/ocap
cd "$ROOT/backend"
set -a; . ./.env; set +a
venv/bin/python manage.py showmigrations --plan > "$ROOT/snapshots/migrations-$TS.txt"
export OCAP_DB_SNAPSHOT="$ROOT/snapshots/database-$TS.sql"
venv/bin/python manage.py shell -c 'import os,subprocess; from django.conf import settings; d=settings.DATABASES["default"]; assert d["ENGINE"]=="django.db.backends.mysql"; e=dict(os.environ,MYSQL_PWD=d["PASSWORD"]); a=["mysqldump","--single-transaction","--routines","--triggers","--host="+(d["HOST"] or "localhost"),"--port="+str(d["PORT"] or 3306),"--user="+d["USER"],d["NAME"]]; f=open(os.environ["OCAP_DB_SNAPSHOT"],"xb"); subprocess.run(a,env=e,stdout=f,check=True); f.close()'
test -s "$OCAP_DB_SNAPSHOT"
tar tzf "$ROOT/snapshots/backend-$TS.tar.gz" >/dev/null
tar tzf "$ROOT/snapshots/web-$TS.tar.gz" >/dev/null
sha256sum "$ROOT/snapshots/backend-$TS.tar.gz" "$ROOT/snapshots/web-$TS.tar.gz" "$OCAP_DB_SNAPSHOT"
```

- 预期：三份私有备份+迁移清单及hash登记，未改变业务。快照保留≥7天（skill）；未知附件路径经预检加入保护，不盲目将其纳入代码恢复。

### DEPLOY-002: 暂停后端并覆盖已审阅代码包

- 组件：MOD-SIG01～04/08；位置：目标机；回滚：ROLLBACK-002。

```sh
sudo systemctl stop ocap-backend
test "$(systemctl is-active ocap-backend || true)" = inactive
tar xzf /tmp/ocap_backend.tar.gz -C "$ROOT/backend"
cd "$ROOT/backend"
set -a; . ./.env; set +a
venv/bin/python manage.py check
venv/bin/python manage.py shell -c 'from apps.approval.pdf import resolve_pdf_font; print(resolve_pdf_font())'
venv/bin/python manage.py migrate --plan
```

- 预期：已有本地状态未触碰；版本/字体/迁移清单正确；后端仍暂停。解包中途失败也算已有变更，立即执行对应回滚。

### DEPLOY-003: 应用手写approval0004

- 组件：数据层MOD-SIG01；位置：目标机；回滚：ROLLBACK-003。

```sh
cd "$ROOT/backend"
set -a; . ./.env; set +a
venv/bin/python manage.py migrate --noinput
venv/bin/python manage.py showmigrations approval
```

- 预期：0004 applied；无回填、无旧数据删除。执行前必须核验plan无非预期迁移。MySQL DDL部分成功或失败状态未知时立即停止，转人工判断，不能自动逆迁移删列。

### DEPLOY-004: 启动后端

- 组件：架构ocap-backend；位置：目标机；回滚：ROLLBACK-004。

```sh
sudo systemctl start ocap-backend
systemctl is-active ocap-backend
sudo journalctl -u ocap-backend -n 30 --no-pager
```

- 预期active、无新Traceback/ERROR；先验证API再放Web，不开放审批维护窗口。

### DEPLOY-005: 更新Web静态

- 组件：MOD-SIG05/07；位置：目标机；回滚：ROLLBACK-005。

```sh
tar xzf /tmp/frontend_dist.tar.gz -C "$ROOT/web/ocap"
test -s "$ROOT/web/ocap/index.html"
```

- 预期index引用本次带hash资产；旧带hash资产保留避免缓存404，不删除目录或用户文件。无需reload/nginx配置变更。服务器步骤完成后按验证表执行；微信渠道发布由用户经独立渠道授权操作，本runbook不包含发布命令。

## 回滚步骤（逆序）

触发：首步/预检失败且无运行变更，停止报告DEPLOYMENT_FAILED；已有变更从失败步逆序回滚。回滚失败立即停止，报告ROLLBACK_FAILED并列已部署/已回滚/未知，不继续覆盖。回滚前重新核验固定ROOT、报告TS的14位数字、tar清单与已记录hash，`test -s`每份锚点，不使用新生成时间。正式回滚偏好：源头revert后重新走同一部署；需止血时使用下列原快照恢复，再由PM获授权后整理源头并重新部署一致版本。

### ROLLBACK-005: 恢复Web（对应DEPLOY-005）

- 类型：紧急止血。命令：`tar xzf "$ROOT/snapshots/web-$TS.tar.gz" -C "$ROOT"`；`test -s "$ROOT/web/ocap/index.html"`。核验TS/hash后恢复旧index和旧资产，保留新增带hash文件，无需清目录，不触碰Web之外状态。

### ROLLBACK-004: 暂停新服务（对应DEPLOY-004）

- 类型：紧急止血。命令：`sudo systemctl stop ocap-backend`；`test "$(systemctl is-active ocap-backend || true)" = inactive`。这一步不启动旧代码，启动在002恢复后完成；保持维护窗口。

### ROLLBACK-003: 保留签字结构与已采集数据（对应DEPLOY-003）

- 类型：正式兼容回滚。命令：`cd "$ROOT/backend"; set -a; . ./.env; set +a; venv/bin/python manage.py showmigrations approval`；再次执行DEPLOY001的mysqldump代码，但输出变量改为`$ROOT/snapshots/database-before-rollback-$TS.sql`且先验证不存在。
- 预期：0004及签字/模板/正文快照全部保留；**不执行migrate approval 0003**。结构是应用代码回滚的保留状态例外，不能声称数据库严格逆操作无损。
- `[MANUAL_ROLLBACK_REQUIRED: MySQL迁移部分执行或签字结构损坏须先核验实际schema/迁移表，再由人工决定修复向前；不得自动删列、删模板表或恢复旧库。灾难恢复旧库会丢失备份后所有审批、签字、模板和其他业务数据，须另行明确授权与数据补偿方案。]`

### ROLLBACK-002: 恢复旧后端代码并启动（对应DEPLOY-002）

- 类型：紧急止血。命令：`tar xzf "$ROOT/snapshots/backend-$TS.tar.gz" -C "$ROOT"`；`sudo systemctl start ocap-backend`；`systemctl is-active ocap-backend`；`sudo journalctl -u ocap-backend -n 30 --no-pager`。
- 预期旧版本active。快照已排除.env/venv/var/附件/数据库文件，不覆盖本地状态；新增源文件不被旧代码引用，保留不删除，记录它们并在后续授权的源头修复发布收尾。新增0004文件保留，与数据库迁移登记一致。旧代码不提供签字导出，新增数据仍在库中，继续维护暂停审批，不把旧版放行当成完成签字交付。

### ROLLBACK-001: 保留锚点（对应DEPLOY-001）

- 类型：正式保留。命令：`test -s "$ROOT/snapshots/backend-$TS.tar.gz" && test -s "$ROOT/snapshots/web-$TS.tar.gz" && test -s "$ROOT/snapshots/database-$TS.sql"`；备份不删除。若001未全部完成，列出实际已生成文件，不把缺失锚点标成功。

## 不可逆步骤汇总

一项数据风险步骤：DEPLOY003的逆迁移会删除签字/模板，已禁止自动reverse；灾难恢复必须单独人工决策。烟测真实审批/通知也不能被应用tar回滚撤销，使用唯一虚构数据、现有console替身并记录ID，不为清理而删历史。模板删除不改旧签字。无依赖更新、nginx变更或timer安装/卸载，回滚也不触碰这些单元。

## 部署后验证

下表全部待执行；记录设备、版本、时间、结果，失败不能标PASS。验证项部分失败为DEPLOYED_WITH_ISSUES交PM请用户决定，不能自动声称正式放行。

| 检查项 | 命令/URL/方法 | 成功标准 |
|---|---|---|
| 服务/日志/资源 | `systemctl is-active ocap-backend`；`journalctl -u ocap-backend --since '-5 min'`；`free -m`、`df -h /tmp` | active，无新ERROR/Traceback/OOM，PDF结束临时文件回收 |
| API存活 | 目标curl POST `/api/v1/auth/login/password`，唯一虚构identifier与错误密码，不用真实凭据 | 明确400/401，无5xx/连接失败 |
| 内外入口/资产 | `http://192.168.31.51:8090/ocap/`；`https://ai-freeark.xin/ocap/`及本次index引用的JS；SPA `/ocap/admin/login` | 全200、JS非HTML、接口base正确 |
| 共存 | `https://ai-freeark.xin/`；`ss -ltnp`；`systemctl --failed`；记录timer前后状态 | 原Freeark入口可达/端口归属未变，无新增failed单元，timer保持原状态 |
| 签字/旧记录 | 测试账户创建`SIG-SMOKE-<TS>`虚构单据及唯一外部编号；旧在办新操作、手写/复用批准/拒绝、取消/空白、ANY/ALL、同人跨步；旧记录查看 | 新动作必签且历史旧动作未采集标识正确；取消不写；同人跨步逐次签；权限外人403，无公开字迹；只记ID不记录字迹/令牌 |
| PDF/字体 | 认证后下载长中文决议及多明细收入样张；普通/管理员各自身份及越权、缺签请求 | 200真实application/pdf，A4中文/末行/附件清单/签字/页码完整，无裁切；无签409/越权403；错误不冒充PDF；探针确实使用LinuxCJK |
| MAN-SIG-01 | 微信真机手写、清空、窄屏、复用、拒绝及取消 | 无偏移/裁切，逐次确认；待人工设备证据 |
| MAN-SIG-02 | 微信真机认证下载→openDocument→文件菜单保存→系统PDF工具 | 文件可保存/交给打印工具，不误报已打印；待人工 |
| MAN-SIG-03 | 真实浏览器允许/拦截弹窗，下载退路；两种多页样张A4纸张打印 | 中文/全部明细/签字/页码可读且完整；待人工 |
| MAN-SIG-04 | 获授权测试MySQL上两端并发模板修改/删除/复用、重复审批 | 409版本冲突明确、动作唯一且业务/模板/快照原子，旧签字不变；待人工，不用SQLite代替 |
| mini版本放行 | 实际appid/API合法download域名、开发者工具及真机新构建版本、更新提示 | 新版本调用真实授权测试API，老版本升级协调完成，全部人工条件通过才结束维护 |

## 自检与待验边界

PM另已在本地SQLite `:memory:`空库启用真实迁移，执行全部手写迁移，确认模板表及signature/signed_actor_label/document_snapshot列存在，`makemigrations approval --check --dry-run`无变化，exit0（`backend/var/signature-pm-migrations.log`）。这是PM执行的当前Django5.1本地证据，不代表MySQL或声明5.2环境已验证。

5个DEPLOY均有对应5个ROLLBACK，逆序005→004→003→002→001；数据库无损保留例外和人工路径明确。全部命令仅规划；本轮仅做CI YAML/步骤与diff检查，不重跑已冻结产品测试、不安装、不连接远端。唯一新增[INFERRED]为维护预算10分钟；不是资源扩容或上线承诺。等待部署授权，E2仍NOT_AUTHORIZED。
