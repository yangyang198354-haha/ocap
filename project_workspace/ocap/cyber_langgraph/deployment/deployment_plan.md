<file_header>
<author_agent>devops-engineer</author_agent><timestamp>2026-12-07T07:59:16+08:00</timestamp><project_name>ocap_cyber_langgraph</project_name><version>1.0.0</version><input_files><file>../architecture/module_design.md</file><file>../architecture/tech_stack.md</file><file>../development/implementation_plan.md</file><file>../testing/e2e_test_report.md</file></input_files><phase>PHASE_11a</phase><status>APPROVED</status>
</file_header>
## 范围、目标与策略

仅画像P7树莓派测试环境；物理tar/scp/systemd，backend-only，单实例recreate，存在停机，时长由现场排空和依赖安装决定，不承诺秒数。无需新服务、容器、前端发布、nginx或timer变更。等待明确E2授权，本文件中的命令均未执行。

|组件|变化|运行单元|
|---|---|---|
|backend/apps/cyber|真实图、固定计划、委派、Profile/Skill JSON、上下文及诊断|ocap-backend、ocap-cyber-worker|
|requirements.txt|langgraph==1.2.25|两个实际运行venv|
|cyber/0005|Question.orchestration JSON字段|共享MySQL；手写迁移|

架构“同venv”是设计假设；仓库worker模板实际使用/home/yangyang/ocap/cyber/venv/bin/python，WorkingDirectory为backend。发布前以systemctl show确认；本计划同步两个现有venv的依赖，不迁移服务路径。若实际工作目录/源码不同或无法证明一致，停止E2交人工澄清。

## 预检

以下目标命令仅在后续授权E2时执行。SSH入口、主机指纹取画像P7及ocap-deploy skill；命令在交互式目标shell执行，避免本地变量跨SSH引号误展开。绝不打印.env/worker.env或完整systemd Environment。

|检查|命令/操作|通过标准|
|---|---|---|
|授权与版本|核对E2授权、计划批准版；记录git rev-parse HEAD及工作树摘要|来源为用户授权；区分CI SHA与WORKTREE，不自行push|
|服务与源码|systemctl show ocap-backend ocap-cyber-worker -p ExecStart -p WorkingDirectory -p ActiveState|两者执行同backend源码；记录原active状态、解释器真实路径|
|资源|df -h /home；free -m|至少skill要求2GB磁盘/500MB内存，且足以双venv快照；不足停止|
|Python|两个解释器执行python -c 'import sys; assert sys.version_info >= (3,10); print(sys.version)'|不自动升级Python；实际依赖可安装才继续|
|状态布局|核对.env、worker.env、venv、var/media/uploads及cyber/private实际路径|全有备份/排除清单，无未知运行数据目录|
|迁移|本地makemigrations --check --dry-run --settings=config.test_settings；目标showmigrations --plan|本地无漂移；记录目标实际迁移；0005可预期未应用，不沿用skill陈旧“无新增迁移”断言|
|制品|SHA256核对、tar -tzf；检查新模块/两JSON/0005齐全|无敏感运行状态、路径穿越或symlink覆盖|
|依赖|新requirements在暂存目录，对两个venv分别pip install --dry-run -r <暂存>/requirements.txt|退出0；架构/可编译包满足，否则停止|

## 变量和回滚锚点

目标shell：`set -euo pipefail; umask 077; ROOT=/home/yangyang/ocap; TS=$(date +%Y%m%d%H%M%S); SNAP="$ROOT/snapshots/langgraph-$TS"; mkdir -p "$SNAP"`。
记录TS一次，后续复用；执行前核验TS为14位数字，realpath确认ROOT及SNAP均在指定ocap根内。ROOT/backend不得为未知symlink。WEBPY/WORKPY从已核验ExecStart取得，不凭猜测覆盖。新包先解到ROOT/snapshots下独立暂存目录，禁止解包覆盖本地数据。

## 部署步骤

每步失败立刻停止，从失败步骤逆序回滚；快照未完成且尚无变更时直接失败停止。

|步骤|位置/命令或操作|预期|回滚|
|---|---|---|---|
|DEPLOY-001|开发机按cicd_pipeline制品规则生成源码清单/hash、tar；scp单包；目标校验并解包暂存|manifest完全一致，运行数据不在包中|ROLLBACK-001|
|DEPLOY-002|目标进入维护窗口：停止ocap-backend以阻止新请求；保留worker排空已有QUESTION/INGEST/RISK；用Job/Question只读计数确认PENDING/RUNNING为0，再systemctl stop ocap-cyber-worker|无新请求，无在途/冻结任务；若不能排空，停止部署，不强杀后交旧代码重放|ROLLBACK-002|
|DEPLOY-003|目标：tar -czf "$SNAP/backend.tar.gz" -C "$ROOT" backend；tar -czf "$SNAP/cyber.tar.gz" -C "$ROOT" cyber；两个venv执行pip freeze写各自私有清单；记录迁移状态及服务原状态；按既有数据库备份流程生成一致性mysqldump快照（认证用受保护配置，不把口令放命令行）；tar -tzf及校验和验证|源码、两个venv、.env/worker.env、运行资料、DB均有私有可恢复锚点；备份失败不继续|ROLLBACK-003|
|DEPLOY-004|目标按新manifest逐文件安装暂存源码到backend；只覆盖经审阅源码相对路径；新目录存在性核验；不递归删除backend，不替换/搬迁venv|新模块/JSON/0005存在，.env/var/media/uploads/cyber/private不动|ROLLBACK-004|
|DEPLOY-005|目标两个解释器分别 -m pip install -r "$ROOT/backend/requirements.txt"；分别 -m pip check；分别验证LangGraph版本并运行下方无模型最小图|两环境依赖和定义版本一致|ROLLBACK-005|
|DEPLOY-006|backend目录加载既有环境且不回显；WEBPY manage.py showmigrations --plan并审核；WEBPY manage.py migrate --noinput；manage.py check|仅经审阅迁移应用，0005成功；若发现额外迁移暂停重新评审|ROLLBACK-006|
|DEPLOY-007|systemctl start ocap-cyber-worker；systemctl start ocap-backend；部署后验证|两服务active、无新异常|ROLLBACK-007|

