<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-03T16:18:26+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>1.0.0</version>
  <input_files><file>requirements/user_stories.md</file><file>architecture/module_design.md</file><file>development/implementation_plan.md</file><file>development/code_review_report.md</file></input_files>
  <phase>PHASE_07,PHASE_08,PHASE_09</phase>
  <status>APPROVED</status>
</file_header>

## 测试策略

按 unit → integration → e2e 串行执行新增签字测试。使用 config.test_settings 的内存 SQLite、真实 Bearer 认证、Pillow 与已有两端 vitest；不连接外部服务，不安装包，不改产品。判定为 baseline 零新增失败，全部新增测试须通过。PM已有后端1300基线为1旧文档失败、4 Windows路径错误、2跳过；小程序164全通过；Web718中714通过、4旧登录/主题失败。冻结产品后的Web全量由PM运行，结果到达后明确标来源，不重复启动。

先映射既有 tests.integration.test_approval_flow_steps / test_approval_history / test_approval_finality 和前端 approval_steps_ui / approval_history_e2e、mini pages：已有步骤规则和基本确认旅程。新增仅补签字校验、模板版本/事务、历史快照、PDF完整性与下载、两端绘画/取消/失败等缺口。原始无签负例用 client_for().post，避免support.api的旧旅程补签。

## AC 映射（执行前计划留档）

| AC | 用例 ID 范围 | 层 | 现有/新写 | 位置 | 前置、动作、预期 |
|---|---|---|---|---|---|
| AC-382-01～06 | TC-UNIT-7001～7007、TC-INT-7101、TC-E2E-7201；WEB/MP-SIG | unit/int/e2e | 新写 | tests/**/test_approval_signature*；两端approval_signature.spec.js | 有权当前步；真实手写/空白/取消/失败；仅成功明确确认后生效 |
| AC-383-01～04 | TC-INT-7102、7106；TC-E2E-7202 | int/e2e | 新写 | 后端签字专项 | 多步已有签字；本人/外人/管理员查看；完整展示或403，公开正文无签字 |
| AC-384-01～05 | TC-INT-7103～7105；TC-E2E-7203 | int/e2e | 新写 | 后端及两端签字专项 | 保存/冲突/复用/删除；仅本人模板；历史字迹不变 |
| AC-385-01～05 | TC-INT-7107～7109；TC-E2E-7204 | int/e2e | 既有+新写 | test_approval_flow_steps及签字专项 | ANY/ALL/多级同人/拒绝；逐次签字，旧步骤请求不能跨级 |
| AC-386-01～05 | TC-INT-7110～7114；TC-E2E-7205 | int/e2e | 新写 | 后端PDF投影与真实端点、两端下载专项 | 六业务形态、四状态、长文附件、越权与失败；完整可读PDF或明确错误 |
| AC-387-01～03 | TC-E2E-7206；WEB/MP-SIG文件测试 | e2e | 新写+manual | PDF实际渲染、两端下载/打印函数 | A4多页与签字块；打开打印路径；纸张/微信文件菜单manual |
| AC-388-01～02 | TC-E2E-7207 | e2e | 新写 | 后端历史过渡旅程 | 旧动作保留未采集，新在办动作必签，不倒填 |

## 测试数据需求

全为内存库虚构账户、当前有效席位、真实业务主体和附件元数据。笔画固定逻辑600×240，非零线段；模板UUID由产品生成。PDF业务夹具保存到backend/var（忽略目录），已有pypdf/fitz用于解析与渲染，不作为产品依赖。

## 不可测项

| 对应范围 | 原因 |
|---|---|
| AC-382-02 真机触摸；AC-387-01/03 微信文件菜单及真实打印 | 当前无微信真机/打印机，自动化只证明组件事件、认证文件路径和PDF |
| 模板并发的 MySQL 行锁、Django5.2环境、Linux字体 | 本机SQLite/Django5.1.15/Windows，仅能测版本冲突及事务回滚；部署前环境核对 |

## 最终执行与冻结

测试于2026-12-03 16:17:15+08:00冻结，报告时间为16:18:26+08:00。最终新增45个自动用例：后端7 unit +14 integration +7 e2e，Web10，小程序7。常规测试仅依赖既有产品/测试依赖；pypdf和fitz仅独立本地QA使用，不进入普通测试导入或产品requirements。

新自动用例全部通过。后端分层全量269/968/91中只有基线同身份的1文档失败、4 Windows路径错误、2skip。小程序全量171通过。Web以PM完整旧718结果结合本轮button_system5定向修复和新增10执行结果组合：728=724pass+4旧fail，**不是单次运行728**。

## 最终逐条 AC 映射

下表中的文件缩写：BU=`backend/tests/unit/test_approval_signature.py`，BI=`backend/tests/integration/test_approval_signature.py`，BE=`backend/tests/e2e/test_approval_signature_journeys.py`，W=`frontend/tests/approval_signature.spec.js`，M=`miniprogram/tests/approval_signature.spec.js`。全部用例的前置为测试内存数据库/虚构认证人或真实挂载的Vue组件，源码中测试名/docstring标明AC；后端均有层级tag且位于对应分层目录，两端按describe层级标记。

