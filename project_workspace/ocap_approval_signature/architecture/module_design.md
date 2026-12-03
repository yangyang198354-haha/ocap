<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-03T13:24:17+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>2.0.0</version>
  <input_files><file>requirements/requirements_spec.md</file><file>requirements/user_stories.md</file><file>architecture/architecture_design.md</file></input_files>
  <phase>PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

# 审批签字模块与接口契约

## 模块总览

| MOD | 文件与变更 | 职责 | 覆盖 | 依赖 |
|---|---|---|---|---|
| MOD-SIG-01 | 修改 `backend/apps/approval/models.py`、`apps.py`；新建该 app `migrations/0004_approval_signatures.py` | 本人单份模板、动作独立签字快照、用户引用登记 | 400/401/086 | 既有 accounts.User |
| MOD-SIG-02 | 新建 `backend/apps/approval/signatures.py` | 笔画校验、模板并发管理、服务端 PNG 渲染 | 399/401/085/086 | SIG-01、Pillow |
| MOD-SIG-03 | 修改 `approval/services.py`、`views.py`、`urls.py` | 强制签字审批事务、受限时间线与模板端点 | 398/400/402/085/087 | SIG-01/02、既有权限/审批回调 |
| MOD-SIG-04 | 新建 `backend/apps/approval/pdf.py`；修改 `backend/config/settings.py` | 读取单据数据、中文分页、私有 PDF 响应 | 403/404/085/087 | SIG-02/03、只读业务模型 |
| MOD-SIG-05 | 新建 `frontend/src/shared/SignaturePad.vue`、`portal/ApprovalSignature.vue`、`shared/approvalPdf.js`；修改 `shared/api.js`、`portal/Tasks.vue`、`portal/ApprovalTimeline.vue`、`portal/me/MeProfile.vue` | Web 手写/复用/管理、签字展示、下载打印 | US382～388 | HTTP SIG-03/04 |
| MOD-SIG-06 | 新建 `miniprogram/components/SignaturePad.vue`、`ApprovalSignature.vue`、`SignatureManager.vue`、`utils/approvalPdf.js`；修改 `utils/api.js`、`pages/approvals/detail.vue`、`pages/index/index.vue`、`pages/account/panes/ProfilePane.vue` | 小程序画布、本人复用/管理、详情下载打开 | US382～388 | HTTP SIG-03/04、公开 uni SDK |
| MOD-SIG-07 | 修改 Web `Claims.vue`、`Income.vue`、`HistoricalExpenses.vue`、现有 `ResolutionDetail.vue`；修改小程序 `pages/claims/index.vue`、`pages/resolutions/detail.vue`（及必要现有列表序列化） | 发起人/审批人有可达的审批过程和导出入口，公开访问者不泄露签字 | 402/403/085 | SIG-05/06、既有业务详情 |
| MOD-SIG-08 | 新建 `backend/apps/approval/documents.py` | 首次签字固定本实例正文/业务明细/附件清单快照，防撤回重提改写旧签字单 | 400/403/086/087 | 只读既有业务模型、附件元数据，无审批service/PDF依赖 |

文件名为实现单元约定，开发可按既有组件组织调整并在 implementation_plan 对照，不能遗漏入口或接口。本次不复制业务审批引擎。

## 数据类型与校验

IFC-SIG-01：两端 JSON 与 Python 使用同一结构。以下仅为类型声明，无函数体：

```typescript
type SignaturePoint = [number, number];
type SignatureDrawing = { version: 1; width: 600; height: 240; strokes: SignaturePoint[][] };
type SignatureTemplate = { version: string | null; drawing: SignatureDrawing | null; preview: string | null; updated_at: string | null };
type SignatureInput = { drawing: SignatureDrawing; template_version?: never } | { drawing?: never; template_version: string };
type SignedDecision = SignatureInput & {
  action: 'APPROVE' | 'REJECT'; comment?: string; step_order: number;
  signature_confirmed: true; save_signature?: boolean; save_expected_version?: string | null;
};
```

