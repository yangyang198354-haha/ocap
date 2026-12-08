<file_header>
<author_agent>devops-engineer</author_agent><timestamp>2026-12-08T08:14:37+08:00</timestamp><project_name>ocap_cyber_observability</project_name><version>1.0.0</version><input_files><file>../architecture/module_design.md</file><file>../development/implementation_plan.md</file><file>../testing/e2e_test_report.md</file></input_files><phase>PHASE_11a</phase><status>APPROVED</status>
</file_header>

## 范围与授权
目标仅画像测试Pi；后端+Web，单实例recreate，需停机排空。E1仅计划，本次未SSH/上传/安装/迁移/重启，E2另需用户授权。小程序仅有已验证build:mp-weixin产物，微信上传/审核/发布另按既有人工流程，不属于ocap-deploy。无新依赖、服务、端口、nginx/timer或FreeArk变更。

## 组件与顺序
后端双venv同源码；新0006仅CyberTrace.details JSON默认{}，须迁移后才启新服务；Web更新过程卡与后台审计。worker沿CYBER_PRIVATE_ROOT/observability写NDJSON，无新增systemd可写路径。数据库诊断180天问答生命周期；文件30天、8×8MiB（含当前），不输出原始推理/材料。

## E2预检（尚未执行）
|检查|方法与标准|
|---|---|
|授权/制品|确认E2范围及批准计划，按cicd_pipeline记录提交/推送/CI SHA或明确授权的WORKTREE manifest；本轮不自动提交|
|连接|画像P7已登记入口，BatchMode/StrictHostKeyChecking；核对既有ED25519指纹，错误即停，不自动接受|
|资源/布局|df -h /home、free -m：至少2GB/500MB且足够backend+cyber+web及DB快照；realpath核验ROOT和备份目录，无未知symlink或数据目录|
|运行单元|systemctl show ocap-backend ocap-cyber-worker -p ExecStart -p WorkingDirectory -p ActiveState，确认双venv解释器及同backend源码；记录原状态|
|兼容/配置|两venv pip check、LangGraph1.2.25最小无网络图，配置文件存在但不输出内容；本轮无依赖升级，不自动pip升级全栈|
|迁移|本地makemigrations --check --dry-run --settings=config.test_settings；目标showmigrations --plan，记录实际状态，仅审阅0006及其必需前序，其他未预期迁移停止|
|日志|解析worker实际CYBER_PRIVATE_ROOT路径但不打印配置内容；observability若已存在须非symlink、目录0700/文件0600、worker账号可写，Web无需新写权；观察原cursor和容量，不重置日志|
|静态|Web dist/index.html与/ocap/assets路径，包hash与清单一致；确认nginx实际worker对暂存静态目录可遍历/读取|

skill旧“无新增迁移”及timer不存在断言不适用本轮；不在目标生成迁移。目标实际状态未知，不拿历史报告当当前证据。

## 锚点与变量
下列命令仅E2在目标交互shell执行，避免本地变量经SSH引号错误展开：`set -euo pipefail; umask 077; ROOT=/home/yangyang/ocap; TS=$(date +%Y%m%d%H%M%S); SNAP="$ROOT/snapshots/observability-$TS"; mkdir -p "$SNAP"`。记录一次TS，校验14位数字及realpath包含关系。WEBPY/WORKPY来自实际ExecStart。源码暂存位于SNAP/new，WEBNEW位于ROOT/web/ocap.new-$TS；任何路径不符则停止。

## 部署
每步失败立即停止并执行对应逆操作；未发生目标变更则直接失败，无需恢复数据。
|DEPLOY|位置/命令或操作|预期|回滚|
|---|---|---|---|
|001|开发机按manifest打包backend/Web，scp整包；目标sha256sum -c及tar -tzf安全校验，解到暂存|两JSON、新观测模块及0006完整，不含运行数据|001|
|002|目标sudo systemctl stop ocap-backend；worker继续自然排空；只读ORM确认QUESTION/INGEST/RISK QUEUED/RUNNING为0，再stop ocap-cyber-worker|无新请求/在途任务，不能排空即停止，不强改DB状态|002|
|003|目标tar -czf "$SNAP/backend.tar.gz" -C "$ROOT" backend；同样备份cyber及web；一致性mysqldump至私有SQL，认证只用受保护配置；校验各tar可读/SQL非空及hash|双venv、env、业务private/var、旧Web和DB有锚点；备份失败不继续|003|
|004|目标按审阅manifest逐文件copy后端，保存old-exists及原hash；不递归替换backend，不覆盖env/venv/var/private|受控源码一致，双venv无需搬迁或重新安装依赖|004|
|005|新源码仍在且服务停止时，加载既有环境不回显，WEBPY manage.py showmigrations --plan；审核后migrate --noinput及check|0006成功，非预期迁移停止，应用/库一致|005|
|006|静态暂存目录局部umask022，解Web包并保留可读mode；逐hash核验后将当前web/ocap（若存在）mv至ocap.previous-$TS，再将WEBNEW mv至ocap|新静态包可被nginx读取，私有快照仍077；两次移动间失败可恢复|006|
|007|sudo systemctl start ocap-cyber-worker；start ocap-backend；执行下表验证|两服务active，日志/进度/接口可用|007|

