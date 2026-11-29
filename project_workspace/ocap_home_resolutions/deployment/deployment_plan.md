<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-11-29T16:39:04.9497370+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>1.0.0</version>
  <input_files><file>architecture/module_design.md</file><file>testing/e2e_test_report.md</file><file>testing/integration_test_report.md</file><file>development/code_review_report.md</file></input_files>
  <phase>PHASE_11a</phase>
  <status>APPROVED</status>
</file_header>

# 树莓派测试环境 Web 发布方案

## 范围与策略

批准的运行单元为 Web SPA，产物为 `frontend/dist`，发布目录为 `/home/yangyang/ocap/web/ocap`。沿用 `ocap-deploy` 的 tar、scp 和快照方式。采用同一文件系统内先解包再改名切换的单实例替换策略。两次改名之间存在短暂访问窗口 [INFERRED]，在低流量时段记录实际影响。旧目录及 tar 快照均保留。当前仅为计划，E2 需要当轮明确授权。

## 预检

| 项 | 通过标准 |
|---|---|
| 发布源 | `git rev-parse HEAD` 与 `git status --short` 确认获批工作树。已授权推送且以远端为来源时，核对 main 的远端提交。以本地工作树为来源时，留存相关差异与新文件清单。 |
| 资源与接入 | 按技能第 2 节 核对主机和 SSH 指纹。目标机 `df -h /home` 可用至少 2 GB，`free -m` 可用至少 500 MB。`command -v bash tar sha256sum stat mv cut grep` 可定位命令，既有发布与快照路径可读写。 |
| 当前环境 | `systemctl is-active ocap-backend` 得到 active，`sudo nginx -t` 通过。记录两个入口、资源响应与服务日志基线。确认当前 live 为实体目录，预备目录为同级，且临时保留目录在公开入口不可下载。 |
| 既有 API | 使用已有获授权的测试角色在 HTTPS 登录。浏览器 Network 核对只读 GET `/me`、`/me/housing`、`/resident-applications/to-review`、`/ledger/accounts/summary`、`/ledger/reports?account_id=<账户>` 与 `/resolutions?scope=public/mine/todo`，路径均加现有 `/ocap/api/v1` 前缀，三个 scope 分别试验。状态、字段与批准模块设计相符。日志只登记检查结果。 |
| 数据与配置 | 核对变更范围为 Web。此次切换仅操作静态目录。Django、数据库、迁移、Nginx 配置、服务、定时器和小程序不属于发布步骤。 |

## 部署步骤

### DEPLOY-001 构建与打包，开发机

记录完整 HEAD、工作树标识及以下 Rel、Ts、Digest。对应 ROLLBACK-001。

```powershell
$Ts = Get-Date -Format yyyyMMddHHmmss
$Head = (git rev-parse --short HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $Head -notmatch '^[a-f0-9]{7,40}$') { throw 'Invalid HEAD' }
$Rel = "$Head-$Ts"
$Package = Join-Path ([IO.Path]::GetTempPath()) "ocap-web-$Rel.tar.gz"
if (Test-Path -LiteralPath $Package) { throw 'Release package exists' }
$env:VITE_API_BASE = '/ocap/api/v1'
npm --prefix frontend run build -- --base=/ocap/
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
if (-not (Test-Path -LiteralPath 'frontend/dist/index.html' -PathType Leaf)) { throw 'Missing index' }
tar -czf $Package -C frontend/dist .
if ($LASTEXITCODE -ne 0) { throw 'Packaging failed' }
$Digest = (Get-FileHash -LiteralPath $Package -Algorithm SHA256).Hash.ToLowerInvariant()
Write-Output "Release $Rel SHA-256 $Digest"
```

### DEPLOY-002 上传、校验、快照与预解包

开发机按技能第 2 节 取得 `$SshPort`、`$RemoteTarget` 和已核验的主机指纹。对应 ROLLBACK-002。

```powershell
$Destination = '{0}:/tmp/ocap-web-{1}.tar.gz' -f $RemoteTarget,$Rel
scp -P $SshPort $Package $Destination
if ($LASTEXITCODE -ne 0) { throw 'Upload failed' }
ssh -p $SshPort $RemoteTarget
```

下面为树莓派交互式 Bash 会话的公用变量。后续重新登录时，以发布记录中的相同 ID 重建变量并检查现场路径状态。

```bash
set -euo pipefail
read -r -p 'Release ID: ' rel
[[ "$rel" =~ ^[a-f0-9]{7,40}-[0-9]{14}$ ]]
ts=$(printf '%s' "$rel" | cut -d- -f2)
root=/home/yangyang/ocap
web="$root/web"
live="$web/ocap"
stage="$web/.ocap-stage-$rel"
previous="$web/.ocap-previous-$rel"
failed="$web/.ocap-failed-$rel"
snapshot="$root/snapshots/web-$ts.tar.gz"
incoming="/tmp/ocap-web-$rel.tar.gz"
```

```bash
read -r -p 'Package SHA-256: ' digest
[[ "$digest" =~ ^[a-f0-9]{64}$ ]]
printf '%s  %s\n' "$digest" "$incoming" | sha256sum -c -
test -d "$live" && test ! -L "$live" && test -f "$live/index.html" || exit 1
test "$(stat -c %d "$web")" = "$(stat -c %d "$live")"
for reserved in "$stage" "$previous" "$failed" "$snapshot"; do
  test ! -e "$reserved" && test ! -L "$reserved" || exit 1
done
old_index_hash=$(sha256sum "$live/index.html")
printf 'Rollback anchor %s %s\n' "$snapshot" "$old_index_hash"
sudo mkdir -p -- "$root/snapshots"
sudo tar -czf "$snapshot" -C "$web" ocap
sudo tar -tzf "$snapshot" | grep -Fx 'ocap/index.html'
sudo sha256sum "$snapshot"
sudo mkdir -- "$stage"
sudo tar -xzf "$incoming" --no-same-owner -C "$stage"
test -f "$stage/index.html" && test -d "$stage/assets" || exit 1
grep -F '/ocap/assets/' "$stage/index.html"
test "$(stat -c %d "$stage")" = "$(stat -c %d "$live")"
sha256sum "$stage/index.html"
```

