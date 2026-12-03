<file_header>
  <author_agent>software-developer</author_agent>
  <timestamp>2026-12-03T13:22:44+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>1.0.0</version>
  <input_files><file>architecture/module_design.md</file><file>requirements/user_stories.md</file></input_files>
  <phase>PHASE_05</phase>
  <status>APPROVED</status>
</file_header>

## 实现概览

按 SIG-01 → SIG-02/SIG-08 → SIG-03 → SIG-04 → SIG-05/SIG-06 → SIG-07 完成八个模块。保留现有审批规则，增加必签字、不可变签字和单据快照、个人单份模板、受限 PDF 及两端入口。共42个产品/既有测试文件（29修改、13新增），不含本增量文档。没有新增产品依赖。

## 改动清单（按拓扑顺序）

| 顺序 | MOD | 文件 | 类型 | 依赖 | 复杂度 | 要点 | 状态 |
|---|---|---|---|---|---|---|---|
| 1 | SIG-01 | backend/apps/approval/models.py、apps.py、migrations/0004_approval_signatures.py | 修改/新增 | User | M | 独立模板、动作与正文快照、账号合并引用登记 | DONE |
| 2 | SIG-02 | backend/apps/approval/signatures.py | 新增 | SIG-01 | M | 笔画/资源/空白校验、PNG、User锁和UUID版本 | DONE |
| 3 | SIG-08 | backend/apps/approval/documents.py | 新增 | 业务模型 | M | 决议、三类支出、收入及历史导入全部业务快照 | DONE |
| 4 | SIG-03 | backend/apps/approval/services.py、views.py、urls.py | 修改 | SIG-01/02/08 | H | 必签字和回调原子事务、版本冲突、受限时间线及模板端点 | DONE |
| 5 | SIG-04 | backend/apps/approval/pdf.py、backend/config/settings.py | 新增/修改 | SIG-03/08 | H | 字体检查、中文A4逐页PDF、私有临时输出 | DONE |
| 6 | SIG-05 | frontend/src/shared/SignaturePad.vue、approvalPdf.js、api.js、http.js；portal/ApprovalSignature.vue、SignatureManager.vue、ApprovalTimeline.vue、Tasks.vue、me/MeProfile.vue | 新增/修改 | SIG-03/04 | H | 手写/本人模板管理、每次确认、受限下载打印、错误Blob解析 | DONE |
| 7 | SIG-06 | miniprogram/components/{SignaturePad,SignatureManager,ApprovalSignature}.vue；utils/{api,http,approvalPdf}.js；pages/approvals/detail.vue、index/index.vue、account/panes/ProfilePane.vue | 新增/修改 | SIG-03/04 | H | 组件作用域测量、原生canvas、版本复用、认证文件菜单 | DONE |
| 8 | SIG-07 | frontend/src/portal/{Claims,Income,HistoricalExpenses}.vue；admin/AdminFinance.vue；backend/apps/claims/views.py；miniprogram/pages/{claims/index,resolutions/detail}.vue | 修改 | SIG-05/06 | M | 各业务详情和管理端的真实实例ID/已完成记录入口；Web决议沿用既有ResolutionDetail | DONE |
| 9 | 构建入口 | miniprogram/package.json、scripts/uni.cjs | 修改/新增 | 既有uni CLI | L | 平铺源码配置UNI_INPUT_DIR，跨平台调用同一CLI | DONE |
| 10 | 既有测试适配 | backend/tests/support.py、smoke/test_flows_smoke.py；frontend/tests/approval_steps_ui.spec.js、approval_history_e2e.spec.js；miniprogram/tests/pages.spec.js | 修改 | 新签字契约 | M | 最小有效签字夹具、本人确认旅程、首页导航断言；不新增用例 | DONE |

## 需求追溯

以下30/30条AC均有实现；真实微信触摸、系统文件菜单及纸质打印须在D阶段单列人工验证，DONE不代表这些设备步骤已经人工验收。

