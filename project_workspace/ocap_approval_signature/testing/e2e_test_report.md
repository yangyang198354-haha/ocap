<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-03T16:18:26+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>1.0.0</version>
  <input_files><file>testing/test_plan.md</file><file>requirements/user_stories.md</file><file>development/implementation_plan.md</file></input_files>
  <phase>PHASE_09</phase>
  <status>APPROVED</status>
</file_header>

## 摘要

critical path 口径：替代（真实Bearer认证、多步API、实际业务ORM/PDF与Vue事件旅程；没有宣称微信真机/纸质打印已执行）。

新增自动E2E14条=后端7+Web4+小程序3，均PASS；人工验证4项NOT_TESTABLE。total=pass14+fail0+skip0+blocked0+not_testable4=18。自动critical path通过率14/(14+0+0)=100%；Must故事自动覆盖率7/7=100%，每个故事至少一个实际用例。人工项仍未完成，整体交付至多DELIVERED_WITH_ISSUES，不能用自动100%代替设备验收。**本层门控：PASSED（baseline零新增失败，manual另列）**。

新增总计45自动用例=unit9+integration22+e2e14，全部执行通过，未隐藏/跳过新增用例。后端分层全量1328=1321pass+5旧fail（1failure/4error）+2旧skip，零新增失败。真实业务决议和12行收入PDF各3页，6页全部实际解析并渲染查看，中文、末尾标记、明细、附件和签字完整。

## 执行输出与全量回归

backend：`PYTHONUTF8=1 PYTHONIOENCODING=utf-8 OCAP_SIGNATURE_PDF_QA_DIR=<backend/var> python manage.py test tests.e2e.test_approval_signature_journeys --settings=config.test_settings --verbosity 1`，最终多明细补充后`signature-d-e2e.log`：

```text
Found 7 test(s).
Ran 7 tests in 2.012s
OK
```

backend：`python manage.py test tests.e2e tests.smoke --settings=config.test_settings --verbosity 0`（UTF8/默认TEMP），`signature-d-e2e-all.log`：

```text
Ran 91 tests in 15.324s
OK
```

上述全层执行后仅扩展同一TC-E2E-7206中的收入12行实际PDF检查，立即定向7旅程复跑通过；测试于16:17:15冻结。PM随后独立复跑最终相同全层命令，**由PM执行**：`Ran 91 tests in 12.942s / OK`，覆盖最终源码。未以旧输出冒称新增断言已在旧全层中执行。

| 组件 | 实际执行来源与结果 | 最终判定 |
|---|---|---|
| 后端unit | D全269，268pass1skip；PM独立同数 | 零新增失败 |
| 后端integration | D全968，962pass+1failure4error+1skip；PM独立同身份 | 零新增失败，5旧失败逐项见integration报告 |
| 后端e2e+smoke | D全91pass及最终专项7pass；PM最终全91pass | 零新增失败 |
| Web旧全量 | **PM执行**`npm.cmd test -- --reporter=json --outputFile=../backend/var/signature-pm-web-full.json`，718=713pass5fail | 其中4为原基线，1为迁移组件后旧源码断言遗漏 |
| Web新专项+适配回归 | **D执行**`npm.cmd test -- tests/approval_signature.spec.js tests/button_system.spec.js --reporter=dot`，15pass（10新+5旧） | 保留旧断言语义并迁到真实组件，旧新增失败已消除 |
| Web组合范围 | 上述执行集合去重：728=724pass+4旧fail | 零新增失败；**不是单次728运行** |
| 小程序全量 | **D执行**`npm.cmd test -- --reporter=dot`，25文件171pass，40.28s；PM独立171pass | 零新增失败 |
| Web/小程序构建 | C/PM既有冻结产品后构建均exit0，D仅改测试 | 复用已执行构建结果，不重复宣称D构建 |

Web保留4旧失败身份：layout_e2e TC-E2E-801（邮箱tab）、TC-E2E-803（terminal-art）、qa_e2e_pages TC-E2E-104（登录主题文本）、qa_unit_theme TC-UNIT-108（路由数）。本次只适配button_system中确认按钮已迁到ApprovalSignature的旧源码定位断言；仍断言Tasks真实引用组件、确认文案和success/danger动作，无删用例/断言。新增失败数为0。

## 用户旅程

所有后端旅程位于`backend/tests/e2e/test_approval_signature_journeys.py`，均使用真实业务主体、当前有效席位、真实Bearer头和内存数据库。