- 600×240 为规范化逻辑画布，两端按显示尺寸等比缩放，黑色固定宽度 2 的笔画，保持字形比例；不接受用户自选颜色、URL、SVG 或 HTML。
- `version/width/height` 必须为上述整数；严格拒绝 bool 冒充 number、NaN/Infinity、字符串坐标、额外不支持版本；每点两项有限数字，`0≤x≤600`、`0≤y≤240`。允许小数，规范化至最多两位小数。
- 1～100 笔；每笔 2～2000 点；全图最多 10000 点；规范 JSON 编码不超过 256 KiB。必须有实际非零线段且所有线段长度之和至少 8 逻辑像素；空数组、原地重复点和单击不算签字。此为防空白/资源上限，不是识别姓名真伪。
- 服务端为唯一校验权威，客户端同限校验仅改善交互；前端不调用审批成功前先清空草稿。
- `signature_confirmed` 必须严格为 true；`step_order` 为正整数且等于服务端当前步；`comment` 最多500字；`save_signature` 必须为布尔，只对 drawing 输入允许 true，且此时必须显式携带 `save_expected_version`（首次无模板为null，否则为打开时读到的UUID），保存规则与IFC03一致。拒绝同时 drawing+template_version 或均无。
- 内部 Python 签名：`validate_drawing(value: object) -> dict`；`render_signature_png(drawing: dict) -> bytes`；`signature_preview(drawing: dict) -> str`。预览固定 `data:image/png;base64,...`，只使用服务端生成内容，不回显任意用户 URL。

## 模块详情与 HTTP 接口

所有路径均在既有 `/api/v1` 前缀下，沿用 `TokenAuthentication` Bearer；禁止 query token。JSON 错误沿用 `ApiError` 的 `{code,message,details}`。本节每个接口已列权限及输入校验。

### MOD-SIG-01/02：单份模板

新增 `ApprovalSignatureTemplate`：`user` 为指向 accounts.User 的 OneToOne/CASCADE、`drawing` JSON、`version` UUID（每次写入重新生成）、`updated_at` 时间。不复用文字 `User.signature`。动作新增 `signature` nullable JSON（只存独立 drawing 深副本）、`signed_actor_label` blank CharField(128)，历史行默认 null/空；actor、时间、步骤和轮次继续用既有关系。

实例新增 nullable JSON `document_snapshot`：首次成功签字时固定本轮正文、业务明细、申请人/账户显示信息和附件清单；后续动作不覆盖，撤回重提的新实例独立采集，不把新正文套在旧轮次签字上。SIG-08 的 `capture_subject_document(instance: ApprovalInstance) -> dict` 由审批事务在首次签字调用，不能反向导入审批service或PDF模块。

IFC-SIG-02：`GET /approval/signature-template`，权限 `IsMember`，仅本人，不接收 user_id。200 `SignatureTemplate`；无模板时四字段均 null。活动普通用户可管理本人模板，是否能审批仍由现有步骤资格判定。未登录401、管理员令牌403；响应 `Cache-Control: no-store`。

IFC-SIG-03：`PUT /approval/signature-template`，权限同上；请求 `{drawing: SignatureDrawing, expected_version: string|null}`。null 仅创建不存在的模板；非空必须匹配当前模板 UUID。锁 User 行后校验当前版本并保存，200 `SignatureTemplate`。版本过期/删除后仍带旧版本返回409 `SIGNATURE_TEMPLATE_CHANGED`，客户端重新读取并提示；不得静默覆盖另一端修改。校验同 IFC-SIG-01，400 `INVALID_SIGNATURE`，过大413 `SIGNATURE_TOO_LARGE`。

IFC-SIG-04：`DELETE /approval/signature-template`，权限同上；JSON `{expected_version: string}`，必须为当前 UUID。锁本人 User 行检查后删除，204；不存在或版本不一致409 `SIGNATURE_TEMPLATE_CHANGED`。不触及任何 ApprovalAction；不在账号本地持久缓存手写笔画。账号切换/退出清空内存预览。

用户引用登记：在 `approval/apps.py` 使用现有 `register_user_reference` 登记模板 user 的 custom 冲突处理（`core/user_refs.py:10/27`）。账号合并时主账户已有模板则保留主模板、删除副账户模板；主无模板则迁移副模板并重置 UUID。历史动作签字和签字人快照不改写。账号注销按既有 User 生命周期处理，不新建历史删除逻辑。

