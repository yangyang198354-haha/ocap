<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-12-04T10:30:10+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/architecture/architecture_design.md</file><file>project_workspace/ocap_web_nav_menu_refine/development/implementation_plan.md</file><file>project_workspace/ocap_web_nav_menu_refine/testing/e2e_test_report.md</file></input_files>
  <phase>PHASE_11a</phase>
  <status>APPROVED</status>
</file_header>

# 部署计划 — Web 用户菜单文案与导航顺序细化

## 变更摘要

| 组件 | 文件 | 迁移 | 构建 | 需重启/发布的运行单元 |
|---|---|---|---|---|
| Web 前端（Vue SPA） | `frontend/src/layout/menus.js`、`portal/me/privacyContent.js`（新）、`portal/me/MePrivacy.vue`（新）、`router/index.js`、`portal/units/UnitsIdentity.vue`、`UnitsApplications.vue`、`AppealCenter.vue`、`UnitsPick.vue` | 无 | `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/` | 仅静态目录 `/home/yangyang/ocap/web/ocap`；**不重启** `ocap-backend`、不 reload nginx |
| 小程序 | `miniprogram/utils/menu.js`、`pages/units/components/IdentityPane.vue`、`ResidentPane.vue` | 无 | `npm run build:mp-weixin` | 不自动发布；由用户导入开发者工具并提交审核 |
| 后端 / 数据库 / 依赖 / nginx / `.env` | 无变更 | 无 | 无 | 无 |

- 部署方式来自画像 P7（树莓派测试环境、nginx 8090、免密 SSH）与 `ocap-deploy` skill；静态目录沿用 `ocap.new` → 旧目录保留为 `ocap.old.<TS>`。
- **本计划不构成部署授权**：E2 需用户当轮明确授权。

## 目标环境与策略

- 环境：测试（内网）树莓派 `192.168.31.51`（用户 `yangyang`，免密 SSH；画像 P7 唯一环境）。
- 策略：**recreate（静态目录原子替换）**。纯静态单实例，无会话状态，替换窗口毫秒级。
- 预计停机：0（`mv` 切换）；浏览器缓存的旧 `index.html` 可能短暂引用旧 hash 资源，强刷即恢复 [INFERRED]。
- 前置授权：E2 invocation 必须含 `PRODUCTION_DEPLOY_CONFIRM=true` 且环境为 `测试（内网）`，否则 BLOCKED。
- 版本控制：按画像 P9，子代理不 commit/push；部署前需用户确认提交与推送（当前改动尚未提交）。

## 预检清单

| 检查项 | 命令 | 通过标准 |
|---|---|---|
| 改动已提交并推送（用户确认后） | `git status --short`；`git rev-parse HEAD`；`git ls-remote origin HEAD` | 工作树干净；本地 HEAD = 远端 |
| 目标机快照 | `ssh yangyang@192.168.31.51 'TS=$(date +%Y%m%d%H%M%S); sudo mkdir -p /home/yangyang/ocap/snapshots; sudo tar czf /home/yangyang/ocap/snapshots/web-$TS.tar.gz -C /home/yangyang/ocap web; echo "ANCHOR_TS=$TS"'` | 输出 `ANCHOR_TS=…`，包非空 |
| 本地构建指纹 | `Get-FileHash frontend_dist.tar.gz -Algorithm SHA256` | 记录 SHA256 与 commit SHA |
| 磁盘/内存 | `ssh … 'df -h /home; free -m'` | `/home` ≥ 2G；内存可用 ≥ 500M |
| 静态目录存在 | `ssh … 'test -d /home/yangyang/ocap/web/ocap && echo OK'` | OK |
| 后端 `.env` 不触碰 | `ssh … 'test -f /home/yangyang/ocap/backend/.env && echo ENV_OK'` | ENV_OK |
| 服务基线 | `ssh … "ss -ltn \| grep -E ':(8090\|9000\|8000\|8080)'"`；`curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/` | 8090/9000 属 ocap；8000/8080 属 Freeark；Freeark 200 |
| 测试门禁 | 前端 748/748、小程序 171/171、两端构建成功 | 与测试报告一致 |

## 部署步骤

