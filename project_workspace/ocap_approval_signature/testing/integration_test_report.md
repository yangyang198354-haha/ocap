<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-03T16:18:26+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>1.0.0</version>
  <input_files><file>testing/test_plan.md</file><file>requirements/user_stories.md</file><file>architecture/module_design.md</file></input_files>
  <phase>PHASE_08</phase>
  <status>APPROVED</status>
</file_header>

## 摘要

新增integration22条=backend14+Web5+mini3，total=22pass+0fail+0skip+0blocked+0not_testable=22，通过率100%。后端integration全层968=962pass+5fail（unittest 1failure+4error）+1skip+0blocked+0not_testable；通过率962/(962+5)=99.483%。5个失败身份全部与修改前基线相同，新增22全通过，**本层门控：PASSED（baseline零新增失败）**。不以99.483%阈值放行，不把旧失败标PASS。

真实Bearer认证/真实Django路由ORM与回调事务；新无签字请求用原始client_for().post，未经过会自动补签的support.api。只有业务回调失败场景在外部回调边界注入异常，未mock审批引擎。客户端只mock HTTP/uni原生边界，实际API封装和Vue组件保留。

## 执行输出

backend：`PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python manage.py test tests.integration.test_approval_signature --settings=config.test_settings --verbosity 1`，`signature-d-integration.log`（最后新增mini PDF路径解析断言后）：

```text
Found 14 test(s).
Ran 14 tests in 3.072s
OK
```

backend：`python manage.py test tests.integration --settings=config.test_settings --verbosity 0`（同上UTF8/默认TEMP），`signature-d-integration-all.log`：

```text
Ran 968 tests in 117.858s
FAILED (failures=1, errors=4, skipped=1)
```

全层运行期间追加了同一TC-INT-7114对mini实际apiUrl PDF调用的解析断言，不改变测试数；随后14条定向复跑已涵盖最终源码。报告定稿前已冻结，PM也独立复跑最终integration968，失败身份一致。

客户端执行命令/日志见unit报告；Web新spec10通过（其中int5），mini新spec7通过（其中int3）。小程序全量：`npm.cmd test -- --reporter=dot`，`signature-d-mini-all.log`：

```text
Test Files  25 passed (25)
Tests  171 passed (171)
Duration  40.28s
```

## 分项结果

| TC | 对应AC | 边界与明确断言 | 结果 |
|---|---|---|---|
| TC-INT-7101 | 382-01/02/03/06 | 原始HTTP缺签/未确认/错误确认类型拒绝，动作/快照均未产生 | PASS |
| TC-INT-7102 | 383-03/04、386-04 | 外人403、公开正文无签字、管理员读但不能代签、no-store | PASS |
| TC-INT-7103 | 384-01/04/05 | 仅本人模板；伪user_id不泄漏；UUID替换/删除冲突409；一份模板 | PASS |
| TC-INT-7104 | 384-02/04 | 复用需确认和当前本人版本，双来源拒绝 | PASS |
| TC-INT-7105 | 384-01/03/05 | 默认不保存；主动保存；替换/删除后旧文档字迹仍同原始drawing | PASS |
| TC-INT-7106 | 382-06、384-01 | 业务回调写入后抛错，模板、动作、正文快照、状态与业务写入全回滚 | PASS |
| TC-INT-7107 | 385-01/02/05 | ANY和ALL保留各实际签字，REJECT按原规则结束 | PASS |
| TC-INT-7108 | 385-03 | 同人跨级旧step_order409，不多产生动作 | PASS |
| TC-INT-7109 | 385-04 | 非当前人、外人、财务自审拒绝 | PASS |
| TC-INT-7110 | 386-01/02/04、387-02 | 四种已签状态真实PDF、私有缓存头、当前状态与实际签字数 | PASS |
| TC-INT-7111 | 386-05、388-01 | 无签409、缺字体503 JSON不冒充PDF | PASS |
| TC-INT-7112 | 386-03 | 决议由E2E覆盖；报销/借款/负差额结算/收入/历史批次投影全部字段及末行备注 | PASS |
| TC-INT-7113 | 384-05、386-03、388-02 | 撤回修改正文和附件重提，旧轮次标题/正文/附件不变 | PASS |
| TC-INT-7114 | 382-01/02、384-04、386-01 | 解析两端真实API定义路径和方法并resolve实际Django视图；mini download apiUrl也解析；确认字段由客户端事件测试实际payload补证 | PASS |
| TC-INT-7310 | 384-04/05 | Web个人模板替换/删除发送当前版本 | PASS |
| TC-INT-7311 | 383-01、388-01 | Web同屏历史未采集标识/新签字图片及下载入口 | PASS |
| TC-INT-7312 | 386-01、387-01 | Web管理员Blob下载显式adminHttp，不降级普通身份 | PASS |
| TC-INT-7313 | 386-05 | 非PDF错误Blob不创建下载对象URL | PASS |
| TC-INT-7314 | 387-01 | Web打印窗口载入Blob并在load调用print | PASS |
| TC-INT-7410 | 384-04/05 | mini模板管理真实API封装传版本，删除后清预览 | PASS |
| TC-INT-7411 | 386-01、387-03 | mini Bearer下载200后才openDocument，PDF类型/showMenu | PASS |
| TC-INT-7412 | 386-04/05 | mini下载403不打开，打开失败明确错误且不报成功 | PASS |

## 与基线对比

| 既有失败身份 | 最终结果 | 基线依据/归因 |
|---|---|---|
| tests.integration.test_requirements_numbering.SupersedeNoteTests.test_tc_int_485_ac_177_05_original_text_preserved_and_revision_log | FAIL | 修改前signature-baseline-utf8.log同身份；固定旧提交git-show返回None |
| CoverThumbnailTests.test_existing_post_without_crop_also_gets_thumbnail_url_and_no_upscaling | ERROR | 修改前相同；Windows超长TEMP路径os.replace |
| CoverThumbnailTests.test_selected_region_is_separate_small_cached_image_and_original_unchanged | ERROR | 同上 |
| CoverThumbnailTests.test_signed_crop_cannot_be_changed_or_reused_for_another_image | ERROR | 同上 |
| CoverThumbnailTests.test_transparency_is_preserved_and_cached_files_are_removed_with_source | ERROR | 同上 |

初次TC-INT-7102预期管理员写入口403，既有认证中间件实际为401 UNAUTHORIZED；查现有认证行为后将断言改为确定401，拒绝代签的断言保留，定向14条复跑通过。属于测试期望修正1轮，非产品缺陷。旧button_system将确认按钮源码字符串写死Tasks.vue，按批准组件迁移改核对Tasks引用ApprovalSignature及实际组件的确认文案、success/danger动作语义；5个旧用例全部保留并复跑通过，没有删除断言。

## 失败汇总

无新增产品缺陷；5项旧失败如上，不修改无关产品。测试原生边界不证明真机，manual见E2E报告。