### MOD-SIG-03：签字审批与时间线

IFC-SIG-05：扩展 `POST /approval/instances/{instance_id}/decision`，权限仍 `IsCommitteeMember`，输入 `SignedDecision`。不接收 actor_id。未提供签字/明确确认返回400 `SIGNATURE_REQUIRED`；格式错误400 `INVALID_SIGNATURE`；过大413 `SIGNATURE_TOO_LARGE`；模板版本过期409 `SIGNATURE_TEMPLATE_CHANGED`；步骤已变化409 `APPROVAL_CONTEXT_CHANGED`。其他鉴权/已处理/自审/资格失效/半数模式错误沿用现有代码。200 为扩展时间线 IFC-SIG-06。

Python 服务签名：`ApprovalEngine.decide(instance_id: int, actor: User, action: str, comment: str = '', *, signature: dict | None = None, template_version: str | None = None, signature_confirmed: bool = False, save_signature: bool = False, save_expected_version: str | None = None, step_order: int | None = None) -> ApprovalInstance`。HTTP的drawing字段显式映射为服务层signature参数；视图在save_signature为true时检查请求确有save_expected_version键，不能用默认None掩盖缺参。默认值仅令缺参得到明确业务错误，绝不允许跳过签字。

事务/锁顺序：本人 User → 实例 → 当前步骤 → 本人模板（如有）；模板管理也先锁同一 User。现有资格与重复处理校验保留，然后验证 step_order、确认和唯一签字来源，模板输入从锁定本人模板复制。当前模板不是传入任意 drawing 的替代权威；drawing 仍须完整校验。动作插入时保存 drawing 的独立副本与签字时显示名；可选 save_signature 在同一事务更新本人一份模板。步骤 ANY/ALL、实例状态、AuditService 及最终业务回调均在外层 atomic 内完成，回调失败整体回滚，不出现审批成功却缺签字/业务未生效。SUBMIT/WITHDRAW 不要求签字；HALF_MAJORITY 仍拒绝通过此端点处理。

IFC-SIG-06：扩展 `GET /approval/instances/{id}`，权限 `IsMemberOrAdmin` 加 `ApprovalEngine.can_view`；当前全部活动 AdminAccount 具有既有查看资格（`services.py:280`），不凭普通 User.id 与 admin.id 混淆身份。实例不存在404，越权403。保留现有字段，新增 `revision:int`、`can_decide:bool`、`has_signatures:bool`、`actions: ActionView[]`（完整按时间/ID排列，保留无步骤旧动作），每步 actions 仍可兼容现有视图。

`ActionView` 在现有 actor/action/comment/acted_at/legacy 上新增 `id:int`、`step_order:int|null`、`signature: SignatureDrawing|null`、`signature_preview:string|null`、`signature_status:'SIGNED'|'LEGACY_UNSIGNED'|'NOT_REQUIRED'`、`signed_actor_label:string`。仅 APPROVE/REJECT 缺signature为 LEGACY_UNSIGNED，显示“历史记录未采集签字”；SUBMIT/WITHDRAW 为 NOT_REQUIRED，不能误标未签。新动作服务强制有签字，读路径不得从模板补齐旧动作。`can_decide` 按完整当前步骤、资格、未处理、自审规则计算，禁止仅按整单 PENDING 显示操作按钮。签字人展示优先当时快照，旧无快照按现有目录人名展示。

### MOD-SIG-04：PDF 与业务数据投影

IFC-SIG-07：`GET /approval/instances/{id}/pdf`，鉴权同 IFC-SIG-06，每次重新核对权限。无需输入 body；id 为正整数。四种实例状态均可导出，只要本实例至少一条实际签字动作。无已签字409 `NO_SIGNED_ACTION`（旧无签字单仍可看时间线）；对象不存在404、越权403、主体缺失404 `NOT_FOUND`；字体不可用503 `PDF_FONT_UNAVAILABLE`；渲染失败503 `PDF_EXPORT_FAILED`。失败返回 JSON，不返回假 PDF。200 `application/pdf`，`Content-Disposition: attachment; filename="approval-{id}-r{revision}.pdf"`、`Cache-Control: private, no-store`、`X-Content-Type-Options: nosniff`。

