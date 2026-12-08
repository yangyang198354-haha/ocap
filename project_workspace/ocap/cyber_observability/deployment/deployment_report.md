<file_header>
<author_agent>devops-engineer</author_agent><timestamp>2026-12-08T08:43:56+08:00</timestamp><project_name>ocap_cyber_observability</project_name><version>1.0.0</version><input_files><file>deployment_plan.md</file><file>../phase_status.md</file></input_files><phase>PHASE_11b</phase><status>APPROVED</status>
</file_header>

## 摘要及授权核对
cyber-observability-E2-001；PM invocation明确PRODUCTION_DEPLOY_CONFIRM=true，目标画像测试Pi；E1计划1.0.0 APPROVED，用户本轮授权提交、推送、部署。提交3a94b46de9af279a8c286fcff236803deaaea935已由PM推送。最终DEPLOYED_SUCCESSFULLY，7/7步骤完成，无回滚。只部署backend与Web，小程序不上传微信。

维护停止约2026-12-08 08:38:06至08:41:35，验证至08:43。回滚锚点/home/yangyang/ocap/snapshots/observability-20261208083805。

## 分步执行
|DEPLOY|实际操作及证据|结果|
|---|---|---|
|001|git archive 3a94b46:backend；当前源码与提交一致，VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/成功；scp两tar和受控脚本，远端SHA256及tar路径校验|PASS|
|002|stop backend；ORM确认QUEUED/RUNNING的Job与Question为0；stop worker|PASS|
|003|tar完整backend/cyber/web，含双venv/env/私有资料；mysqldump --single-transaction --no-tablespaces一致备份，认证仅子进程环境；tar可读及SQL非空|PASS|
|004|按新源码文件清单copy2，保存old-exists；460文件逐hash验证，未递归替换目录或覆盖运行数据|PASS|
|005|仅待迁移cyber0006，migrate --noinput成功，manage.py check 0issues|PASS|
|006|新Web暂存目录755/文件644，旧ocap改名previous，双移动异常分支可恢复；122静态文件hash一致|PASS|
|007|start worker/backend；API、静态、迁移、日志和备份核验|PASS|

## 验证
预检5.8GB可用、available1224MB；两服务active，Python3.13.5，双venv既有依赖，无新安装/升级。worker pipcheck在前检查通过，backend pipcheck在后通过。主机指纹匹配skill，SSH BatchMode及StrictHostKeyChecking。

最终两服务active，API错误测试请求400，外网/ocap/200；index-CoAHrNvM.js 200 application/javascript、index-BI9uRyao.css 200 text/css，实际外网字节hash与本地目标文件一致。源码460/静态122逐hash匹配制品，MigrationRecorder确认0006；确定性self_introduction含赛博。私有日志目录0700及cursor正常，worker首次EXPORT_CURSOR_RESET为初始化固定健康码，启动日志无新增Traceback/导入失败。无真实模型、真实用户账号或业务写入冒烟，不声称两个真实付费问答已线上验收。

## 证据与偏差
output/obs-deploy-web-build.log、obs-deploy-prepare.log、obs-deploy-activate.log、obs-deploy-verify.log、obs-deploy-health.log、obs-deploy-assets.log。脚本output/obs_deploy.py、obs_verify.py。backend包SHA256 b584cfa5e6e92b8dcd41689ed40bae74dd2f4a0f2dba1c0abb81a2bd4fce5d88；Web包9ed17eb3c9cc9637cd493f861fe9fa27e73581aaf652a1567eced1875c8e9251。

首轮准备脚本在任何变更前错误要求旧源码显示0006，断言停止；修为旧源码无待迁移，新源码安装后严格只允许0006，重跑成功。此为操作脚本预检错误，不是产品故障；没有跳过迁移审核。无步骤失败或回滚。

## 回滚与边界
快照含backend/cyber/web及database.sql，old-exists清单记录原源码存在性，旧Web目录ocap.previous-observability-20261208083805保留。回滚按批准计划逐源码/静态恢复，默认保留0006列，不盲恢复新业务private/数据库/cursor。未改变FreeArk、nginx、timer、全局Python、产品或测试。真实模型/browser视觉/微信设备及小程序上传发布仍待对应人工流程。
