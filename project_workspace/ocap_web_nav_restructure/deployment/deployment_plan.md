<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-12-03T23:08:00+08:00</timestamp>
  <project_name>ocap_web_nav_restructure</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_restructure/architecture/architecture_design.md</file><file>project_workspace/ocap_web_nav_restructure/architecture/module_design.md</file><file>project_workspace/ocap_web_nav_restructure/development/implementation_plan.md</file><file>project_workspace/ocap_web_nav_restructure/testing/unit_test_report.md</file><file>project_workspace/ocap_web_nav_restructure/testing/integration_test_report.md</file><file>project_workspace/ocap_web_nav_restructure/testing/e2e_test_report.md</file></input_files>
  <phase>PHASE_11a</phase>
  <status>APPROVED</status>
</file_header>

# 部署计划 — Web 导航栏菜单调整

## 变更摘要

| 组件 | 文件 | 迁移 | 构建 | 需重启/发布的运行单元 |
|---|---|---|---|---|
| Web 前端（Vue SPA） | `frontend/src/layout/menus.js`、`SideNav.vue`、`portal/PortalUserMenu.vue`、`portal/Claims.vue`、`portal/Home.vue`、`portal/BottomTabBar.vue`、`router/index.js` | 无 | `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/` | 仅静态目录 `/home/yangyang/ocap/web/ocap`；**不重启** `ocap-backend`、不 reload nginx |
| 测试 | `frontend/tests/web_nav_restructure.spec.js` 及 8 个既有 spec 适配 | 无 | 随 CI | 不发布 |

- 后端代码、数据库、依赖、`.env`、nginx 配置、小程序均不变更。
- 部署方式来自画像 P7（tar + scp + 解包）与 `ocap-deploy` skill；静态目录替换沿用项目记忆 M-DE-046（`ocap.new` → 旧目录保留为 `ocap.old.<TS>`），避免不可逆覆盖。

## 目标环境与策略

- 环境：测试（内网）树莓派 `192.168.31.51`（画像 P7 唯一环境；无生产环境）。
- 策略：**recreate（静态目录原子替换）**。单实例、纯静态、无会话状态；替换窗口毫秒级，nginx 直接读新目录。选择理由：无需多实例共存，blue-green/rolling 不可用且无收益。
- 预计停机：0（静态目录 `mv` 切换，无服务重启）；极端情况下文件缓存导致旧资源 404 的窗口 < 1 分钟 [INFERRED]。
- 授权：画像 P7 标注"部署需用户确认=是"；E2 必须在 invocation 中出现 `PRODUCTION_DEPLOY_CONFIRM=true` 且环境名为 `测试（内网）`，否则 BLOCKED。

## 预检清单

| 检查项 | 命令 | 通过标准 |
|---|---|---|
| 本地改动已提交且已推送（由用户执行 push，画像 P9） | `git status --short`；`git rev-parse HEAD`；`git ls-remote origin main` | 工作树无待发布改动；本地 HEAD = 远端 main |
| 回滚快照（目标机） | `ssh yangyang@192.168.31.51 'TS=$(date +%Y%m%d%H%M%S); sudo mkdir -p /home/yangyang/ocap/snapshots; sudo tar czf /home/yangyang/ocap/snapshots/web-$TS.tar.gz -C /home/yangyang/ocap web; echo "ANCHOR_TS=$TS"'` | 输出 `ANCHOR_TS=…`，快照非空 |
| 本地构建产物指纹 | `Get-FileHash frontend_dist.tar.gz -Algorithm SHA256`；`git rev-parse HEAD` | SHA256 与 HEAD 记入部署报告 |
| 磁盘/内存 | `ssh … 'df -h /home; free -m'` | `/home` 可用 ≥ 2G；内存可用 ≥ 500M |
| 目标静态目录存在且可写 | `ssh … 'test -d /home/yangyang/ocap/web/ocap && echo OK'` | 输出 OK |
| 目标机本地状态不触碰 | `ssh … 'test -f /home/yangyang/ocap/backend/.env && echo ENV_OK'` | ENV_OK；本次不写 backend/、不改 `.env` |
| 端口与 Freeark 基线 | `ssh … "ss -ltn \| grep -E ':(8090\|9000\|8000\|8080)'"`；`curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/`（目标机） | 8090/9000 属 ocap，8000/8080 属 Freeark 且未被占用；Freeark 返回 200 |
| 前端回归门控 | 已有 unit 54/54、集成 156/156、全量零新增失败 | 与测试报告一致 |