内部签名：`build_approval_document(instance_id: int, viewer: User | AdminAccount) -> dict`；`render_approval_pdf(document: dict) -> BinaryIO`；`resolve_pdf_font() -> str`。授权只读数据投影先完成，再渲染；避免将请求中途变化的状态/签字混成不同版本，投影由同一事务快照读取（锁实例，动作读同实例）。正文、明细、附件清单来自本实例首次签字的document_snapshot，审批状态和动作来自导出时该实例；签字内容始终来自动作快照，不来自当前模板。旧轮次不冒充新轮次。旧无签字实例不回填正文快照，升级后首次新签才采集。

投影包括实例ID、主体ID、类型中文名、标题/事由、实例轮次与实际状态、发起人、提交时间、账户（适用）、业务字段、所有步骤与所有动作、签字和附件清单。不得依赖各业务公开序列化器来授权签字。

| subject_type | 必须输出的业务内容/明细 | 数据出处 |
|---|---|---|
| resolution | 完整标题及正文、发起人、审批模式；本需求仅指定负责人；附件清单 | `resolutions/models.py:5`，附件 linked_type=resolution |
| claim/REIMBURSEMENT | 金额、事由、发生日期、申请人、账户、凭证清单 | `claims/models.py:6`；`claims/views.py:28` |
| claim/ADVANCE | 借款金额、事由、用途、预计结算日期、申请人及账户 | 同上 |
| claim/SETTLEMENT | 差额、事由、借款ID及金额、关联报销各单ID/金额/事由和合计、账户；差额可为负，不能强行正数化 | `claims/services.py:31`；按 Claim.settlement_id 关联明细 |
| income_sheet | 标题、期间、来源、总额、账户及全部 IncomeRecord 行：行号/日期/金额/类别/来源说明/备注，凭证清单 | `income/models.py:5/46`，`income/views.py:483` |
| historical_expense_batch | 文件名、批次账户、总额/总行数/有效/跳过/失败数、全部 HistoricalExpenseRow 的行号/日期/金额/类别/用途/备注/状态/错误信息；无原始附件时明确“无附件” | `ledger/models.py:88/119`；`ledger/historical.py:232` |

附件清单复用 `core/attachments.py:202` 的已关联附件数据，列名称、类型和大小；不把 storage_path、无鉴权URL或附件原件合并进PDF。附件下载仍用现有策略；本次只新增审批过程和签字下载权限，不扩张附件权限。

分页：白底黑字，A4 200 dpi；页边距、标题/正文/元数据层级和页码一致。中文、英文长词、换行和超长备注按实测字宽断行，无截断或省略。业务明细纵向字段/行块可跨页，行号与字段名保留；审批人/时间/动作与其手写签字块同页，未开始步骤明确状态。缺签字旧动作显示“历史记录未采集签字”，不能画模拟签名。每页渲染完写入私有临时PDF后释放图像，所有页完成才返回文件；异常清理临时文件，不缓存公开产物。

字体：配置 `APPROVAL_PDF_FONT_PATH`（环境变量映射 setting）为部署优先选择；否则只检测现有路径，如 Windows `C:/Windows/Fonts/msyh.ttc`/`simsun.ttc`、Linux `/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc`、`/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc`。Linux候选存在性待部署预检，不自动安装或把 Windows字体复制到仓库。字体无法加载或缺中文输出能力时终止 PDF，不回退 Pillow 默认西文字体。图像型 PDF 正文不可搜索/复制是已选技术权衡，不影响下载打印。

### MOD-SIG-05/06：两端签字、个人管理与认证文件

