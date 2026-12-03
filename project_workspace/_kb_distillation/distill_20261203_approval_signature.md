<file_header>
  <author_agent>kb-curator</author_agent>
  <timestamp>2026-12-03T16:34:57.2472680+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>0.1.0</version>
  <input_files><file>../ocap_approval_signature/phase_status.md</file><file>../ocap_approval_signature/delivery_report.md</file><file>../_kb_inbox.jsonl</file></input_files>
  <phase>PHASE_12</phase>
  <status>DRAFT</status>
</file_header>

## 摘要

候选 3 条 → 合并后 3 条；晋升 3 / 保留 0 / 淘汰 0 / STALE 0 / 通用候选 0。三份记忆均已成功写入并逐份回读确认；本次未生成 pending_patch。

仅处理本次审批签字范围。全部阶段提案为空；本次三个来源 ID 为直接评审证据标识，不是伪造 hook 提案，也未改收件箱。收件箱逐行校验：360 条非空 JSON，缺 ID、重复 ID、解析失败均为 0；本次无对应 invocation 条目。既有日志状态均为 committed/pending。本次三个直接证据 ID 未见 committed。历史待验证区为空，历史收件箱及旧补丁不纳入本次处理。

## 晋升

以下均为项目经验，首次观察，各 conf = 0.3（单次观察）+ 0.3（已核验证据）+ 0（额外独立出现）+ 0（用户确认经验）= 0.6。同一交付中代码、测试及 PM 复核为同一观察的佐证，不重复加分。

| 新 ID | agent | 内容 | conf 计算 | 证据 |
|---|---|---|---|---|
| M-SD-049 | software-developer | OCAP 首次签字时固定审批实例的正文、明细及附件快照；撤回修改重提后，旧实例签字文档继续使用旧快照，避免新正文套旧签字。 | 0.3+0.3=0.6 | 来源 signature-review-snapshot；services.py:220-222 首次为空才捕获；TC-INT-7113 与 GR-GROUP_D-001；交付报告“已实现行为与入口” |
| M-TE-051 | test-engineer | OCAP 既有 support.api 自动为审批请求补签字字段；新增必签负例须使用不经补字段的原始 APIClient 请求，并断言动作和正文快照均未产生。 | 0.3+0.3=0.6 | 来源 signature-review-raw-client；support.py:51 起；TC-INT-7101；GR-GROUP_D-001 的 execution/contract 判据 |
| M-DE-054 | devops-engineer | OCAP 小程序平铺源码通过 scripts/uni.cjs 显式设置 UNI_INPUT_DIR；CI 应在 vitest 后运行真实 build:mp-weixin，测试通过不能替代编译验证。 | 0.3+0.3=0.6 | 来源 signature-review-mini-build；uni.cjs:7；ci.yml:112；GR-GROUP_B-002、GR-GROUP_C-001 双端真实构建及 GR-GROUP_E1-001 CI 结构核验 |

证据核验：git grep 命中 services.py 的 document_snapshot 和 support.py 的 api；直接读取新增、未跟踪的 uni.cjs 及 integration/test_approval_signature.py 核对真实内容。git grep 未列出未跟踪 uni.cjs，不把它误判为失效；CI 已跟踪文件直接读核对。所有门控和 TC 均在本次 phase_status/测试报告中存在。不采用未经核验 commit，不重跑开发或测试。

## 保留（待验证）

无。

## 淘汰

无。本轮运行计数、部署未授权等短期状态不进入长期记忆。

## STALE

无；本次未做全仓历史有效性扫描。

## 通用知识候选（需用户确认）

无。三条均仅在本次项目观察，conf 0.6，未满足 §M-3 的 0.8 和跨项目/用户确认条件；未收到 GENERIC_KB_CONFIRMED，未修改 generic。

## 安全事件

- 类型：读取到固定测试口令；来源：backend/tests/support.py 的测试工厂。未复制值、未将该测试数据作为知识候选。

## 写入结果

报告先写入，随后写入三份记忆，逐份回读确认 M-SD-049、M-TE-051、M-DE-054 已落盘，最后追加账本 committed。实际 apply_patch 写入成功，无权限升级或规则改动。本次没有生成独立 pending_patch。旧 pending_patch.md 归属 ocap_home_resolutions，遵守本次限定范围及不覆盖他人内容要求，保留原内容与 pending 账本，未应用或宣称完成旧补丁。

所有读取到的 MEMORY 均小于 150 行且保留三个规定分区；三个拟新增各一行，不需拆 topics。未改产品、测试、CI、画像、阶段状态、交付报告、定义或通用知识。未声称 hook 已触发，亦未执行远程、部署、提交或发布。
