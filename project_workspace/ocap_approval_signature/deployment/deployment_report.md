<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-12-03T21:18:32.1199669+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>1.0.0</version>
  <input_files><file>deployment/deployment_plan.md</file><file>deployment/cicd_pipeline.md</file><file>phase_status.md</file></input_files>
  <phase>PHASE_11b</phase>
  <status>APPROVED</status>
</file_header>

## 摘要

目标：画像P7 **测试**（树莓派）。沿用tar/scp/原目录解包/手写迁移/systemd的单实例就地更新。服务器安装与实际功能验证完成，后端、Web和既有timer正常。最终状态：**DEPLOYED_WITH_ISSUES**；仅因MAN-SIG01～04及微信渠道/实际打印仍未完成，保留原计划条件；不存在尚未解决的服务器验证失败。PM已明确接受此受控测试安装和待验范围，不代表微信正式发布或生产放行。

最终执行：2026-12-03T21:15:57+08:00～21:16:17+08:00，5个DEPLOY全部完成、失败0、跳过0；后端暂停21:15:59～21:16:07（8秒），timer短暂停后21:16:17恢复原active/enabled。此前有一次启动格式失败和两次自动代码/静态回滚，详见回滚记录，未掩盖为一次成功。

来源为已推送提交 `974919e93595a026dda111af89b65336a7d01536` 的 **17路径backend feature delta**，保留目标既有自有差异；不是目标整棵后端树等同HEAD。Web是同一次完整构建定义的110文件，按hash补传68个不同/新增文件，保留旧未引用资产。Windows git archive将源码归档为CRLF；实际17文件原始SHA匹配归档，逐一CRLF→LF后字节完全等于固定HEAD blob，无语义差异。PM另已独立复核。

## 授权核对

| 检查 | 实际依据与结果 |
|---|---|
| 用户当前授权 | 用户“提交。 推送， 部署”，随后“继续”；主会话PM登记DEPLOY-AUTH-001及续跑DEPLOY_AUTH |
| 本次invocation | `ocap-signature-GROUP_E2-002` special_instructions明确 `PRODUCTION_DEPLOY_CONFIRM=true`、目标环境名=测试；该历史字面标志仅用于需确认的树莓派测试环境，无生产环境 |
| 环境一致 | invocation“测试”=计划目标测试=画像P7测试 |
| 计划版本 | deployment_plan **1.0.0 APPROVED**；phase_status登记同版本；GROUP_E1 APPROVED/PASS_WITH_CONDITIONS |
| 常规实施授权 | PM明确允许最小字体安装、临时停止既有timer并恢复原状态、17路径后端/Web增量、真实MySQL回滚事务冒烟；未授权也未执行mini渠道发布 |
| 源码控制 | commit/push已由PM执行；本agent未commit/push，保留PM现有文档改动 |
| SSH | 已信任ED25519指纹与画像一致；初始外网57279，续跑内网192.168.31.51:22并用同一已信任HostKeyAlias；始终StrictHostKeyChecking=yes，无跳过校验 |

## 制品、锚点与预检

本地证据根 `output/ocap-approval-signature-release/`（ignored）：`manifest.json`、`execution.jsonl`、`archive-head-compare.json`、`web-full-hashes.json`及各步骤日志。后端包35,272B，SHA256 `4dbfb8547e3fb599963bd1364f6e9a5445377c65d0991e900e820dcffc458c78`；Web增量包8,005,045B，SHA256 `2caf121d2cbf61160fb24965162781e95b1a1e21645e4914f9067d135c9d8981`，PM上传后和脚本执行前均独立匹配。Web真实重构建命令：`VITE_API_BASE=/ocap/api/v1 npm.cmd --prefix frontend run build -- --base=/ocap/`，19.82秒exit0，见`web-build.log`。

16:58首次预检：Django5.2.19、Pillow存在；/home可用9.7GB、/tmp1.1GB、MemAvailable1385MB；后端active、timer每分钟且当时service inactive；历史迁移到approval0003全部已应用，Freeark200。18个父版本文件差异与17路径发布无交集，其中5个产品路径（accounts services/urls/views、core audit、integrations email）明确保护。实际附件位于`backend/var/attachments`，不扫描/改写业务内容。所有发布包排除.env/venv/var/附件/db.sqlite3。

17:01初始锚点TS=`20261203170149`：代码618,640B、Web26,667,329B、DB2,164,711B，目标snapshots中均0600。mysqldump exit0、有CREATE TABLE和完成标记；代码/Web tar可列出，hash登记于`backup.log`。未执行数据库恢复演练，未宣称已验证恢复；PM明确接受增量schema兼容回滚保留库的受控安装。

字体准备17:02:55开始34.22秒exit0：先apt模拟，仅新增`fonts-noto-cjk 1:20240730+repack1-1`，无系统升级/删除；Pillow12.3.0中文glyph探针成功，路径`/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc`。未改.env、venv、nginx配置或timer unit/enable状态。该必要运行前提保留在最终环境；若未来撤销须先保证无字体使用方，再单独执行已登记包的卸载，不在本次成功部署后移除。