DEPLOY-002检查须使用项目已定义ORM及枚举只读计数，不假设删除任务的产品API存在。若任务无法自然排空，不自行写DB取消/重置；停止并报告，等待可审阅恢复方案。部署源码安装清单保存旧文件是否存在，回滚仅移除本次新增源码；不得按未知文件列表递归删除。

最小图在两个venv分别执行（不加载业务模型，不请求外网）：
```python
from importlib.metadata import version
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langsmith import tracing_context
assert version('langgraph') == '1.2.25'
class State(TypedDict):
    value: int
builder = StateGraph(State)
builder.add_node('probe', lambda state: {'value': state['value'] + 1})
builder.add_edge(START, 'probe'); builder.add_edge('probe', END)
with tracing_context(enabled=False):
    assert builder.compile().invoke({'value': 1})['value'] == 2
```

## 回滚步骤（实际顺序007→006→005→004→003→002→001）

恢复前校验TS、SNAP realpath、tar清单与SHA256；只停止ocap服务，不触碰freeark-*。所有恢复保留自发布以来的新业务数据，DB不自动还原。

|步骤|严格逆操作/命令|通过标准|
|---|---|---|
|ROLLBACK-007|systemctl stop ocap-backend；systemctl stop ocap-cyber-worker|禁止新任务和混合源码运行|
|ROLLBACK-006|默认不撤销0005，保留额外JSON列供旧代码忽略；记录迁移仍为0005。若必须降至0004，先在新代码仍在时由人确认后执行WEBPY manage.py migrate cyber 0004_orchestration_sessions|保留业务数据；删字段会丢诊断元数据，标MANUAL_ROLLBACK_REQUIRED；不自动还原整库|
|ROLLBACK-005|将两个venv从各自快照解到私有暂存，核对真实绝对目标路径后原位置恢复；backend快照仅提取backend/venv，cyber快照仅提取cyber/venv；禁止恢复cyber/private和worker.env覆盖新状态；执行旧依赖pip check|两个venv均回到原路径；不移动venv到另一路径运行|
|ROLLBACK-004|backend.tar.gz解到快照暂存目录，按部署前源码manifest恢复每个原源码文件；核验后逐个移除本次新增源码。若backend目录缺失先mkdir，再仅恢复源码及已核验venv，不整包覆盖.env/运行资料；symlink或未知目标则停止|旧源码校验一致，env/业务状态保持当前合法值|
|ROLLBACK-003|保留私有快照不删除；迁移/依赖与恢复记录写入报告；不得盲还原DB或var|锚点可追溯，无业务写入丢失|
|ROLLBACK-002|仅启动原来active的服务，先worker后backend；启动前确认无新冻结/运行计划交旧代码执行。若DEPLOY-007后产生任务需先由新版本排空/受控终止，无法证明安全则保持维护停止交人工|服务恢复且无旧计划误重放|
|ROLLBACK-001|保留包及manifest作审计；不覆盖现有目录，不清空运行数据|源码来源和hash可追溯|

以上属于tar锚点紧急止血。收尾需记录实际工作树版本、迁移保留状态、源码/依赖hash与服务状态；将来经用户授权提交/修正源头并走正常CI，不能伪称回滚后与远端HEAD一致。任何回滚命令失败立即停止，记录各步已恢复/未恢复/未知，标ROLLBACK_FAILED并交人工，不反复试删目录。

## 不可逆与人工边界

`[MANUAL_ROLLBACK_REQUIRED]`：删除0005诊断字段、恢复整库、丢弃任何已产生或清理的业务数据、处置无法排空的固定计划。默认均不执行。DB备份只用于人工选择的灾难恢复，不能用旧快照冲掉部署后合法写入。

## 部署后验证

|检查|方法|成功标准|
|---|---|---|
|存活与日志|systemctl is-active ocap-backend ocap-cyber-worker；journalctl只查看本次时间窗口并脱敏|active，无新增Traceback/导入失败|
|版本|两个venv的version/pip check、源码与两JSON hash、showmigrations|LangGraph1.2.25、同源码和定义、0005已应用|
|API可达|按既有接口POST /api/v1/admin/auth/login发送错误测试凭据|400/401，非5xx；不使用真实用户密码|
|外部入口|GET https://ai-freeark.xin/ocap/，现有Web/mini契约路径|200，现有资源未受影响|
|核心功能|本轮仅计划：授权后以唯一测试数据验证自介、固定CASE→LAW依赖、审计403/管理员元数据、取消及恢复；真实付费模型另需明确授权，否则不做|图engine/Skill版本/顺序可核查、无未审核delta或越权正文|
|回滚后|相同存活/日志/版本/只读入口检查；核对运行数据hash/计数差异|旧代码可用，合法新数据保留|

本轮未SSH、安装、运行迁移或部署验证，不能填写这些步骤SUCCESS。真实模型、微信真机、实体麦克风仍按测试报告MAN01-03人工边界处理。CR457维护MINOR保留，不改变本次离线验收结论。