不启动run-due-jobs timer做冒烟，避免真实清理写入；不重启FreeArk或nginx。数据库备份只供人工灾难恢复，不自动覆盖合法新写入。

## 回滚（实际顺序007→006→005→004→003→002→001）
先核验TS、SNAP realpath、tar/hash及manifest；从失败步骤逆序。所有文件操作仅ROOT内已验证绝对路径。
|ROLLBACK|逆操作及核验|
|---|---|
|007|stop ocap-backend及ocap-cyber-worker，记录已开始的新请求；若新版本已经接收任务，先用新版本受控排空，不能把冻结计划直接交旧代码|
|006|web/ocap.previous-$TS存在且已核验时：当前ocap若为目录先mv至ocap.failed-$TS，再mv previous回ocap；若当前缺失直接恢复previous。previous缺失则从web.tar.gz解到SNAP/restore-web，校验后将其中ocap复制到新的暂存目录再mv到最终路径；未知symlink或非目录停止，不盲删。检查nginx worker实际读取及入口200|
|005|默认保留0006额外列，旧代码忽略即可。若必须删列，先在新代码尚在时由人确认后WEBPY manage.py migrate cyber 0005_langgraph_orchestration；[MANUAL_ROLLBACK_REQUIRED：删除新诊断字段不可恢复]，不整库回退|
|004|backend.tar.gz解到SNAP/restore-backend，仅按旧源码manifest逐文件恢复、核验hash；本次新增源码按old-exists清单逐个移除，不触及运行文件。backend缺失时先mkdir再仅恢复源码；若venv受损才从快照恢复到其原绝对路径，两venv分别pip check，不能搬路径后运行|
|003|保留快照/SQL/cursor供审计，不恢复private、env、var或observability覆盖新状态；确认诊断数据及业务新写入仍在|
|002|确认无新冻结计划交旧代码后，仅恢复部署前active服务，先worker后backend；执行存活/日志/API/静态只读验证|
|001|保留制品与manifest/hash作审计，不清空目标目录；将来经授权源头修复再走正常CI|

任何回滚失败停止，记录每组件已恢复/未恢复/未知及当前服务状态，标ROLLBACK_FAILED交人工。整库恢复、丢弃新业务数据或无法排空计划均[MANUAL_ROLLBACK_REQUIRED]，不可自动处理。

## 部署后验证
|检查|方法/成功标准|
|---|---|
|运行|systemctl is-active双服务；本次journalctl脱敏检查，无新Traceback/导入失败|
|版本/迁移|backend源码manifest、两JSON、0006和Web hash一致；showmigrations确认0006，双venv pip check通过|
|API/外网|错误测试凭据POST /api/v1/admin/auth/login返回400/401；GET外网/ocap/及新JS/CSS资源200、非空、正确MIME；深链/ocap/cyber按实际路由核验SPA回退|
|日志|worker实际可写observability，权限0700/0600；cursor正常推进、NDJSON含trace/request/task/attempt及安全原因码，无原始问答/材料；文件总量≤64MiB、30天不延寿；IO失败仅安全健康码|
|关键功能|获准后唯一测试请求自介、公开业务查询、失败保留过程及诊断ID，Web/后台关联；真实模型调用另需明确授权，否则标未执行。无资格/跨用户诊断拒绝，不创建真实用户账号|
|边界|本轮离线API/组件全通过不代表浏览器视觉、微信真机/麦克风或真实模型质量已验收；小程序发布另行处理|

## 执行记录
E2每步记录实际命令、开始/结束、退出码、脱敏输出及锚点，未执行步骤不得标成功。本轮仅E1文档，等待部署授权。