IFC-SIG-08：Web `SignaturePad` 接收 `modelValue: SignatureDrawing|null`、`disabled:boolean`，发 `update:modelValue`；用 Pointer Events 捕获鼠标/触控/笔，按盒子缩放到逻辑坐标，pointercancel结束当前笔但不提交，清空即 null。签字审批组件 props `{instanceId:number, stepOrder:number, subjectTitle:string, action:'APPROVE'|'REJECT'}`，展示当前轮次/步骤及动作，承载意见、绘制/复用、主动保存复选框；保存默认不勾选，复用默认不直接提交。打开时读取模板版本，确认时发 IFC-SIG-05，提交中禁重复确认/关闭，成功后关闭并刷新列表/时间线；失败保持草稿、显示消息。409上下文变化/结果不明时刷新实际记录并要求用户重新核对，绝不自动重试。本人模板替换/删除需显式操作并使用读到版本。

Web个人资料新增“审批手写签字”区域（与文字个性签名分开）放入 `MeProfile.vue`，可查看、重写替换和删除一份模板，复用同一签字组件。`Tasks.vue` 原确认窗改为签字组件，`ApprovalTimeline.vue` 展示 signature_preview/历史标识和有签字时下载/打印按钮。组件下载明确区分 `adminHttp` 与 `http`，需要后台复用时使用对应主体令牌；不能把admin认证失败后退回普通令牌重试。

IFC-SIG-09：Web `downloadApprovalPdf(id:number, options?: {admin?:boolean, print?:boolean}): Promise<void>`，使用认证 axios `responseType:'blob'`；非PDF或错误Blob解析后展示失败。下载用本地 Blob URL 和固定安全文件名。打印按钮在用户点击时打开空白打印窗口，认证下载完成后载入 Blob PDF，提供打印/下载退路；弹窗被阻止给出“请下载PDF后打印”。Blob URL 生命周期结束后撤销，禁止把 token 拼进新窗口地址。只提示“已打开打印预览”，不提示“已打印”。

IFC-SIG-10：小程序 `SignaturePad` 输入/输出同 IFC-SIG-08，使用 `uni.createCanvasContext(canvasId, componentInstance)` 与 touchstart/move/end/cancel 收集逻辑坐标；设置唯一 canvas-id、disable-scroll，组件展开并 nextTick 后初始化，clear与重绘保留同字形，实例卸载清理。`ApprovalSignature.vue` 承载同一确认和模板版本逻辑，作为详情内条件展开的签字区，避免原生 canvas 被普通浮层覆盖。模板管理置于既有 `pages/account/panes/ProfilePane.vue`，无新增孤立路由。

IFC-SIG-10 尺寸测量补充（TECH-001）：组件 mounted 且 nextTick 后，在当前组件作用域执行 `uni.createSelectorQuery().in(getCurrentInstance().proxy).select('#canvasId').boundingClientRect(callback).exec()`；`#canvasId` 指该实例实际唯一ID。回调接收的 `left/top/width/height` 均为相对视口的像素值；节点未找到可能为null，须防空且仅采用正宽度。实际显示宽度测得后，显示高度保持 `width × 240 / 600`，待尺寸更新再重绘，笔画JSON仍为600×240，不改变签字契约。触点自身的局部 `x/y` 直接按画布宽高归一化；若使用视口 `clientX/clientY`，才分别减测得的 `left/top`，不能对局部坐标重复减偏移。仅补齐既有响应式画布的测量来源，不新增业务范围。出处由PM于2026-12-03核验，已记入phase_status的TECH-001；实现位置为 `miniprogram/components/SignaturePad.vue` 的 mounted 测量及 point 转换。

小程序首页 `pages/index/index.vue` 同意/拒绝改为 navigateTo 现有 `/pages/approvals/detail?id={instanceId}&action={APPROVE|REJECT}`，查询参数只预选意图，不能直接审批。详情读取真实实例标题/轮次/current_step_order/can_decide，展示完整记录和签字；不信任URL传来的步骤。审批任务列表已有详情入口（`pages/approvals/index.vue:44`）。