## 部署步骤

### DEPLOY-001: 构建前端产物（开发机）
- 组件：Web 前端（architecture_design 部署视图）
- 位置：开发机仓库根
- 命令：
  ```powershell
  $env:VITE_API_BASE='/ocap/api/v1'
  npm --prefix frontend run build -- --base=/ocap/
  ```
- 预期：`✓ built in …`；`frontend/dist/index.html` 存在。
- 制品正确性：`Select-String -Path frontend/dist/assets/*.js -Pattern '业委会决议','财务公开'` 均命中 ≥ 1。
- 回滚：ROLLBACK-001（本地丢弃重建，无远端影响）

### DEPLOY-002: 打包并上传（开发机 → 目标机）
- 组件：Web 前端静态产物
- 位置：开发机 → 目标机 `/tmp`
- 命令：
  ```powershell
  tar -czf frontend_dist.tar.gz -C frontend\dist .
  scp frontend_dist.tar.gz yangyang@192.168.31.51:/tmp/
  ```
- 预期：scp 退出码 0；远端 `/tmp/frontend_dist.tar.gz` 大小与本地一致。
- 回滚：ROLLBACK-002（远端删除 `/tmp/frontend_dist.tar.gz`，此时未触碰线上目录）

### DEPLOY-003: 校验并替换静态目录（目标机，原子切换）
- 组件：Web 前端静态产物
- 位置：目标机
- 命令：
  ```bash
  ssh yangyang@192.168.31.51 '
    set -e
    cd /home/yangyang/ocap/web
    rm -rf ocap.new
    mkdir ocap.new
    tar xzf /tmp/frontend_dist.tar.gz -C ocap.new
    test -f ocap.new/index.html
    TS=$(date +%Y%m%d%H%M%S)
    mv ocap ocap.old.$TS
    mv ocap.new ocap
    echo "SWAPPED_TS=$TS"; ls -1 ocap | head -5
  '
  ```
- 预期：`SWAPPED_TS=…`；`ocap/index.html` 与 `ocap/assets/*` 存在；旧目录保留为 `ocap.old.<TS>`。
- 回滚：ROLLBACK-003

### DEPLOY-004: 部署后验证（开发机/外网）
- 组件：Web 前端
- 位置：开发机（curl）与目标机（本地 curl/systemctl）
- 命令：见"部署后验证"表。
- 预期：全部检查通过；`ocap-backend`、nginx、Freeark 服务状态与部署前一致。
- 回滚：验证失败 → 执行 ROLLBACK-003（必要时 ROLLBACK-002）。

## 回滚步骤（逆序）

### ROLLBACK-004: 回滚 DEPLOY-004
- 类型：无状态（验证本身无变更）
- 命令：无需命令；以 ROLLBACK-003 恢复静态目录后重新验证。

### ROLLBACK-003: 回滚 DEPLOY-003（恢复静态目录）
- 类型：正式回滚（保留故障目录便于取证）
- 命令：
  ```bash
  ssh yangyang@192.168.31.51 '
    set -e
    cd /home/yangyang/ocap/web
    OLD=$(ls -dt ocap.old.* 2>/dev/null | head -1)
    test -n "$OLD"
    test -f "$OLD/index.html"
    mv ocap ocap.failed.$(date +%Y%m%d%H%M%S)
    mv "$OLD" ocap
    test -f ocap/index.html
    echo "ROLLBACK_OK from $OLD"
  '
  ```
