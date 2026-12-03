<file_header>
  <author_agent>pm-orchestrator</author_agent>
  <timestamp>2026-12-03T21:20:04+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>2.0.0</version>
  <input_files><file>phase_status.md</file><file>requirements/requirements_spec.md</file><file>requirements/user_stories.md</file><file>architecture/module_design.md</file><file>development/implementation_plan.md</file><file>development/code_review_report.md</file><file>testing/test_plan.md</file><file>testing/unit_test_report.md</file><file>testing/integration_test_report.md</file><file>testing/e2e_test_report.md</file><file>deployment/cicd_pipeline.md</file><file>deployment/deployment_plan.md</file></input_files>
  <phase>PHASE_01,PHASE_02,PHASE_03,PHASE_04,PHASE_05,PHASE_06,PHASE_07,PHASE_08,PHASE_09,PHASE_10,PHASE_11a,PHASE_11b</phase>
  <status>APPROVED</status>
</file_header>

# 审批手写签字交付报告

## 交付结果

**开发、提交推送及树莓派测试环境部署完成，保留人工验收条件，状态 DELIVERED_WITH_ISSUES。** Web 和微信小程序已接入负责人审批手写签字、本人签字保存复用及签字单据 PDF 下载/打印路径。新增 45 个自动用例全部通过，现有回归没有新增失败；保留原基线问题及设备/目标环境验收条件。功能提交 `974919e93595a026dda111af89b65336a7d01536` 已推送 `origin/main`；服务器部署于 2026-12-03 21:16:17 完成，微信渠道尚未发布。

模式 INCREMENTAL，画像版本 1.3.0。需求整理开始于 2026-12-03 11:57，用户于本日明确确认 Q1～Q6 全部推荐方案并授权开发，开发续跑开始于 12:48，本报告初版生成于 16:31，2.0.0 更新为本日实际部署结果（Asia/Shanghai）。主会话承担 PM，已读运行适配、共享协议、画像、通用经验及 PM 记忆，按串行阶段委派并亲自核验。

## 已实现行为与入口

- 全部指定负责人业务的通过、拒绝均须逐次确认签字；涵盖决议、报销、借款/备用金、结算、收入表及历史支出导入批次，保留现有多级、或签、会签和审批资格规则。
- Web 审批待办打开签字确认界面；小程序首页审批进入详情，在详情手写或复用后确认。空白、取消、未确认及提交失败不产生无签字成功审批。
- 两端个人资料中的“审批手写签字”可保存、替换或删除一份本人模板；两端共用，每次复用仍需本人确认。个人文字签名档保持独立。
- 各业务审批过程显示实际签字及对应人、步骤、动作、时间和轮次。首次签字固定本轮正文、明细及附件清单，模板更换、删除或撤回重提不改写旧签字单。
- 已有签字的审批中、已通过、已拒绝、已撤回单据均可下载 PDF。Web 有下载及打印入口，小程序可认证下载、打开文件菜单后保存和交由 PDF 工具打印。PDF 为服务端生成的 A4 图像型文件，文字不可选中复制；附件原件单独下载。
- 签字和带签字 PDF 仅向发起人、该实例审批人及有现有查看权限的管理员开放；公开正文不因此公开手写签字。管理员查看/下载使用独立认证，不获得代签权限。
- 旧已完成动作不补签，显示“历史记录未采集签字”；旧在办单据上线后的新审批动作执行必签规则。

## 阶段评审

| GROUP | 阶段 | 代理 | 状态与门控 | 重试/回流 |
|---|---|---|---|---|
| A | 01～02 需求与故事 | requirement-analyst | APPROVED / PASS | 用户确认后定向修订一次 |
| B | 03～04 架构与模块 | system-architect | APPROVED / PASS | 补录已核实的 uni 画布尺寸接口一次，无业务变更 |
| C | 05～06 实现与评审 | software-developer | APPROVED / PASS | 无产品缺陷回流 |
| D | 07～09 测试 | test-engineer | APPROVED / PASS_WITH_CONDITIONS | 用量中断后续跑一次；无产品 DEF |
| E1 | 10～11a CI 与部署计划 | devops-engineer | APPROVED / PASS_WITH_CONDITIONS | 无重试；承接人工/环境条件 |
| E2 | 11b 部署执行 | devops-engineer | 已完成受控测试部署；人工验收条件保持开放 | 用量中断后续跑；部署夹具与文件权限错误修复后重试，最终服务器检查通过 |

逐次时间、调用与具体评审证据见 phase_status.md；旧审计记录保留。

## 验证结果

以下计数来自真实执行，PM 已独立复跑对应最终代码。

