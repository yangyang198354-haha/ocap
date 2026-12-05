---
feature: ocap_cyber_web_chat
doc_type: deployment_report
status: DEPLOYED_SUCCESSFULLY
version: 1.0.0
date: 2026-12-05
environment: 树莓派测试环境
---

# 赛博 Web 聊天改版部署记录

用户本轮明确授权“提交，推送，部署”。发布范围为聊天改版的 6 个代码/测试文件及改版记录；保留其他 agent 的小程序、记忆与阶段文档改动。执行依据 `.agents/skills/ocap-deploy/SKILL.md`，本次按增量发布范围裁剪，无数据库或服务配置变更。

## 版本与制品

- 代码提交：`8463c8351ca6a3c78c93020ba59b4df74d127610`，`feat(cyber): refine themed web chat and stream progress`。
- 已推送 `origin/main`，`git ls-remote` 核对一致；同时推送先前尚未推送的祖先提交 `f30ea8b`、`72c3115`，没有改写远端历史。
- 后端：从提交通过 `git archive` 生成增量 tar，仅 `backend/apps/cyber/views.py` 与 `backend/tests/integration/test_cyber_lifecycle.py`；没有覆盖目标机其他配置或源码。
- Web：从本次已提交且工作区无其他前端源码差异的文件构建；`VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/` 通过。
- 后端 tar SHA256：`7c7de47f5d73cad693a4cf42755ed912e48c4369207a998f064b823dd99920ff`。
- Web tar SHA256：`ae77a7ebb3e4711370452587312d30c7b2fec7dea0103842f0a2efbc39ed9d2f`。
- 本地执行脚本与制品：`output/cyber-web-release-8463c83/`；目标临时文件 `/tmp/ocap-cyber-web-{backend,frontend,deploy,verify}-8463c83.*`。

## 预检与执行

目标 `yangyang@192.168.31.51`，SSH 严格主机校验。前置本地 24 项前端、32 项后端相关测试通过；本轮本地 `makemigrations --check --dry-run --settings=config.test_settings` 为 `No changes detected`。

| 步骤 | 命令/范围 | 结果与证据 |
|---|---|---|
| 预检 | `df`、`free`、`ss`、`systemctl`、`.env` 存在性 | 磁盘可用 8.7G，内存 available 1247MB；backend/worker active；端口归属符合既有部署；未输出任何密钥 |
| 迁移/依赖/配置 | 目标 venv `manage.py check`、`showmigrations --plan`、`pip install --dry-run`、`sudo nginx -t` | Django 5.2.19；check 无问题；无未应用迁移；依赖已满足；nginx 语法通过 |
| DEPLOY-001 | 目标 `tar czf` 后端与 Web 全快照、复制两份 nginx 配置 | 锚点 `20261205171943`，backend 50M、web 262M；两份 tar 完整可列出；见下方验证权限修正 |
| DEPLOY-002 | 两个 tar 经 scp 上传，`sha256sum -c`；后端 tar 解入 ocap 根目录 | 两项制品哈希匹配，更新范围限定两个后端文件 |
| DEPLOY-003/004 | 无新增依赖/迁移，跳过安装和迁移执行 | 已预检依赖及迁移；没有向现有业务库写入验收数据 |
| DEPLOY-005 | `manage.py check`、`sudo systemctl restart ocap-backend` | 17:22:35 开始更新，17:22:38 后端恢复；只重启 ocap-backend，worker 保持运行 |
| DEPLOY-006 | 解压至 `web/ocap.new.20261205171943`；旧目录改名保留；切换新目录 | 17:22:38 完成；HTTP 返回 index 与磁盘文件完全一致；发布标记更新为代码提交 |
| DEPLOY-007/008/009 | 无 nginx/systemd/timer 变更，跳过 | 未 reload/restart nginx，未重启或停止 Freeark，未执行到期任务 |

预检与快照命令未逐项采集精确起止时间；以上仅记录工具输出可核实的时间及结果，不补造耗时。

快照验证曾因 root 创建的后端快照为 0600、普通部署用户不可读而退出；当时尚未更新业务代码。随后将该快照属主改为部署用户、快照权限保持 0600，重新验证两份 tar 均成功，才继续发布。后端重启后的首次 curl 短暂连接失败，配置的重试成功后才切换 Web，未触发回滚。

## 部署后验证

- `http://127.0.0.1:8090/ocap/` 与 `https://ai-freeark.xin/ocap/`：200，返回的 index 与已上传产物完全一致。
- 内外网分别验证入口 JS/CSS 及两个 `Cyber-*.js`，共各 4 个资源，均 200 且 SHA256 与磁盘文件一致。
- 内外网 `/ocap/cyber`：SPA 回退 200；`/ocap/api/v1/cyber/capabilities` 未认证访问均为 401。
- 构建产物包含新聊天标题、处理过程和 `/ocap/api/v1` 前缀；不包含原有整段记录/风险分析提示。
- `ocap-backend`、`ocap-cyber-worker` 均 active；无 failed 单元；backend 自 17:22:35 起错误级别 journal 无记录。
- Freeark：8080 首页 200、8000 根路径 404（与部署前基线一致）、外网根首页 200。其代码、端口、配置和服务未修改。

没有使用真实业主账号或调用真实 AI 供应方；本次部署验证覆盖发布和接口可达性，不把此前待完成的模型质量/真实 RAG/麦克风验收标成通过。

## 回滚锚点与范围

目录 `/home/yangyang/ocap/snapshots/` 保留 `backend-20261205171943.tar.gz`、`web-20261205171943.tar.gz`、`nginx-ocap-20261205171943.bak`、`nginx-freeark-20261205171943.bak` 以及旧版本标记备份。旧 Web 目录为 `/home/yangyang/ocap/web/ocap.old.20261205171943`，保留至少 7 天。

若需回滚本次发布，可恢复旧 Web 目录并从 backend 快照仅恢复上述两个后端文件，再重启 ocap-backend、验证内外网与 Freeark；无需反向迁移、改动环境配置或操作 Freeark。实际未触发回滚。部署脚本已设错误捕获，执行失败会恢复本次修改的文件和 Web 目录；本次最终 `DEPLOYED_SUCCESSFULLY`。