最终刷新锚点RUN=`20261203211554`，位于`/home/yangyang/ocap/snapshots/`：

| 文件 | SHA256/验证 |
|---|---|
| backend-20261203211554.tar.gz | `3b914666b05da6a4bc47bf1523f3fb9cc0d6cd1e1cbf9eba4c37a6aa400f7182`；排除本地状态 |
| web-20261203211554.tar.gz | `b6d447993edba772d093d7b61fdedaf43659ed870253a51a635dd3623300df12`；完整当前静态快照 |
| database-quiesced-20261203211554.sql | 2,166,201B；`5d7c783fb4babb71a8f0ec292e5afa9ff8fa9aeb32c0b7b5574399f516f90760`；停服务后新建，未覆盖旧库快照 |

数据库备份只在目标私有文件中，从Django配置读取凭据传给mysqldump子进程，未在argv/报告/输出暴露。所有备份0600，执行WORK及QA目录0700，虚构PDF0600。最终预检/home9.5GB、/tmp1.1GB、可用内存1375MB，满足实际包/备份/PDF需求。

## 分步执行

通过已审阅`unified.sh`在目标独立会话执行，ERR/HUP/TERM保护，launcher额外捕获trap初始化前失败；远端完整命令/输出保存在 `snapshots/signature-release-20261203211554/deploy.sh`、`execution.log`。本地完整输出为`final-detail.log`。表中时间均+08:00；最终步骤命令摘要如下（凭据值均不输出）。

| DEPLOY | 实际命令/操作 | 开始 | 耗时 | 结果 | 输出尾部 |
|---|---|---|---|---|---|
| 001刷新锚点 | `tar --exclude=… -czf snapshots/backend-RUN.tar.gz -C ROOT backend`；Web tar；`tar tzf`、`sha256sum`；记录timer状态 | 21:15:57 | 2秒 | PASS | 两份新tar可读且hash登记，未触碰运行状态 |
| 002发布代码 | stop timer、等既有service inactive、stop backend；私有quiesced mysqldump；`(umask 022; tar xzf /tmp/ocap_backend.tar.gz -C backend)`；`manage.py check`/字体/迁移plan | 21:15:59 | 7秒 | PASS | `System check identified no issues`；产品CJK路径正确；`APPROVAL0004_ALREADY_APPLIED_SCHEMA_COMPLETE_ZERO_PENDING` |
| 003迁移 | 加载既有.env；`venv/bin/python manage.py migrate --noinput`；`showmigrations approval`；真实列/表introspection | 21:16:06 | 1秒 | PASS | `No migrations to apply`；`[X] 0004_approval_signatures`；0004首次已在21:10:00～18成功应用，重试不重复DDL |
| 004启动服务 | `sudo systemctl start ocap-backend`；`systemctl is-active` | 21:16:07 | <1秒 | PASS | `active`，记录BACKEND_STARTED |
| 005发布Web | `(umask 022; tar xzf /tmp/frontend_delta.tar.gz --exclude=index.html -C web/ocap)`；最后解包index，不清目录 | 21:16:07 | <1秒 | PASS | index存在；全部110文件后续hash一致 |

脚本执行前二次17路径基线及两包hash通过；新增路径只接受已知归档hash。最终保留新增迁移、签字/模板表；无旧数据回填，无reverse0004，无数据库恢复/删除操作。

## 验证结果