| 检查 | 结果 | 判定 |
|---|---|---|
| 新增自动用例 | 45/45：后端 7 unit + 14 integration + 7 e2e；Web 10；小程序 7 | 全部通过，无新增跳过 |
| 后端全层 | 1328 = 1321 pass + 5 既有 fail/error + 2 既有 skip | 相对修改前基线零新增失败 |
| 后端 unit | 269 = 268 pass + 1 skip | PM 与测试代理结果一致 |
| 后端 integration | 968 = 962 pass + 1 failure + 4 error + 1 skip | 失败身份逐项同基线 |
| 后端 e2e + smoke | 91/91 | 最终用例修改后 PM 复跑通过 |
| Web 回归组合 | 728 = 724 pass + 4 既有 fail | 旧全量 718 的执行结果，替换已复跑的按钮组件定位断言结果，再加新专项 10；不是单次运行 728 |
| 小程序全量 | 171/171，25 个测试文件 | PM 独立通过 |
| 自动 critical path | 14/14 自动 E2E；7/7 Must 故事有实际用例 | 100%，不包括下列 4 项人工验证 |
| Web 与微信小程序构建 | 两端均 exit 0 | 冻结产品后由 PM 独立构建；D 仅改测试 |
| PDF 实际业务 QA | 长中文决议与 12 行收入单各 3 页，共 6 页 A4 | pypdf 解析、fitz 逐页渲染；PM 亲看所有页，正文末尾、全部明细、附件、签字及页码无缺字/截断/重叠 |
| 真实手写迁移 | 隔离 SQLite 内存库应用全部真实迁移，签字/模板/快照结构存在 | exit 0；approval 模型漂移检查无变化；本项为本地证据；目标 MySQL/Django 5.2 已另行实际验证，见部署记录 |
| CI 配置 | 原三 job 与所有测试保留，追加 CJK 字体、Django 5.2 检查和小程序构建 | PM PyYAML 解析与步骤检查通过，无失败掩盖；实际云端 CI 见下文 |
| 代码评审 | 40 项评分总计 353，平均 8.825/10；4 条 MINOR 已修复 | 无遗留 CRITICAL/MAJOR 产品问题；git diff --check 通过 |

PM 日志：backend/var/signature-pm-d-unit-all.log、signature-pm-d-integration-all.log、signature-pm-d-e2e-all.log、signature-pm-d-web.log、signature-pm-d-mini-all.log、signature-pm-web-full.json、signature-pm-web-build.log、signature-pm-mini-build.log、signature-pm-migrations.log。测试代理日志与具体 TC/AC 映射见四份 testing 文档。日志及虚构 PDF 样本位于忽略目录，不作为真实用户单据或发布制品提交。

## 既有问题与开放条件

| 项目 | 现状 | 后续处理 |
|---|---|---|
| 后端既有 1 个失败 | 历史需求原文比对的固定旧提交 git-show 返回 None | 原基线已存在，不修改无关需求或删除断言 |
| 后端既有 4 个错误 | CoverThumbnailTests 在 Windows 超长临时路径的 os.replace 出错 | 原基线已存在；不是签字路径错误 |
| Web 既有 4 个失败 | 登录邮箱 Tab、terminal-art、主题文本及路由计数断言 | 失败身份与原基线一致，不通过配置忽略 |
| MAN-SIG-01 | 微信真机手写、清空、窄屏、复用、拒绝与取消尚待设备验证 | 按 e2e_test_report.md 人工清单执行 |
| MAN-SIG-02 | 微信文件菜单保存与移动 PDF 工具交接尚待验证 | 同上 |
| MAN-SIG-03 | 浏览器弹窗及实际 A4 纸张打印尚待验证 | 同上；自动化和 PNG 不能代替纸张验收 |
| MAN-SIG-04 | 目标 MySQL 上真实并发模板/审批锁行为尚待验证 | 已授权并完成真实 MySQL 串行冒烟；真正并发锁行为仍待专项验证 |
| Django 与字体环境 | 本机 Django 5.1.15；云端及目标 Django 5.2/CJK 已实际验证 | 云端 Django 5.2.20；目标 Django 5.2.19、Pillow 12.3.0 与 Noto CJK 字体探针均实际通过 |
| 发布协调 | 旧小程序不带签字会被新后端拒绝 | 两端版本准备就绪后协调更新；不提供免签绕过过渡 |

人工 critical path 待验共 4 项；没有被标成 PASS。以上条件在 D/E1 门控与部署计划中保持开放，最终状态因此为 DELIVERED_WITH_ISSUES。

## 交付物与版本

| 目录/文件 | 版本/状态 |
|---|---|
| requirements/requirements_spec.md、user_stories.md | 1.0.0 APPROVED |
| architecture/architecture_design.md、tech_stack.md | 1.0.0 APPROVED |
| architecture/module_design.md | 2.0.0 APPROVED |
| development/implementation_plan.md、code_review_report.md | 1.0.0 APPROVED |
| testing/test_plan.md、unit_test_report.md、integration_test_report.md、e2e_test_report.md | 1.0.0 APPROVED |
| deployment/cicd_pipeline.md、deployment_plan.md | 1.0.0 APPROVED |
| phase_status.md | 唯一阶段状态与审计来源 |
| 产品、测试及 CI | 功能提交 974919e 共 70 个文件（含文档/记忆），已推送 origin/main；部署报告另行提交 |