- 变量取值与核验：`OLD` 取最新一个 `ocap.old.*`；执行前先 `ls -dt /home/yangyang/ocap/web/ocap.old.*` 确认目标目录与 DEPLOY-003 的 `SWAPPED_TS` 对应且非空。命令在远端展开变量，避免本地 `$` 被吞。
- 预期：`ROLLBACK_OK`；`ocap/index.html` 存在且资源文件时间戳回到部署前。
- 备用：快照恢复 `sudo rm -rf /home/yangyang/ocap/web/ocap && sudo tar xzf /home/yangyang/ocap/snapshots/web-$ANCHOR_TS.tar.gz -C /home/yangyang/ocap`。

### ROLLBACK-002: 回滚 DEPLOY-002（清理上传包）
- 类型：清理（无线上影响）
- 命令：`ssh yangyang@192.168.31.51 'rm -f /tmp/frontend_dist.tar.gz'`
- 预期：远端 `/tmp` 无该包；线上目录不变。

### ROLLBACK-001: 回滚 DEPLOY-001（本地构建）
- 类型：清理（无远端影响）
- 命令：`Remove-Item frontend_dist.tar.gz -ErrorAction SilentlyContinue`；需要时重新执行构建。
- 预期：本地临时包删除；`frontend/dist` 可重建。

## 不可逆步骤汇总

- 无数据库迁移、无外部通知、无文件覆盖式删除线上唯一副本（旧目录 `ocap.old.<TS>` 与 tar 快照双保留）。
- 唯一的"不可逆"风险是浏览器缓存仍持有旧 `index.html` 引用旧 hash 资源；旧目录保留可临时排查，但**不回滚浏览器缓存**。回滚后需让用户强刷验证。[INFERRED]
- 若误删 `ocap.old.<TS>` 后再回滚，只能用 `snapshots/web-$ANCHOR_TS.tar.gz`；两者都丢失时无法恢复到部署前（操作纪律禁止先删旧目录）。

## 部署后验证

| 检查项 | 命令 / URL | 成功标准 |
|---|---|---|
| 后端存活（未被触碰） | `ssh … 'systemctl is-active ocap-backend'` | `active` |
| 后端日志（无新错误） | `ssh … "journalctl -u ocap-backend --since '-5 min' --no-pager \| tail -20"` | 无 Traceback/ERROR |
| 内网前端首页 | `curl -s -o /dev/null -w '%{http_code}' http://192.168.31.51:8090/ocap/` | 200 |
| 内网 index 含新入口 | `curl -s http://192.168.31.51:8090/ocap/ \| grep -o 'assets/index-[^"]*\.js'` | 返回资源名，且与 dist 一致 |
| 外网前端 | `curl -s -o /dev/null -w '%{http_code}' https://ai-freeark.xin/ocap/` | 200 |
| 外网静态资源 | `curl -s -o /dev/null -w '%{http_code}' https://ai-freeark.xin/ocap/<asset>` | 200 |
| SPA 深链回退 | `curl -s -o /dev/null -w '%{http_code}' https://ai-freeark.xin/ocap/claims/todo`；`…/ocap/units/appeal` | 200 且返回 `index.html` |
| 关键文案（制品） | 对 `dist/assets/*.js` grep `业委会决议`、`财务公开` | 各命中 ≥ 1 |
| Freeark 未受影响 | `curl -s -o /dev/null -w '%{http_code}' https://ai-freeark.xin/`；`ssh … 'systemctl --state=failed --no-pager'` | 200；无 `freeark-*` 失败 |
| nginx 未变 | `ssh … 'sudo nginx -t'` | syntax is ok |
| 人工清单 | M-01~M-05（e2e 报告） | 全部符合预期 |