| 检查项 | 实际结果/证据 | 通过 |
|---|---|---|
| 声明版本与迁移 | 目标Django5.2.19；0004 applied，模板表及signature/signed_actor_label/document_snapshot列存在，零pending | PASS |
| 来源/完整静态 | 17后端归档SHA、完整Web110文件SHA全部一致；17文件LF归一化与固定HEAD完全一致 | PASS |
| 本地状态 | .env/db.sqlite3前后hash一致；5个目标自有产品差异hash一致；venv/var/附件不在覆盖范围，无写入操作 | PASS |
| nginx权限 | nginx实际worker身份读取全部110文件成功；webroot/assets0775、index0644；备份0600、WORK/QA0700/PDF0600 | PASS |
| 签字/模板/旧记录 | 24项真实Bearer/API路由/MySQL ORM：无签400且无动作、本人模板保存/过期409/替换删除、会签与业务回调、历史签字不变、外人403、旧在办新操作必签、拒绝及重复409、12行收入PDF | PASS |
| 冒烟数据回收 | 外层atomic强制rollback；虚构用户、流程和决议按唯一标记查询均不存在，无真实审批/签字内容输出；未在目标运行test runner/flush | PASS |
| CJK真实PDF | 目标Pillow12.3.0/CJK产品探针；决议1,549,071B、收入906,513B；认证PDF200、私有缓存头，真实PDF起止标记正确 | PASS |
| PDF解析/视觉 | 仅下载上述虚构PDF；本机既有pypdf各解析3页，共6页全部595.44×842.04pt A4；fitz渲染后逐页查看，中文/正文END标记、明细1～12及末行、签字和页码无缺字/裁切/重叠。见target-pdf-parse.json及target-qa/ | PASS |
| 内外入口/资产/SPA | 目标`http://127.0.0.1:8090/ocap/`及`https://ai-freeark.xin/ocap/`，index字节hash及其2个直接JS/CSS引用各匹配；`/ocap/admin/login`200；PM另独立内网入口200 | PASS |
| API真实存活 | 127.0.0.1:9000密码登录接口使用唯一虚构identifier/明确无效凭据，返回400 | PASS |
| 服务/日志/共存 | backend active、timer active/enabled；部署窗口后端新增ERROR/Traceback/OOM/ModuleNotFoundError行数0；原80/8000/8080/8090/9000监听保持；Freeark内外200 | PASS |
| timer恢复 | 记录原active/enabled，暂停时service inactive；成功后21:16:17恢复原active/enabled，不改unit/enable配置 | PASS |
| 云端CI（PM取证） | run47070845445：backend Django5.2.20/LinuxCJK/1328tests OK(skip1)，mini171pass+build成功；Web恰好4旧baseline失败，新增签字成功 | baseline无新增失败，整体CI仍failure |
| MAN-SIG01/02/03 | 微信真机手写、文件菜单保存、真实浏览器/纸张打印，当前未执行 | NOT_TESTABLE/PENDING |
| MAN-SIG04 | 本次验证了真实MySQL单连接事务/冲突错误和原子性；没有并发连接竞争实验 | PENDING，不以24项替代并发 |
| 微信渠道 | 未上传/发布小程序，appid/合法download域名及两端版本协调仍待独立渠道验收 | PENDING |

PM独立postcheck已通过（`output/ocap-approval-signature-release/pm-postcheck.log`）：17归档+110Webhash、0004、服务/timer、内网/公网indexhash与Freeark200；source换行差异亦独立确认。

## 回滚记录

| 执行/问题 | 实际恢复命令与结果 | 当前结论 |
|---|---|---|
| run20261203210745启动格式失败 | 21:08:59启动后因base64载荷保留CRLF导致`set pipefail`解析失败，尚未执行任何目标变更；标记`DEPLOYMENT_FAILED_BEFORE_ANY_MUTATION_CRLF`。后续载荷UTF8/LF归一化、bash-n及launcher最终状态保护 | 已修复，不伪称产品步骤成功 |
| run20261203210947，21:10:22回滚 | 首次0004应用成功；smoke13项及第一份PDF成功，脚本额外close触发APIClient request_finished/close_old_connections，在外层atomic内关闭连接，后续fixture报TransactionManagementError。依次stop backend、恢复旧Web及旧后端已修改路径、start backend、恢复timer；无reverse/DBrestore | 夹具生命周期问题已修：去重复close，仅独立smoke进程disconnect两个连接关闭信号并finally恢复；全部24项后续通过 |
| run20261203211222，21:13:08回滚 | 24项smoke通过，但HTTP403。根因是本agent脚本全局umask077令普通tar发布/回滚把目录变0700、文件0600，nginx不可读；同一保护恢复旧代码/静态并恢复timer，随后只读定位权限 | 属部署脚本错误，不归因nginx配置或代理 |
| 权限纠正21:15:13 | `tar xzpf snapshots/web-20261203170149.tar.gz -C ROOT`恢复原始目录/文件权限，内外旧入口均200。发布改局部umask022，回滚改tar -xzpf精确保留快照权限，备份仍077 | 已恢复并最终真实worker读110文件验证通过 |
| 最终run20261203211554 | 全部部署/服务器验证通过，无最终回滚；前两轮0004始终保留 | 当前运行新签字版本 |

回滚只恢复修改前已存在的功能源码，新增且未被旧代码引用的模块/0004文件保留，不抹掉目标其他本地差异；Web保留未引用hash资产。未改变数据库签字结构/已有数据，未改Freeark、nginx或timer定义。备份包含敏感业务数据但仅保留在目标私有目录，不下载进聊天或仓库。

## 当前系统状态与遗留问题

服务器当前运行本次签字功能增量与完整新Web，服务和入口正常。DEPLOYED_WITH_ISSUES对应PARTIAL_SUCCESS，仅保留已知人工/渠道/并发验收条件；PM已授权并接受受控测试安装，不需要为本次已通过的服务器安装再次要求部署确认。后续是否正式开放审批/发布mini须完成版本协调与人工验收，旧mini无签字请求会被后端拒绝，不提供免签旁路。

保留原始与本轮私有快照；数据库恢复演练未执行。此次虚构transaction rollback会留下MySQL自增编号间隙，业务fixture行未保留，不将编号间隙当业务数据丢失。字体包是最终必要运行前提，未变更其他依赖。云端整体CI仍因4项历史Web测试失败，不能称全绿。

最终报告不含真实用户签字、身份信息、令牌或数据库口令。本agent仅新增此部署报告及ignored output辅助脚本/日志/制品，未修改产品或其他阶段文档、未提交推送；后续报告提交由PM执行。