| TC | 关联US/AC | 操作步骤 | 期望与实际结果 | 结论 |
|---|---|---|---|---|
| TC-E2E-7201 | US382 / 382-01/02/03/06 | POST决议→审批任务→原始无签POST→有效手写确认→读业务详情/动作 | 无签400且未审批；有效签字使业务APPROVED并持久同一drawing/意见 | PASS |
| TC-E2E-7202 | US383 / 383-01～04 | 两人会签不同字迹→两个独立认证客户端重新GET→外人GET | 两份字迹与各动作一致、两客户端记录相同；外人403 | PASS |
| TC-E2E-7203 | US384 / 384-01～05 | 保存一份模板→复用签字→替换模板→删除→读旧动作和PDF | 删除当前模板后旧动作仍原drawing，实际PDF仍可下载 | PASS |
| TC-E2E-7204 | US385 / 385-01～05 | 第一步ANY本人→同人第二步ALL→重放旧步骤→本人再签→另一人签 | 旧step409；齐备前PENDING；三次独立动作分别1/2/2步 | PASS |
| TC-E2E-7205 | US386 / 386-01～04 | 两级中先签一次→读PENDING投影→真实撤回→管理员下载 | 不伪造终审，撤回后仍WITHDRAWN且本轮PDF正确私有下载 | PASS |
| TC-E2E-7206 | US387 / 387-01～03 | 长中文决议+两附件→签字→真实PDF；12行收入→签字→真实PDF | 全部正文/附件/末行END-ROW-12保留；两PDF均%PDF，独立解析和6页视觉QA通过 | 自动部分PASS，真打印manual |
| TC-E2E-7207 | US388 / 388-01/02 | 旧会签动作无字迹→当前模板保存→另一人无签失败→新签通过→读旧动作 | 旧LEGACY_UNSIGNED/null/原时间；新SIGNED，不从现模板补旧签 | PASS |
| TC-E2E-7302 | US382/384 / 382-01/03/05、384-02 | Web实际组件空白确认→复用未确认→取消 | 无POST，只cancel事件 | PASS |
| TC-E2E-7303 | US384/385 / 384-02、385-03/05 | Web复用→本人checkbox→拒绝确认 | 实际API封装发送REJECT/当前step2/模板UUID/true | PASS |
| TC-E2E-7304 | US382/384 / 382-06、384-01/03 | Web手写与意见→确认→HTTP明确失败 | 默认save=false，字迹与意见保留、无done | PASS |
| TC-E2E-7305 | US382 / 382-06 | Web复用确认→网络结果不明 | 仅一次POST；刷新实际GET；清确认checkbox，提示不自动重试 | PASS |
| TC-E2E-7402 | US382/384 / 382-02/03/05、384-02 | mini空白→复用未确认→明确确认→另一次取消 | 前两者无POST；确认payload正确；取消无新增POST | PASS |
| TC-E2E-7403 | US384 / 384-01/03 | mini手写拒绝→勾保存→切复用再切回 | 手写默认save=false；保存checked与保留状态一致 | PASS |
| TC-E2E-7404 | US382 / 382-06 | mini手写/意见→网络失败 | 一次POST；草稿保留；refresh事件而非done，未自动重发 | PASS |

## 实际PDF视觉QA

使用本机已有pypdf和fitz的**独立验收命令**，不是常规测试依赖。PdfReader逐页断言宽595.44pt/高842.04pt（A4，容差0.2pt），fitz生成每页PNG后逐页查看。没有用栅格PDF文字提取来假装正文完整；正文/业务投影另有明确字段与末行断言，图像检查负责布局。

| 真实业务样本 | 解析结果 | 视觉结果 |
|---|---|---|
| backend/var/signature-business-qa.pdf | 3页，2,037,365 bytes，全部A4 | 已看page1～3 PNG，长中文连续，END-OF-CONTENT、两附件、审批步骤、意见与字迹完整，无缺字/重叠/裁切 |
| backend/var/signature-income-qa.pdf | 3页，906,608 bytes，全部A4 | 已看page1～3 PNG，明细1～12及末行标记完整，跨页续行未截断，签字与人/步骤同页，页码连续 |

PM也独立解析并逐页查看相同两种真实业务样本共6页，结果一致。样本仅虚构测试数据，保存于gitignore目录，不提交或作为用户独立PDF交付。

## 缺陷

无新增产品DEF。最初两个新增测试的期望/像素选点问题已修正并复跑；不修改产品、不mock核心绕过失败。已知旧基线5后端/4Web失败持续如实保留。

## 人工验证清单

| 编号 | 对应AC | 步骤 | 期望结果 | 所需设备/环境 | critical path |
|---|---|---|---|---|---|
| MAN-SIG-01 | AC-382-02/04 | 真机打开旧在办/新单签字，分别触摸手写、清空重写、复用、拒绝及取消；窄屏检查比例 | 字迹无偏移/裁切，取消不审批，每次本人确认 | 微信真机及开发者工具、测试账户 | 是 |
| MAN-SIG-02 | AC-387-03 | 微信真机下载PDF→文件菜单保存→系统支持的PDF工具 | 可保存和交给打印工具，界面不误报已打印 | 微信文件菜单/移动PDF工具 | 是 |
| MAN-SIG-03 | AC-387-01/02 | Web下载/打印按钮，允许/拦截弹窗分别走打印或下载退路；A4打印两种多页样本 | 纸面中文/完整明细/签字/页码可读且无裁切 | 支持PDF的桌面浏览器和打印机 | 是 |
| MAN-SIG-04 | AC-382-06、384-05 | MySQL环境两端同时修改/删除/复用模板及重复审批 | 版本冲突明确，动作/模板/业务原子，历史签字不变 | 按画像授权后的测试MySQL，非本次SQLite | 是 |

环境限制另列：当前Django5.1.15低于声明5.2，未安装新版本；CI/目标环境须运行声明版本验证。Linux中文字体须部署前预检，普通CI若跑PDF成功用例须准备可用CJK字体；不能靠缺字体skip伪报critical path。

## 冻结记录

最后测试修改为16:17:15（TC-E2E-7206实际收入多明细）；16:17后定向7旅程复跑，PM随后全层91最终复跑通过。四份报告在测试冻结后定稿，未再修改测试，所有计数均按最后适用执行集合汇总，不将部分执行冒称单次全量。