完整实现位置见 implementation_plan.md 的 30 条 AC 追溯及文件清单；测试变更限于新增专项与必要旧审批调用/按钮断言适配，未修改其他批次的批准需求。

## 部署与回滚

E1 方案已完成，沿用画像现有树莓派测试环境的单实例就地更新，共 5 个 DEPLOY 与 5 个对应 ROLLBACK。新增 approval/0004_approval_signatures.py 是手写增量迁移。代码/静态快照保护 .env、venv、var、附件及数据库；回滚保留新增签字/模板/正文快照结构和数据，不逆迁移删除签字。MySQL 部分 DDL 失败或灾难数据库恢复须人工决策，旧库恢复会丢失备份后的业务数据，不属于自动无损回滚。

用户明确授权“提交。推送，部署”，并在中断后要求继续。E2 已在现有树莓派测试环境完成，正式入口为 https://ai-freeark.xin/ocap/ 。最后运行锚点 `20261203211554`，完成时间 2026-12-03 21:16:17；脚本结果 `DEPLOYED_WITH_ISSUES` 保留前述人工条件，不表示服务器自动检查失败。没有生产环境或微信渠道发布。

- 目标 MySQL 已实际应用 `approval.0004_approval_signatures`；Django 5.2.19、Pillow 12.3.0，最小安装 `fonts-noto-cjk` 后中文字体探针通过。
- 真实 Bearer/路由/ORM 的 24 项虚构业务冒烟全部通过，包括必签、模板版本、替换/删除后旧签不变、拒绝及重复审批、越权保护、中文 PDF 和收入 12 行明细；所有虚构业务 DML 在事务结束时回滚并验证清除。此结果不冒充真正并发测试。
- 后端增量 17 个文件与归档 SHA-256、完整 Web 110 个构建文件 SHA-256 一致。Windows git archive 将源码换行为 CRLF；17 个文件逐一归一化后与提交 974919e 完全一致。保留目标 5 个既有产品文件差异和其他既有文件，因此不声称目标后端全树精确等于 Git HEAD。
- PM 独立复核上述 17/110 文件、0004、后端 active、timer active/enabled、内网与公网入口 200 及首页构建 hash，Freeark 原入口 200。nginx worker 对全部 110 个 Web 文件有读取权限；`.env`、SQLite 文件和目标自有文件 hash 保持不变。
- 初次启动脚本 CRLF 在任何变更前失败；首次迁移后冒烟夹具重复关闭 PDF 响应导致事务连接关闭，已自动恢复旧应用；随后静态解包 umask 过严导致 403，再次自动恢复。修正独立冒烟进程信号处理及发布/回滚权限后最终成功，均未改业务产品代码。新增 schema 和签字数据保护规则始终保留。
- 最终私有代码/Web快照 `backend-20261203211554.tar.gz`、`web-20261203211554.tar.gz`，静默期数据库备份 `database-quiesced-20261203211554.sql`。已核验备份存在、完整标记及权限；未进行恢复演练。详细验证、备份 hash、耗时和回滚记录见 `deployment/deployment_report.md`。

实际 GitHub CI [47070845445](https://github.com/yangyang198354-haha/ocap/actions/runs/47070845445)：后端 1328 测试通过（skip 1）、Django 5.2.20/CJK 探针通过；小程序 171 测试与构建通过。Web 仍为原基线 4 个登录/主题断言失败，整体 CI 为失败，未隐瞒或绕过。服务器安装完成后，微信真机/文件菜单、纸张打印及 MySQL 真并发仍按原验收清单开放；旧小程序必须配套更新以提交必需签字。

## 知识记录与安全

kb-curator 已完成本次范围的知识蒸馏，报告为 project_workspace/_kb_distillation/distill_20261203_approval_signature.md。三条项目经验已写入并回读开发、测试、运维代理记忆：首签正文快照、使用原始请求验证必签负例、平铺小程序源码的真实构建校验；置信度各 0.6，没有重复计算同次交付的佐证。原记忆与历史待应用补丁保留，本次无通用候选、无待应用补丁；运行结果已写回阶段记录。

此前开发阶段均返回空 kb_proposals；E2 新增一条权限经验已由 hook_runtime 手动校验脱敏并去重入箱。追加知识蒸馏报告 `_kb_distillation/distill_20261203_approval_signature_deploy.md` 已完成，M-DE-055（conf 0.6）写入运维项目记忆并回读，旧记忆保留；无通用候选、无本次待应用补丁。未声称 hook 自动触发/信任或记忆自动化已经生效。知识核验遇到固定测试口令，仅记录类型和测试工厂位置，未复制值。没有记录真实凭据或真实签字，未调用真实微信/短信/邮件服务，知识蒸馏阶段未执行部署或远程写入；后续 E2 的用户授权与结果见上文。
