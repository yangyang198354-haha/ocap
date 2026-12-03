<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-03T12:54:47+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>1.0.0</version>
  <input_files><file>requirements/requirements_spec.md</file><file>requirements/user_stories.md</file></input_files>
  <phase>PHASE_03</phase>
  <status>APPROVED</status>
</file_header>

# 审批签字增量架构

## 架构概览

在既有 Django 审批引擎、Vue Web 和 uni-app 小程序内扩展；指定负责人审批统一强制签字，不增加独立签章服务。用户已确认 Q1～Q6=A，需求和故事文件头 1.0.0 APPROVED 为本设计输入；正文遗留“DRAFT/0.2.0”说明不改变文件头批准状态。

新增三个后端能力：校验与渲染手写笔画、保存一份本人模板、从受限审批数据生成 PDF。客户端统一展示单据/动作/步骤、手写或选择模板、本人确认，再提交。签字副本与审批动作、步骤推进及业务回调处于同一个数据库事务，模板仅为以后输入的便利来源，不能反向改变历史签字（REQ-NFUNC-086/087）。

范围包含 `resolution`、`claim` 的报销/借款/结算、`income_sheet`、`historical_expense_batch`。分别核实于 `backend/apps/approval/models.py:5`、`backend/apps/claims/models.py:7`、`backend/apps/income/views.py:375`、`backend/apps/ledger/historical.py:232`。半数表决仍走现有投票路径，签字不改变 ANY/ALL 规则（现有 `approval/services.py:165`、`:187`）。

## 部署视图

| 组件 | 运行单元 | 本次影响 | 环境 |
|---|---|---|---|
| Django 审批/模板/PDF | 既有 gunicorn / systemd `ocap-backend` | approval app 手写迁移，更新代码后重启；中文字体预检 | 画像 P7 树莓派测试环境 |
| Vue Web | 既有 Vite 静态产物/nginx | 重构建 Web 并替换静态产物 | 同一测试环境 |
| 微信小程序 | 既有 uni-app 微信构建 | 重构建并经原发布渠道验证/发布 | 微信小程序运行端；不属于服务器 tar 部署 |

不新增数据库、队列、容器或后台定时任务。本轮设计不授权部署。

## ADR

### ADR-SIG-01：用受限笔画数据保存签字及不可变审批副本

- Status: Proposed
- Type: decision
- Context: REQ-FUNC-399～402、REQ-NFUNC-085～087；已有 `ApprovalAction` 存操作者/时间/步骤而无签字（`approval/models.py:92`），账户 `signature` 为文字个性签名（`accounts/models.py:31`）。
- Options: A，上传 PNG 并新增受限存储及文件生命周期；跨端可显示，但需要空白像素检测、文件授权及事务外清理。B，保存有限规范化坐标笔画，服务端确定性渲染；仅数据库事务，易复制与校验，但需两端各提供画布适配且不是手写识别。[ESTIMATE] B 的失败路径少于 A。
- Decision: B。单份模板在 approval app，动作保存独立完整笔画副本及当时签字人显示名；签字预览由服务端生成 PNG data URL，仅放入已授权响应，绝不暴露静态签字 URL。
- Consequences: 正向，模板替换/删除与历史解耦、无任意图片/URL输入、无第三方图片存储。负向，需要明确笔画上限和空白判定，客户端不得把个性签名当手写签字。

### ADR-SIG-02：强制签字事务与步骤/模板并发保护