| AC | 已执行用例 | 级别/位置 | 动作与明确预期 |
|---|---|---|---|
| AC-382-01 | TC-E2E-7201、7302 | e2e BE/W | 真实发起/打开确认；缺签不提交，签字确认后成功 |
| AC-382-02 | TC-UNIT-7401、TC-E2E-7402 | unit/e2e M | 触点归一化与小程序确认；payload带当前步与本人确认 |
| AC-382-03 | TC-UNIT-7002～7004、TC-INT-7101、TC-E2E-7302/7402 | unit/int/e2e BU/BI/W/M | 空白/畸形/未确认均拒绝，动作和快照不产生 |
| AC-382-04 | TC-UNIT-7001、7301、7401 | unit BU/W/M | 规范化副本、绘画与清空；清空输出null、禁用不能画 |
| AC-382-05 | TC-E2E-7302、7402 | e2e W/M | 点击取消只发取消事件，不发审批POST |
| AC-382-06 | TC-INT-7106、TC-E2E-7304/7305/7404 | int/e2e BI/W/M | 回调失败全回滚；前端保留字迹与意见；结果不明刷新、不重发 |
| AC-383-01 | TC-E2E-7202、TC-INT-7311 | e2e/int BE/W | 多人字迹完整且对应动作；旧新并存展示 |
| AC-383-02 | TC-UNIT-7005、TC-E2E-7202 | unit/e2e BU/BE | 实际PNG有黑色笔迹；两个独立认证客户端读相同持久动作 |
| AC-383-03 | TC-INT-7102、TC-E2E-7202 | int/e2e BI/BE | 外人时间线403，无签字内容 |
| AC-383-04 | TC-INT-7102 | int BI | 公开决议正文响应没有签字或data:image |
| AC-384-01 | TC-INT-7105、TC-E2E-7304/7403 | int/e2e BI/W/M | 默认不保存；主动保存才生成模板 |
| AC-384-02 | TC-INT-7104、TC-E2E-7302/7303/7402 | int/e2e BI/W/M | 选复用仍不POST，确认后发送本人版本 |
| AC-384-03 | TC-INT-7105、TC-E2E-7304/7403 | int/e2e BI/W/M | 手写使用当前drawing；与模板独立 |
| AC-384-04 | TC-INT-7103/7104、7310、7410 | int BI/W/M | 他人user_id不能读模板；两端真实API路径与版本一致 |
| AC-384-05 | TC-INT-7103/7105/7113、TC-E2E-7203 | int/e2e BI/BE | 版本冲突409；替换/删除后旧签字及正文/附件快照不变 |
| AC-385-01 | TC-INT-7107、TC-E2E-7204 | int/e2e BI/BE | ANY实际操作人单份签字，不为未操作人生成 |
| AC-385-02 | TC-INT-7107、TC-E2E-7204 | int/e2e BI/BE | ALL未齐备保持PENDING，齐备才通过 |
| AC-385-03 | TC-INT-7108、TC-E2E-7204/7303 | int/e2e BI/BE/W | 同人跨级逐次确认，旧step_order409 |
| AC-385-04 | TC-INT-7109 | int BI | 非当前人/外人/财务自审均403 |
| AC-385-05 | TC-INT-7107、TC-E2E-7303/7403 | int/e2e BI/W/M | REJECT真实签字，仍按原拒绝规则生效 |
| AC-386-01 | TC-INT-7110/7114/7312/7411、TC-E2E-7205 | int/e2e BI/W/M/BE | 四状态实际PDF；两端路径/方法对应Django路由 |
| AC-386-02 | TC-INT-7110、TC-E2E-7205 | int/e2e BI/BE | 在办只有实际一份签字，当前状态PENDING |
| AC-386-03 | TC-INT-7112/7113、TC-E2E-7206 | int/e2e BI/BE | 六种主体投影/负结算/完整附件；中文正文与收入末行标记保留 |
| AC-386-04 | TC-INT-7102/7110/7412 | int BI/M | 普通外人403；管理员受限下载但不可代签 |
| AC-386-05 | TC-UNIT-7006/7007、TC-INT-7111/7313/7412 | unit/int BU/BI/W/M | 缺字体503/无签409/错误Blob或下载失败不成功 |
| AC-387-01 | TC-E2E-7206、TC-INT-7312/7314 | e2e/int BE/W | 实际PDF及认证下载、窗口load触发print；纸面manual |
| AC-387-02 | TC-E2E-7206 + 独立pypdf/fitz QA | e2e BE/本地QA | 两个真实业务各3页A4，逐页看6张PNG无缺字/裁切 |
| AC-387-03 | TC-INT-7411/7412 | int M | 200后openDocument，showMenu=true；未声称已打印 |
| AC-388-01 | TC-E2E-7207、TC-INT-7311 | e2e/int BE/W | 旧动作LEGACY_UNSIGNED，null签字，原时间不变 |
| AC-388-02 | TC-E2E-7207 | e2e BE | 旧在办新操作无签拒绝，有签才完成；不从现模板补旧签 |

## 故事覆盖核对

| Must Have US | 已执行自动用例 | 最高层 | 结果 |
|---|---|---|---|
| US-382 | TC-E2E-7201、7302～7305、7402/7404 | API/Vue事件旅程 | PASS |
| US-383 | TC-E2E-7202 | API旅程 | PASS |
| US-384 | TC-E2E-7203 | API旅程 | PASS |
| US-385 | TC-E2E-7204 | API旅程 | PASS |
| US-386 | TC-E2E-7205 | API旅程 | PASS |
| US-387 | TC-E2E-7206 | 实际PDF/API及客户端事件 | 自动部分PASS，设备步骤待人工 |
| US-388 | TC-E2E-7207 | API旅程 | PASS |

每个Must故事都有实际执行用例，7/7。新增代码与此报告对应，未运行真实微信、打印机或MySQL；人工清单详e2e报告。