IFC-SIG-11：小程序 `openApprovalPdf(instanceId:number): Promise<void>`，`uni.downloadFile` GET 同 IFC-SIG-07 的已配置完整 API 地址，header.Authorization=`Bearer ${getToken()}`、timeout=120000；必须检查 statusCode===200 及存在 tempFilePath 才调用 `uni.openDocument({filePath, fileType:'pdf', showMenu:true, success, fail})`。401清登录并引导登录，403/409/503与下载/打开失败显示明确消息（允许“下载失败，请重试”，不得报告已成功）。显示“可通过文件菜单保存，再使用支持PDF的工具打印”的指引，菜单已满足保存/导出体验，不调用已停止维护的saveFile。H5构建可编译，运行时不支持openDocument时提示使用Web下载，不将H5降级误称微信真机验收。download域名须在微信合法域名预检，沿用已配置API域名，不新增外部上传。

### MOD-SIG-07：单据入口完整性

- Web 决议详情已有时间线，复用增强组件；公开用户点击时只获得既有无权提示，不显示签字/带签字PDF。支出列表/详情、收入表详情、历史导入批次详情新增“审批过程”入口，使用服务器返回的真实 approval_instance_id。
- 某列表省略审批ID时先取既有受限业务详情，或在本人受限列表中补同一ID；不能用主体ID冒充实例ID。小程序我的申请补“审批过程”按钮，先从受限 claim detail 获实例ID；决议详情同理且遵守原可见性。发起人和所有实际审批人都能从已完成记录继续进入，不只从待办进入。
- 小程序尚无收入/历史批次录入页，不新建这两类业务管理系统；这些事项仍在统一审批任务和详情中签字/导出。后台管理员无既有单据签字页时，可沿现有后台可见实例入口复用 Web 时间线及admin下载客户端；不得新授审批权限。

## 需求覆盖与验收追溯

| REQ / AC | MOD / IFC |
|---|---|
| FUNC398；AC382-01～06、385-01～05 | SIG-02/03/05/06；IFC01/05/08/10 |
| FUNC399；AC382-01～05 | SIG-02/05/06；IFC01/08/10 |
| FUNC400；AC383-01/02、385-01～05、388-01/02 | SIG-01/03/04/05/06；IFC05/06/07 |
| FUNC401；AC384-01～05 | SIG-01/02/05/06；IFC02～05/08/10 |
| FUNC402；AC383-01～04、388-01/02 | SIG-03/05/06/07；IFC06 |
| FUNC403；AC386-01～05 | SIG-03/04/05/06/07；IFC06/07/09/11 |
| FUNC404；AC387-01～03 | SIG-04/05/06；IFC07/09/11 |
| NFUNC085；AC383-03/04、386-04 | SIG-02/03/04/05/06；IFC02～07 |
| NFUNC086；AC384-05 | SIG-01/02/03/04；IFC03～07 |
| NFUNC087；AC383-02、386-01/03、387-03 | SIG-03/04/05/06；IFC06/07 |

测试策略：D 阶段在画像 P3 的后端 unit/integration/e2e、frontend/tests、miniprogram/tests 编写/扩展实际测试；覆盖必签/空白/取消/失败回滚、各主体及动作、ANY/ALL/同人跨级、旧在办/旧动作、模板跨端/version冲突/删除历史不变、越权含admin与public、四种PDF状态、完整明细、中文长文多页、附件清单与下载错误。两客户端路径/方法/字段解析契约须真实对应后端。既有审批测试调用必须携有效签字参数，不能通过测试环境关闭业务要求。打印机及微信真机列manual，不冒充已执行；PDF解析及页面渲染检查要真实运行。

## 依赖关系

SIG-05/06/07 → SIG-03/04（HTTP IFC02～07）；SIG-03 → SIG-02 → SIG-01；SIG-04 → SIG-03 的授权数据投影/既有权限、SIG-02 的渲染、业务模型只读。SIG-03 路由层调用 PDF 服务，审批领域 service 不反向导入 PDF。业务回调沿现有注册接口，不新增双向 import。已检查无新增循环依赖。

SIG-03 → SIG-08（首次签字采集业务快照）；SIG-04 → SIG-08的业务投影数据。SIG-08仅依赖业务模型/附件元数据，不反向导入SIG-03/04，故不增加循环。

## 数据迁移