### DEPLOY-001: 构建前端产物（开发机）
- 命令：
  ```powershell
  $env:VITE_API_BASE='/ocap/api/v1'
  npm --prefix frontend run build -- --base=/ocap/
  ```
- 预期：`✓ built in …`；`frontend/dist/index.html` 存在。
- 制品正确性：`Select-String -Path frontend/dist/assets/*.js -Pattern '隐私保护指引','2026-12-02'` 均命中 ≥ 1。
- 回滚：ROLLBACK-001。

### DEPLOY-002: 打包并上传
- 命令：
  ```powershell
  tar -czf frontend_dist.tar.gz -C frontend\dist .
  scp frontend_dist.tar.gz yangyang@192.168.31.51:/tmp/
  ```
- 预期：scp 退出码 0；远端包大小与本地一致。
- 回滚：ROLLBACK-002。

### DEPLOY-003: 原子替换静态目录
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
- 预期：`SWAPPED_TS=…`；`ocap/index.html` 与新 `assets/*` 存在；旧目录保留。
- 回滚：ROLLBACK-003。

### DEPLOY-004: 部署后验证
- 按“部署后验证”表逐项执行；失败即 ROLLBACK-003。
- 小程序：不在服务器发布；在开发者工具导入 `dist/build/mp-weixin` 完成 MANUAL-002 后由用户决定是否上传审核。

## 回滚步骤（逆序）

### ROLLBACK-004: 验证无变更
- 无命令；以 ROLLBACK-003 恢复后重新验证。

### ROLLBACK-003: 恢复静态目录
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
- 核验：执行前用 `ls -dt /home/yangyang/ocap/web/ocap.old.*` 确认目录与 `SWAPPED_TS` 对应且非空。
- 备用：`sudo rm -rf /home/yangyang/ocap/web/ocap && sudo tar xzf /home/yangyang/ocap/snapshots/web-$ANCHOR_TS.tar.gz -C /home/yangyang/ocap`。
- 预期：`ROLLBACK_OK`。

### ROLLBACK-002: 清理上传包
- `ssh yangyang@192.168.31.51 'rm -f /tmp/frontend_dist.tar.gz'`；线上目录不变。

### ROLLBACK-001: 清理本地构建
- `Remove-Item frontend_dist.tar.gz -ErrorAction SilentlyContinue`；必要时重建 `frontend/dist`。

## 不可逆步骤汇总

- 无数据库迁移、无外部通知、无覆盖式删除唯一副本（旧目录 + tar 快照双保留）。
- 唯一不可逆风险：用户浏览器缓存旧 `index.html` 引用旧 hash 资源；保留旧目录可排查，但无法回滚浏览器缓存，需强刷 [INFERRED]。
- 小程序构建产物若被用户误上传审核且已发布，属于微信侧不可撤销操作 —— 本计划不包含上传发布步骤。

## 部署后验证

| 检查项 | 命令 / URL | 成功标准 |
|---|---|---|
| 后端存活 | `ssh … 'systemctl is-active ocap-backend'` | `active` |
| 后端日志 | `ssh … "journalctl -u ocap-backend --since '-5 min' --no-pager \| tail -20"` | 无 Traceback/ERROR |
| 内网首页 | `curl -s -o /dev/null -w '%{http_code}' http://192.168.31.51:8090/ocap/` | 200 |
| 隐私页深链 | `curl -s -o /dev/null -w '%{http_code}' http://192.168.31.51:8090/ocap/me/privacy` | 200（返回 index.html） |
| 外网首页 | `curl -s -o /dev/null -w '%{http_code}' https://ai-freeark.xin/ocap/` | 200 |
| 关键文案（制品） | `dist/assets/*.js` grep `隐私保护指引`、`2026-12-02`、`财务公开` | 各命中 ≥ 1 |
| 菜单顺序（制品） | grep 一级顺序数组 | 主页/财务公开/信息公开/业委会决议/投票 顺序正确 |
| Freeark 未受影响 | `curl -s https://ai-freeark.xin/`；`ssh … 'systemctl --state=failed --no-pager'` | 200；无 freeark 失败 |
| nginx 未变 | `ssh … 'sudo nginx -t'` | syntax is ok |
| 人工清单 | MANUAL-001~003（e2e 报告） | 全部符合预期 |
