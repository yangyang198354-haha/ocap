<file_header>
  <author_agent>software-developer</author_agent>
  <timestamp>2026-12-03T13:22:44+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>1.0.0</version>
  <input_files><file>architecture/module_design.md</file><file>requirements/user_stories.md</file><file>development/implementation_plan.md</file></input_files>
  <phase>PHASE_06</phase>
  <status>APPROVED</status>
</file_header>

## 摘要

八个MOD全部完成，30/30 AC均在implementation_plan逐条追溯。产品与既有测试共42文件：`git diff --numstat`为29个已跟踪文件，322行新增/80行删除；13个新代码文件共811行（该命令不列未跟踪文件，因此另以git ls-files --others计入）。本增量文档不计入产品文件数。没有新增测试文件，没有改套件、部署/CI配置或已有批准需求。

五维整体平均8.8/10（各模块40项评分合计353/40=8.825，保留一位小数）。CRITICAL 0；MAJOR 0；MINOR 4，均已修复。客户端构建与现有测试真实执行，未把静态阅读当测试。

## 文件 → MOD/IFC 映射

| 文件组 | MOD / IFC |
|---|---|
| approval/models.py、apps.py、0004_approval_signatures.py | SIG-01；IFC01～06 |
| approval/signatures.py | SIG-02；IFC01～05 |
| approval/documents.py | SIG-08；IFC05/07 |
| approval/services.py、views.py、urls.py | SIG-03；IFC02～07 |
| approval/pdf.py、config/settings.py | SIG-04；IFC07 |
| Web SignaturePad/SignatureManager/ApprovalSignature/ApprovalTimeline/Tasks/MeProfile、shared/api/http/approvalPdf | SIG-05；IFC08/09及HTTP02～07 |
| 小程序三签字组件、utils/api/http/approvalPdf、approvals/detail、首页及个人资料面板 | SIG-06；IFC10/11及HTTP02～07 |
| Web Claims/Income/HistoricalExpenses/AdminFinance、claims/views；小程序claims/index和resolutions/detail | SIG-07；IFC06/07入口 |
| miniprogram/scripts/uni.cjs、package.json | 本地构建入口修复，非部署 |
| tests/support、旧smoke、两份Web审批旅程、小程序pages.spec | PM授权最小既有测试契约适配 |

## 自验证结果

日志存入gitignore的backend/var；其中仅测试虚构数据，无真实业务服务/数据库访问。

| 命令 / 检查 | 真实结果 | 证据 |
|---|---|---|
| `python -m compileall -q backend`（仓库根） | 退出0 | 无编译错误 |
| `python manage.py check --settings=config.test_settings`（backend） | 退出0 | System check identified no issues (0 silenced) |
| 测试设置下启用真实迁移模块后 `call_command('makemigrations','approval',check=True,dry_run=True)` | 退出0 | No changes detected in app 'approval'；无生成/写入迁移文件 |
| `python manage.py test tests.integration.test_approval_flow_steps tests.integration.test_approval_history tests.integration.test_approval_resolution_api tests.integration.test_approval_finality --settings=config.test_settings --verbosity 0` | 51/51，OK，2.453s | signature-related.log |
| `python manage.py test --settings=config.test_settings --verbosity 0`，PYTHONUTF8=1/PYTHONIOENCODING=utf-8/默认TEMP | 1300，fail3/error4/skip2，113.454s | signature-full-tests.log；1fail+4error为PM既有基线，新增2fail为旧smoke原始APIClient未补签，随后已修复并定向复跑 |
| `python manage.py test tests.smoke.test_flows_smoke --settings=config.test_settings --verbosity 0`（修复上述旧调用后） | 6/6，OK，1.339s | signature-smoke.log；PM安排独立最终全量复跑 |
| `npm.cmd run build -- --base=/ocap/`（frontend） | 退出0，built in 23.00s | signature-web-build.log；既有chunk大于500k提示 |
| `npm.cmd test -- tests/approval_steps_ui.spec.js tests/approval_history_ui.spec.js tests/approval_history_e2e.spec.js tests/approval_finality.spec.js tests/api.spec.js tests/historical_expenses.spec.js tests/multi_account_ux.spec.js --reporter=dot` | 7文件/48用例全通过，79.22s | signature-web-tests.log；jsdom无原生canvas警告不等于真机绘图验证 |
| `npm.cmd run build:mp-weixin`（miniprogram） | 退出0，DONE Build complete | signature-mini-build.log；先修基线src/manifest路径，随后sandbox mkdir EPERM经同一授权本地构建提权重跑通过；未部署 |
| `npm.cmd test -- --reporter=dot`（miniprogram，颜色扫描修复后） | 24文件/164用例全通过，38.59s | signature-mini-tests.log |
| 直接调用产品PDF渲染、pypdf解析及fitz渲染 | 实际2页，A4 595.44×842.04 pt，1,074,804 bytes | signature-pdf-check.pdf及-1.png/-2.png；开发者已查看最后页，PM已亲看两页中文/长文/签字/页码无裁切 |
| 原始APIClient、独立内存库端点断言（不经support.api自动补签） | 全部断言通过 | 无签字返回SIGNATURE_REQUIRED；PUT本人模板→逐次确认复用审批→DELETE模板→历史签字相同→GET实际PDF为%PDF→外人GET时间线/PDF均403 |
| `git diff --check` | 退出0 | 无空白错误 |