- Status: Proposed
- Type: constraint-driven
- Context: REQ-FUNC-398/400/401、C-429/430；`approval/services.py:158`～`:198` 已有实例/步骤锁、资格及重复操作检查；当前业务回调在原事务之后执行，须纳入本次完整事务。
- Excluded: 仅前端必填可被旧客户端绕过；先改审批后存签字会产生未签成功动作；静默复用模板与逐次确认要求冲突。
- Decision: 现有 `decide` 服务层统一要求 `signature_confirmed=true`、预览时的 `step_order`、新画笔画或本人模板版本二选一。先按现有规则鉴权，再检查上下文和签字，事务内完成动作签字快照、步骤/实例变更及相应业务回调。模板管理和复用均先锁本人 User 行，再锁实例/步骤，避免首次保存无行可锁与并发模板替换问题。
- Consequences: 正向，无新审批无签字旁路、同人跨步不被过期请求误处理。负向，原审批调用及测试夹具需补签字参数；回调错误回滚整个动作，客户端需处理结果不明而不能自动重发。

### ADR-SIG-03：沿用 Pillow 生成可打印的中文 A4 PDF

- Status: Proposed
- Type: decision
- Context: REQ-FUNC-403/404；已有 Pillow 依赖 `backend/requirements.txt:10`；资源受限的既有测试服务器。
- Options: A，增加 ReportLab/浏览器打印服务；可选中文字，但新增安装及部署依赖。B，Pillow 绘制正文、明细、签字和页码为 A4 页面，再输出 PDF；无需新增产品依赖，代价是栅格 PDF、正文不可选中复制。
- Decision: B。200 dpi 白底黑字，按实际字宽断行与分页；审批人/动作/签字作为不可分割块，超长意见先分页文字再保留签字块。逐页写入私有临时 PDF 并关闭页面图像，不把全部 RGB 页放内存。Pillow 官方文档公开说明 PDF append 和 resolution 参数；本机 Pillow 11.3.0 驱动也已只读核对支持 append。
- Consequences: 正向，跨端取得同一服务端文件、签字与正文稳定可打印。负向，需要可用中文字体；优先配置 `APPROVAL_PDF_FONT_PATH`，再检查已存在的系统 CJK 字体，缺失返回明确 503，绝不降级成缺字乱码。大单导出时间和临时磁盘量须在部署预检及测试中记录。[ESTIMATE] 单页 RGB 缓冲约 12 MB。
- Source: [Pillow PDF 文档](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html#pdf)，访问 2026-12-03；不以页面当前版本替换仓库依赖版本。

### ADR-SIG-04：复用审批详情与统一认证下载

- Status: Proposed
- Type: constraint-driven
- Context: REQ-FUNC-402～404、REQ-NFUNC-085；`ApprovalEngine.can_view` 已处理活动管理员、发起人和实例审批人（`approval/services.py:280`），两端 API 使用 Bearer（`frontend/src/shared/http.js:24`、`miniprogram/utils/http.js:50`）。
- Excluded: 匿名下载 URL、URL query token、公开决议直接附带签字均违反确认权限；在小程序首页直接无上下文审批会绕过签字。
- Decision: 只在审批详情端点/受限 PDF 端点提供签字。Web 将认证 Blob 下载和打印入口放进复用时间线；各业务单据新增可达时间线入口。小程序首页同意/拒绝导航至审批详情并带动作意图，由详情再次确认。模板管理放在个人资料和签字界面；小程序下载使用认证 header，确认 HTTP 200 后打开 PDF，明确“打开/保存后打印”，不提示“已打印”。
- Consequences: 正向，所有审批入口满足相同交互和访问边界。负向，小程序首页多一次进入详情；文件离开应用后不能撤销用户已经下载的副本。

## 开放问题 / ASSUMPTION

- 无阻断性业务问题；Q1～Q6 已解决。不新增认证签章、手写识别、附件合并或退回流程。
- 部署前须验证测试机存在可用于中文输出的字体；本机 Windows 已只读确认 `msyh.ttc`、`simsun.ttc` 存在。Linux 字体候选路径不等于已安装事实，须预检；若缺失由部署计划给出安装/配置步骤及授权边界。
- Web 浏览器打印对话框和微信真机手写、文件菜单属于人工验证，自动化不得伪报已打印。PDF 渲染输出需用实际 PDF 解析器及页面 PNG 复核；工具可用性不能成为产品运行依赖。