| US | AC | 实现位置（后端及调用端） | 状态 | 说明 |
|---|---|---|---|---|
| 382 | AC-382-01 | frontend/src/portal/Tasks.vue:openDecide → ApprovalSignature.vue:load/submit；approval/services.py:decide | DONE | 打开真实单据/步骤后手写确认 |
| 382 | AC-382-02 | miniprogram/pages/approvals/detail.vue；components/ApprovalSignature.vue:submit；SignaturePad.vue | DONE | 微信详情展开签字界面 |
| 382 | AC-382-03 | 两端SignaturePad:clear；ApprovalSignature:submit；approval/signatures.py:validate_drawing | DONE | 空白/短线/重复点拒绝，服务层强制确认 |
| 382 | AC-382-04 | 两端SignaturePad:clear/start/move/end | DONE | 清空重写仅最终笔画提交 |
| 382 | AC-382-05 | 两端ApprovalSignature:cancel事件；Tasks.showDecide/detail.pendingAction | DONE | 取消不请求审批接口 |
| 382 | AC-382-06 | 两端ApprovalSignature:submit错误分支；approval/services.py:decide事务 | DONE | 明确失败不提示成功，结果不明刷新并重核，无自动重发 |
| 383 | AC-383-01 | approval/services.py:timeline；Web ApprovalTimeline.vue；小程序approvals/detail.vue | DONE | 每步全部动作与签字，含轮次 |
| 383 | AC-383-02 | ApprovalAction.signature/signed_actor_label；timeline和两端展示 | DONE | 持久副本并跨端读同一记录 |
| 383 | AC-383-03 | ApprovalEngine.can_view；InstanceDetailView；两端受限入口 | DONE | 无权读取403，不建立公开图片URL |
| 383 | AC-383-04 | 原公开resolution响应不加签字；timeline/pdf各自can_view | DONE | 公开正文与签字独立权限 |
| 384 | AC-384-01 | 两端ApprovalSignature.saveForLater；decide:save_template_locked | DONE | 默认不保存，主动勾选才存 |
| 384 | AC-384-02 | 两端ApprovalSignature.confirmed/template_version；decide | DONE | 复用选择不提交，逐次明确确认 |
| 384 | AC-384-03 | 两端ApprovalSignature.mode；SignaturePad | DONE | 可切回手写，使用本次字迹 |
| 384 | AC-384-04 | SignatureTemplateView；两端api.signatureTemplate/SignatureManager | DONE | 本人唯一模板，两端共用，无任意user_id选择 |
| 384 | AC-384-05 | signatures.save_template/delete_template；ApprovalAction独立JSON；两端SignatureManager | DONE | UUID版本冲突409，替换删除不改旧动作/PDF |
| 385 | AC-385-01 | ApprovalEngine.decide既有ANY分支+signature快照 | DONE | 实际操作者留签，未操作人员不造签 |
| 385 | AC-385-02 | ApprovalEngine.decide既有ALL分支；timeline | DONE | 两人逐次签，最后满足会签才推进 |
| 385 | AC-385-03 | decide:step_order校验；两端每次读取真实current_step_order | DONE | 同人跨级需再次确认；过期请求409 |
| 385 | AC-385-04 | decide:User/现任席位/当前步骤/自审/重复动作校验；timeline.can_decide | DONE | 原资格规则保留，不凭签字授予权限 |
| 385 | AC-385-05 | 两端REJECT签字；decide原拒绝分支 | DONE | 拒绝同样签字，不增加退回状态 |
| 386 | AC-386-01 | InstancePdfView/build_approval_document；Web approvalPdf.js；小程序approvalPdf.js | DONE | 四种已签状态均可导出，状态明确 |
| 386 | AC-386-02 | pdf.render_approval_pdf:状态及完整actions | DONE | 在办不伪造终审/未操作签字 |
| 386 | AC-386-03 | documents.capture_subject_document；pdf.render_approval_pdf | DONE | 全业务明细/附件清单/步骤/意见/签字，首签正文快照 |
| 386 | AC-386-04 | build_approval_document.can_view；普通/管理员http显式选择 | DONE | 知道ID也不能越权；无query token |
| 386 | AC-386-05 | PDF_FONT_UNAVAILABLE/PDF_EXPORT_FAILED；两端下载状态/Blob检查 | DONE | 失败返回错误，无空/假PDF成功提示 |
| 387 | AC-387-01 | ApprovalTimeline:exportPdf；shared/approvalPdf.js | DONE | 认证Blob下载、打开打印；被拦截则下载后打印 |
| 387 | AC-387-02 | pdf._Pages.lines/room/signature/flush | DONE | 实测两页A4解析及PNG；长文与签字不截断 |
| 387 | AC-387-03 | 小程序openApprovalPdf/showMenu；详情保存打印指引 | DONE | 认证下载200后打开，文案不声称已打印 |
| 388 | AC-388-01 | timeline.signature_status；两端历史标识；pdf._Pages.signature | DONE | 旧通过/拒绝无签字明确标未采集，不从模板补齐 |
| 388 | AC-388-02 | nullable迁移；decide统一必签；documents首签采集 | DONE | 旧在办的新动作也签字，旧动作不倒填 |

## 迁移

手写 approval/0004_approval_signatures.py，仅新增nullable快照字段及单份模板表。逆迁移删除新数据，版本回滚保留新增结构。

## 架构偏差

无架构模式偏差。以下是对既有构建和公开SDK契约的必要补充：

| 补充 | 原ADR/IFC | 原因 | 影响 |
|---|---|---|---|
| 小程序跨平台CLI包装设置UNI_INPUT_DIR | 既有构建约定 | CLI默认src/manifest.json，但仓库为平铺布局；基线构建失败 | 不改源码布局、不升级依赖；原npm构建脚本可用 |
| uni.createSelectorQuery().in(instance.proxy).select(...).boundingClientRect(...).exec() | IFC-SIG-10 | 真实画布尺寸及全局/局部触点归一化 | PM已于2026-12-03核实官方 https://uniapp.dcloud.io/api/ui/nodes-info 并授权，代码有出处；由PM回流架构补来源表 |
| 后台财务列表返回已有审批实例ID并嵌入时间线 | MOD-SIG-07 | 管理员需要可达的受限签字/PDF入口 | 只用既有管理员查看权，不授代签 |

## 开放问题

无stub/TODO、无阻断接口问题。

- [ASSUMPTION] 系统已有的全部活动AdminAccount沿用既有审批过程查看权，没有新建细粒度管理员角色。
- [ASSUMPTION] 打印由浏览器/系统PDF工具接管；小程序仅承诺打开及文件菜单保存指引，不声称已送达打印机。
- 中文字体按批准设计为环境前提；本机msyh.ttc可用，部署前仍需验证Linux字体。
- 本机Django5.1.15低于声明5.2；迁移为手写且一致性已检查，CI声明版本验证由后续流程核对，不擅自安装依赖。