登记原入口、待发布入口及快照摘要。确认 stage 中入口引用的资产存在且 Nginx 可读。提交切换前由一位操作者核对目录路径和状态。

### DEPLOY-003 切换，树莓派

两次改名之间出现中断时按 ROLLBACK-003 恢复。对应 ROLLBACK-003。

```bash
test -d "$live" && test -f "$stage/index.html" || exit 1
test ! -e "$previous" && test ! -L "$previous" || exit 1
[[ $(sha256sum "$live/index.html") == "$old_index_hash" ]]
sudo mv -T -- "$live" "$previous"
sudo mv -T -- "$stage" "$live"
test -f "$live/index.html" && test -f "$previous/index.html" || exit 1
sha256sum "$live/index.html" "$previous/index.html"
```

## 回滚步骤，按逆序

### ROLLBACK-003 恢复前序静态目录

针对已切换或两次改名之间的中断。按 DEPLOY-002 重建变量，核对发布记录的路径、快照摘要及原入口摘要。前序目录存在时优先恢复。live 仍存在时，入口摘要须与本批待发布入口吻合，否则停止，防止误回滚后续发布。前序目录缺失时，从校验后的快照解包到新路径，再验证原入口摘要。若确认尚未改名，直接转 ROLLBACK-002。

```bash
read -r -p 'Snapshot SHA-256: ' snapshot_digest
read -r -p 'Previous index SHA-256: ' previous_digest
read -r -p 'Candidate index SHA-256: ' candidate_digest
[[ "$snapshot_digest" =~ ^[a-f0-9]{64}$ && "$previous_digest" =~ ^[a-f0-9]{64}$ && "$candidate_digest" =~ ^[a-f0-9]{64}$ ]]
printf '%s  %s\n' "$snapshot_digest" "$snapshot" | sudo sha256sum -c -
if [ ! -d "$previous" ]; then
  test ! -e "$previous" && test ! -L "$previous" || exit 1
  restore="$web/.ocap-restore-$rel"
  test ! -e "$restore" && test ! -L "$restore" || exit 1
  sudo mkdir -- "$restore"
  sudo tar -xzf "$snapshot" -C "$restore"
  printf '%s  %s\n' "$previous_digest" "$restore/ocap/index.html" | sha256sum -c -
  sudo mv -T -- "$restore/ocap" "$previous"
  sudo rmdir -- "$restore"
fi
test -d "$previous" && test ! -L "$previous" || exit 1
printf '%s  %s\n' "$previous_digest" "$previous/index.html" | sha256sum -c -
if [ -e "$live" ] || [ -L "$live" ]; then
  test -d "$live" && test ! -L "$live" || exit 1
  test ! -e "$failed" && test ! -L "$failed" || exit 1
  printf '%s  %s\n' "$candidate_digest" "$live/index.html" | sha256sum -c -
  sudo mv -T -- "$live" "$failed"
fi
sudo mv -T -- "$previous" "$live"
printf '%s  %s\n' "$previous_digest" "$live/index.html" | sha256sum -c -
```

重新核对前序入口、静态资产、API 和服务。回滚有一步失败时停止，记录 live、previous、failed 和 stage 状态，保留归档并报告回滚失败。

### ROLLBACK-002 处置暂存

保留已创建的快照。以发布记录核对本批路径后，将尚未发布的 stage 完整移入新的保留目录，清理本批传输包。

```bash
if [ -d "$stage" ] && [ ! -L "$stage" ]; then
  parked="$web/.ocap-unpublished-$rel"
  test ! -e "$parked" && test ! -L "$parked" || exit 1
  sudo mv -T -- "$stage" "$parked"
fi
if [ -f "$incoming" ] && [ ! -L "$incoming" ]; then rm -- "$incoming"; fi
```

### ROLLBACK-001 关闭本地候选

核对 Package 为本次创建的文件后，执行 `Remove-Item -LiteralPath $Package`。候选归档可由记录的源码重建，保留测试和发布记录。

## 不可逆步骤

三步仅涉及可重建静态产物及目录切换。已验证的归档及旧站点状态均有保留。

## 部署后验证

| 检查 | 方法与通过标准 |
|---|---|
| 静态与 SPA 路由 | P7 内网 HTTP 和外网 HTTPS 分别访问 `/ocap/`、入口引用的 JS/CSS、带账户参数的报表深链接和三个决议深链接。HTML 与资产返回 200，类型正确，资产路径保持 `/ocap/assets/`。 |
| 既有服务与日志 | `systemctl is-active ocap-backend` 为 active，`sudo nginx -t` 通过。对照切换前日志，核对 OCAP Nginx 及后端时间窗内没有新增相关 404 或 5xx。 |
| 首页与账户 | 使用具备相应权限的现有角色核对房屋及待办摘要。点击待办进入审批页签。悬停账户行，分别点击账号和余额，核对报表选中项及 GET account_id。 |
| 三类决议 | 对照正式 UI 三个决议入口确认分页区间距。使用既有足量记录，验证上一页、下一页、页码和每页条数切换。 |
| MAN-01 | 普通 HTTP 查看本周日历及成都市成华区默认天气。HTTPS 设备分别允许和拒绝定位，核对点击后触发许可，允许时显示当前定位天气，拒绝时保留成华区。记录真实天气服务可达性及异常提示。 |
