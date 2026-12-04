<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-12-04T10:35:19+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/deployment/deployment_plan.md</file><file>project_workspace/ocap_web_nav_menu_refine/testing/e2e_test_report.md</file></input_files>
  <phase>PHASE_11b</phase>
  <status>DEPLOYED</status>
</file_header>

# 部署报告 — Web 用户菜单文案与导航顺序细化

## 授权与环境

- 授权依据：2026-12-04 用户在本轮选择“提交并部署到测试环境”，即 `PRODUCTION_DEPLOY_CONFIRM=true`。
- 环境：测试（内网）树莓派 `192.168.31.51`（用户 `yangyang`），nginx `8090`，`http://192.168.31.51:8090/ocap/`。
- 部署对象：仅 Web 前端静态目录；后端、数据库、nginx、`.env`、小程序均未变更。

## 制品与版本

| 项 | 值 |
|---|---|
| Git commit | `2dbe216`（已推送 `85231c2..2dbe216 main -> main`） |
| 前端构建 | `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/` → `✓ built in 9.14s` |
| 制品 SHA256 | `E16654E5255B49778292AB080B0ACEF9CF4F30C16093A4E53491978E722A561C` |
| 制品大小 | 28,406,043 bytes |
| 回滚快照 | `/home/yangyang/ocap/snapshots/web-20261204103353.tar.gz`（183M，`ANCHOR_TS=20261204103353`） |
| 旧静态目录 | `/home/yangyang/ocap/web/ocap.old.20261204103431` |
| 切换时间 | `SWAPPED_TS=20261204103431` |

## 执行记录

| 步骤 | 结果 |
|---|---|
| DEPLOY-001 构建 | 成功；制品 grep `隐私保护指引`、`2026-12-02` 命中（`index-Ch62N3ny.js`、`MePrivacy-DnzYpOO9.js`） |
| 预检 | 主机 `raspberrypi`；目录存在；`/home` 可用 9.3G；可用内存 1378M；全部通过 |
| DEPLOY-002 上传 | `/tmp/frontend_dist.tar.gz` 28,406,043 bytes，与本地一致 |
| DEPLOY-003 原子切换 | `ocap.new` 校验 `index.html` 后切换；旧目录保留为 `ocap.old.20261204103431` |
| DEPLOY-004 验证 | 见下表，全部通过 |

## 部署后验证

| 检查项 | 结果 |
|---|---|
| 后端存活 `systemctl is-active ocap-backend` | `active` |
| 后端日志尾部 | 无 Traceback/ERROR；最近请求均 200 |
| 内网首页 `http://192.168.31.51:8090/ocap/` | 200 |
| 内网隐私深链 `/ocap/me/privacy` | 200 |
| 外网首页 `https://ai-freeark.xin/ocap/` | 200 |
| 外网隐私深链 `/ocap/me/privacy` | 200 |
| 外网静态资源 `assets/index-Ch62N3ny.js` | 200 |
| 制品与线上资源一致性 | 线上 `index.html` 引用 `assets/index-Ch62N3ny.js`，与本次构建一致 |
| Freeark | 根路径 200；`systemctl --state=failed` 中 freeark 计数 0 |
| nginx 配置 | `nginx: configuration file /etc/nginx/nginx.conf test is successful` |

## 回滚信息

- 首选：`ROLLBACK-003`，将 `ocap` 移为 `ocap.failed.<TS>`，恢复 `ocap.old.20261204103431`。
- 备用：`sudo tar xzf /home/yangyang/ocap/snapshots/web-20261204103353.tar.gz -C /home/yangyang/ocap`。
- 本次未触发回滚。

## 未部署项与后续

- 小程序：仅本地构建 `dist/build/mp-weixin`，未上传审核；需人工导入开发者工具完成 MANUAL-002。
- 人工验收：MANUAL-001（窄屏无横向滚动）、MANUAL-003（真机隐私入口）待用户在浏览器强刷后确认。
- 本地临时包 `frontend_dist.tar.gz` 已清理。