PM于定稿前独立复核并下发实测：后端最终全量1300与基线相同，为1fail/4error/2skip，零新增失败；Web相关48通过、小程序164通过，两端构建均退出0。证据为backend/var/signature-pm-*.log（由PM执行，开发者未把该复跑冒称自己的执行）。PM另启动Web718既有全量JSON回归，交D阶段复用；本报告不预报其尚未完成的结果。

初次小程序测试163通过/1失败为新canvas的固定黑白颜色十六进制触发既有扫描，改为等价black/white后164全通过。旧smoke两个新增失败已定向修复，未隐藏或跳过。原始APIClient断言初次因独立命令未配置testserver的ALLOWED_HOSTS而400，局部测试设置修正后全部断言通过；未改产品ALLOWED_HOSTS。

PM原始基线：后端1300用例为1fail（旧requirements_numbering原文对比git-show返回None）+4error（CoverThumbnailTests Windows超长TEMP路径os.replace）+2skip；Web718为714pass/4fail，涉及旧login/layout/theme断言。本轮不修改这些无关缺陷；Web全量由PM/D阶段独立回归。

## 按模块评审

以下每项0～10分，按40项等权统计。

| 模块 | Correctness | Security | Performance | Maintainability | Testability | 说明 |
|---|---|---|---|---|---|---|
| MOD-SIG-01 | 9 | 9 | 9 | 9 | 9 | nullable旧记录、独立模板、一对一及账号合并登记 |
| MOD-SIG-02 | 9 | 9 | 9 | 9 | 9 | 严格类型/有限坐标/资源与空白限制、版本锁 |
| MOD-SIG-03 | 9 | 9 | 8 | 8 | 9 | 签字/模板/步骤/回调同事务，保留原资格和规则 |
| MOD-SIG-04 | 9 | 9 | 8 | 8 | 9 | 受限数据、逐页内存、中文字体失败明确；栅格PDF权衡已批准 |
| MOD-SIG-05 | 9 | 9 | 9 | 8 | 9 | Pointer Events、本人逐次确认、Blob鉴权、打印退路 |
| MOD-SIG-06 | 9 | 9 | 9 | 8 | 9 | 组件测量/画布、HTTP200后打开文件；真机待人工 |
| MOD-SIG-07 | 9 | 9 | 9 | 9 | 9 | 真实实例ID入口，普通/管理员认证分离 |
| MOD-SIG-08 | 9 | 9 | 8 | 9 | 9 | 各主体完整明细、首签正文固定；大单仍需压力覆盖 |

### CR 问题表

| CR | 级别 | 位置 | 描述及修复 | 状态 |
|---|---|---|---|---|
| CR-001 | MINOR | miniprogram/components/SignaturePad.vue:20 | 固定黑白笔色十六进制触发既有风格扫描；改为等价颜色名，复跑全通过 | FIXED |
| CR-002 | MINOR | miniprogram/components/ApprovalSignature.vue:15 | 切换模式时DOM重建可能隐藏保留的saveForLater；显式checked双向对齐 | FIXED |
| CR-003 | MINOR | backend/tests/smoke/test_flows_smoke.py:124、168 | 旧原始APIClient绕过共有夹具造成新必签契约失败；补真实当前步及签字，6用例复跑OK | FIXED |
| CR-004 | MINOR | backend/apps/approval/views.py:319、349、358 | JSON数组等非对象输入应明确400；新增对象校验，不产生属性异常500 | FIXED |

## 未解决的 CRITICAL

无。无MISSING/PARTIAL AC，无产品免签开关，无隐藏的旧调用旁路。

## 遗留 MAJOR

无代码MAJOR。以下为验证/环境限制，不能声称已验收：微信真机触摸和文件菜单、浏览器打印对话框及纸质打印、MySQL并发锁；Django本机5.1.15低于声明5.2；测试机Linux中文字体须部署预检。新的专项测试由D阶段负责。

## 缺陷修复

当前为首次实现，无D阶段DEF回流。PM复核意见已落实：旧实例标题优先首签快照，PDF说明快照与当前审批状态的区别，checkbox视觉状态同步，管理员可达入口及正确token。

## 现有测试调整

| 文件 | 最小调整及原因 |
|---|---|
| backend/tests/support.py | 共有旧审批旅程在缺少signature_confirmed键时补有效笔画和当前步；这是有效业务输入夹具，不改变产品必签逻辑。新负例显式false或使用原始APIClient，D已可直接验证无签字请求。 |
| backend/tests/smoke/test_flows_smoke.py | 旧两处原始APIClient补有效笔画、本人确认及实际task.step_order，保留原业务断言和用例数量。 |
| frontend/tests/approval_steps_ui.spec.js | 增加本人模板读取、真实实例上下文桩及复用确认操作，断言新增签字字段。 |
| frontend/tests/approval_history_e2e.spec.js | 同一既有完整审批旅程增加模板读取/确认，当前步骤随实际已处理状态变化，原历史列表/时间线断言保留。 |
| miniprogram/tests/pages.spec.js | 首页同意按批准设计导航详情签字，改断言为navigateTo且无直接审批POST。 |

没有新建功能测试、没有改无关失败断言，未减少既有测试数。