- 仅 approval app：在现有 `0003_approval_steps.py` 之后手写 `0004_approval_signatures.py`，添加动作 nullable signature、blank signed_actor_label、实例 nullable document_snapshot、创建模板 OneToOne/UUID/更新时间。无需数据回填，不新增 accounts app迁移；既有审批全部保留。
- NULL明确代表历史未采集，应用读时依据动作类型判定。迁移不从当下模板推断旧签字。上线后所有新的通过/拒绝立即必签，包括旧在办实例。
- 结构迁移可逆但逆迁移会删除已采集签字及模板，属数据损失，部署回滚优先回旧应用代码并保留新增列/表；禁止仅为回滚版本卸载迁移。数据库变更前按既有策略做可恢复备份，具体由E1制定。

## 受影响的运行单元 / 构建

gunicorn `ocap-backend` 重启；Web `npm.cmd run build -- --base=/ocap/`；小程序 `npm.cmd run build:mp-weixin`。Windows用.cmd避免PowerShell脚本执行策略错误；测试命令使用现有测试配置。无需改nginx监听、端口、Freeark、定时任务或MySQL库。E1需加入字体探针、PDF生成冒烟/页面人工验收、download域名配置核验，不自动执行部署。

实现组织补充：小程序源码现为仓库内平铺目录，新增 `miniprogram/scripts/uni.cjs` 作为原uni CLI命令入口，为子进程设置 `UNI_INPUT_DIR` 为小程序根目录，保留原 `dev:h5`、`dev:mp-weixin`、`build:h5`、`build:mp-weixin` 命令意图。此为使既有平铺布局可直接构建的入口适配，不复制源码、不新增依赖、不升级SDK或改变运行单元；由 `miniprogram/package.json` 引用，实际进程退出码向上传递。

## 领域与外部依赖出处

本次不变更画像P11的微信登录/手机号、短信或邮件SDK。下表新用的是公开uni-app接口，来源为已打开的官方公开文档，按PM本次invocation明确授权查证，非内部/私有API；不以模型记忆推导闭源契约。

| IFC / MOD | 事实 | 出处 |
|---|---|---|
| IFC05/06 | 指定负责人多步决策、模板接入位置、受限查看 | [CODE: backend/apps/approval/services.py:158]、[CODE: backend/apps/approval/services.py:280] |
| IFC02～07 | Bearer认证与普通/管理员主体区分 | [CODE: backend/apps/accounts/authentication.py:7]、[CODE: backend/apps/core/permissions.py:9] |
| IFC10 | createCanvasContext的canvasId及自定义组件实例参数；CanvasContext基本描线/draw | [WEB: https://uniapp.dcloud.net.cn/api/canvas/createCanvasContext.html，2026-12-03]；[WEB: https://uniapp.dcloud.net.cn/api/canvas/CanvasContext.html，2026-12-03] |
| IFC10 | canvas-id唯一、disable-scroll与触摸事件 | [WEB: https://uniapp.dcloud.net.cn/component/canvas.html，2026-12-03] |
| IFC10 / TECH-001 | mounted后组件作用域的createSelectorQuery、in、select、boundingClientRect及exec；回调视口像素left/top/width/height和null防护 | [WEB: https://uniapp.dcloud.io/api/ui/nodes-info，2026-12-03]，PM已亲自核验并记录于phase_status TECH-001；[CODE: miniprogram/components/SignaturePad.vue:62] |
| IFC11 | downloadFile 的 url/header/timeout、HTTP statusCode与tempFilePath；需域名白名单 | [WEB: https://uniapp.dcloud.net.cn/api/request/network-file.html#downloadfile，2026-12-03] |
| IFC11 | openDocument的filePath/fileType=pdf/showMenu；微信支持，H5不保证；saveFile已停止维护不选用 | [WEB: https://uniapp.dcloud.net.cn/api/file/file.html#opendocument，2026-12-03] |
| IFC07 | Pillow PDF append/resolution可用于逐页输出 | [WEB: https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html#pdf，2026-12-03]；本机11.3.0 PdfImagePlugin只读核对 |

查询仅打开通用官方文档，无项目代码、主机、用户数据或凭据外传。开发如需新增表中未覆盖的SDK用法，须补查出处后回流设计，不能猜字段。
