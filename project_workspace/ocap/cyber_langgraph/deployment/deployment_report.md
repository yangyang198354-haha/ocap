<file_header>
<author_agent>devops-engineer</author_agent><timestamp>2026-12-07T21:06:13+08:00</timestamp><project_name>ocap_cyber_langgraph</project_name><version>1.0.0</version><input_files><file>deployment_plan.md</file><file>../phase_status.md</file></input_files><phase>PHASE_11b</phase><status>APPROVED</status>
</file_header>

## 摘要与授权核对

cyber-langgraph-E2-002；PRODUCTION_DEPLOY_CONFIRM=true，PM明确release许可；用户本轮授权git push然后部署。目标=画像测试Pi，计划1.0.0/APPROVED。不是生产环境。部署提交2834dd05439f6ceb06e56c6133d7ff8e8a584dd3，origin/main推送由PM确认成功。后端与已验收355cb38一致。最终DEPLOYED_SUCCESSFULLY；7/7步骤完成，无回滚。只部署后端，不更新远端前端分页产物、nginx或FreeArk。

目标时间窗口2026-12-07 21:00:35至21:05后；两服务维护停止约21:00:36至21:04:05。锚点/home/yangyang/ocap/snapshots/langgraph-20261207210035。

## 分步执行

|步骤|实际命令/行为|结果与输出|
|---|---|---|
|001|git archive --format=tar.gz 2834dd0:backend；scp单包；远端sha256验证与tar安全解包|PASS；制品SHA256 1b80455afb0e77ec93f08a5460c580c89721684f3b864bdddd58b2eae2b74658，含两JSON及0005|
|002|sudo systemctl stop ocap-backend；ORM聚合QUEUED/RUNNING为0；stop worker|PASS，无强杀/手改任务|
|003|tar -czf备份backend和cyber全目录；mysqldump --single-transaction --no-tablespaces|PASS，包含两个原venv、env、private及var；认证仅在子进程环境传递、不记录值。两tar后续可列目录、SQL非空|
|004|新包按清单逐文件copy2进backend，保存old-exists.json|PASS，不递归替换目录；env/运行资料不在制品中|
|005|两个现有Python分别pip install -r requirements.txt、pip check、/tmp/lg_probe.py|PASS，两次No broken requirements found及LANGGRAPH_PROBE_OK 1.2.25|
|006|MigrationExecutor审核全部待应用计划，再migrate/check|PASS，仅cyber0005；Applying cyber.0005_langgraph_orchestration OK；0 issues|
|007|start worker/backend，API及外网检查、源码与资产校验|PASS，两active，API400、Web200；452源码逐hash一致|

每阶段原始脱敏执行日志：output/lg-prepare.log、lg-install.log、lg-migrate-start.log、lg-verify.log、lg-final.log；执行脚本output/lg_release.py、lg_probe.py、lg_migrate.py、lg_verify.py。脚本以目标实时时间记录锚点，日志保存实际输出。SSH使用StrictHostKeyChecking=yes、BatchMode=yes；已知指纹匹配skill。

## 验证结果

双Python3.13.5，依赖分别安装且最小真实图invoke通过；本次解析langchain-core1.9.2（本地验收曾1.9.1），精确固定的LangGraph1.2.25不变，pipcheck和目标实际最小图均通过；没有把目标环境宣称完全等同本地锁定环境。新增依赖以requirements合法范围解析。

首次API在systemctl刚启动后探测返回000，后续独立复测400，无需回滚。两服务日志窗口无新增Traceback/导入失败，gunicorn监听9000并启动4worker。GET外网/ocap/200。两JSONhash与制品一致，452源码全匹配。真实MigrationRecorder确认0005，本地self_introduction含赛博；未创建真实账号或调用模型。快照可读、DB备份非空。部署后磁盘仍5.8GB可用。

## 回滚与当前状态

无步骤失败，未执行回滚。原目录/双venv完整快照及数据库SQL保留在上述锚点，old-exists.json记录源码原存在性。若需恢复按批准计划逐源码和双venv恢复，保留合法新业务数据；默认不撤销0005字段。禁止直接还原整库或cyber/private覆盖新资料。部署前数据路径无symlink；安装只覆盖受控源码，未触碰运行资料。

## 遗留及边界

没有真实模型付费请求、微信真机或麦克风验证；CASE→LAW业务模型质量、真实用户会话仍属既定人工边界。没有手工调整内存、swap或全局Python；预检available844MB，swap使用1651MB，资源需日常观察。部署前pip dry-run未单独执行：完整快照之后两个环境实际安装成功，未出现需要回滚的安装失败；未声称执行dry-run。pip freeze未另存文本，原始两个venv完整快照可恢复。无产品/测试/CI/记忆更改，无commit/push。

## 历史

E2-001仅只读预检并因具体origin确认等待而停止，无目标写入；不把其当失败。本次PM已确认push与release，完成发布。
