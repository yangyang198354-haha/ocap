<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-12-03T23:30:18+08:00</timestamp>
  <project_name>ocap_web_nav_restructure</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_restructure/deployment/deployment_plan.md</file><file>project_workspace/ocap_web_nav_restructure/phase_status.md</file></input_files>
  <phase>PHASE_11b</phase>
  <status>APPROVED</status>
</file_header>

# 部署报告 — Web 导航栏菜单调整

## 摘要

- 目标环境：测试（内网），树莓派 `192.168.31.51`；策略：recreate（静态目录原子替换）。
- 版本：`0a112904c8eadf9094e25c76b88e70ea22f35748`，与 `origin/main` 一致。
- 开始/结束：2026-12-03 23:26 ~ 23:30 +08:00。
- 回滚锚点：`20261203232749`；快照 `/home/yangyang/ocap/snapshots/web-20261203232749.tar.gz`；旧目录 `/home/yangyang/ocap/web/ocap.old.20261203232749`。
- 总步骤 4 / 完成 4 / 失败 0 / 跳过 0。
- 最终状态：**DEPLOYED_SUCCESSFULLY**。

## 授权核对

- 授权来源：用户当轮“授权部署到测试环境”，随后明确允许非沙箱 GitHub 与 SSH/SCP 外部访问；E2 invocation `special_instructions` 含 `PRODUCTION_DEPLOY_CONFIRM=true`。
- 授权环境名 = 计划环境名 = 画像 P7 环境名：`测试（内网）`。
- 计划版本：`deployment_plan.md` 1.0.0 = phase_status 登记 APPROVED 1.0.0。
- 范围：仅前端静态发布；未改后端、数据库、`.env`、nginx、Freeark 或 timer。

## 分步执行

| DEPLOY | 命令 | 开始 | 耗时 | 结果 | 输出摘要 |
|---|---|---|---|---|---|
| DEPLOY-001 | `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/`；tar 打包 | 23:27 | 16.28s 构建 | SUCCESS | `✓ built in 16.28s`；产物含“业委会决议/财务公开” |
| DEPLOY-002 | `scp ocap_nav_frontend_dist.tar.gz …:/tmp/`；SHA256 比对 | 23:28 | <1min | SUCCESS | 两端 SHA256 `05e999b3eafb9527fcd87f2013dadc5159c81350420dcc1796c894cd2c362137` 一致 |
| DEPLOY-003 | 解包到 `ocap.new`，`ocap→ocap.old.20261203232749`，`ocap.new→ocap` | 23:29 | <1min | SUCCESS | `SWAPPED_TS=20261203232749`；新 `index.html` 存在 |
| DEPLOY-004 | 内外网 curl、静态/SPA/服务验证 | 23:29~23:30 | <1min | SUCCESS | 所有 URL 200；`ocap-backend` 与 nginx 均 active |

补充预检与锚点：本地 HEAD = `origin/main`；磁盘可用 9.4G、内存 available 1352M；`.env` 与 web 目录存在；`nginx -t` 成功；Freeark 基线 200；快照 163285268 字节且可读取。

## 验证结果

| 检查项 | 实际结果 | 通过 |
|---|---|---|
| 内网首页 `http://192.168.31.51:8090/ocap/` | 200 | 是 |
| 内网静态 `/ocap/assets/index-CoVSr0Zg.js` | 200 | 是 |
| 外网首页 `https://ai-freeark.xin/ocap/` | 200 | 是 |
| 外网静态资源 | 200 | 是 |
| SPA 深链 `/ocap/claims/todo` | 200 | 是 |
| SPA 深链 `/ocap/units/appeal` | 200 | 是 |
| Freeark 首页 | 200 | 是 |
| 后端与 nginx 存活 | `active` / `active` | 是 |
| nginx 语法 | syntax ok / test successful | 是 |
| 新导航文案制品 | 目标机 assets 命中“财务公开” | 是 |
| 后端近 5 分钟日志 | 无 Traceback/ERROR | 是 |
| failed systemd units | 无输出 | 是 |

## 回滚记录

未执行回滚。旧目录与 tar 快照均保留。

## 遗留问题

- 真机/浏览器人工验证 M-01~M-05 仍需按需执行。
- 登录页 3 个既有失败按用户要求另行修复，不影响本次前端静态部署结果。
