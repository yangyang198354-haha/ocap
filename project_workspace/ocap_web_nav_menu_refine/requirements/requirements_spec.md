<file_header>
  <author_agent>requirement-analyst</author_agent>
  <timestamp>2026-12-04T09:55:21+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>2.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/phase_status.md</file></input_files>
  <phase>PHASE_01,PHASE_02</phase>
  <status>APPROVED</status>
</file_header>

# 需求规格说明书 — Web 用户菜单文案与导航顺序细化

## 执行摘要

业务背景（用户原话）："user 登录后右上角我的菜单里面 ，我的身份与房屋，我的认证与申诉，我的同住人申请 都去掉 "我的" 两个字。在系统设置菜单纸上在加一个"隐私保护"， 就是微信登录阅读的那个东西。2. 导航栏菜单顺序要调整一下。依次是 主页，财务公开， 信息公开，业委会决议，投票/调查。"

用户已就 5 项开放问题作出决策（见"决策记录"）。本次共 **7 条功能需求 / 4 条非功能需求 / 2 条约束**。标 `[INFERRED]` 的功能需求 **0 条**，占比 **0%**，低于画像 `inferred_max` 20%。优先级默认规则：用户明确提到的调整项为 Must Have；按此规则 Must Have 7 条、Should Have 0 条。本次改名范围经用户确认覆盖 Web 与小程序两端。

## 现有系统基线（INCREMENTAL）

| 现有能力 | 位置 | 现状摘要 |
|---|---|---|
| Web 一级导航配置 | `frontend/src/layout/menus.js:4-25` | 一级项依次为：主页、业委会决议、投票/调查、财务公开、信息公开 |
| 右上角用户菜单配置 | `frontend/src/layout/menus.js:28-34` | 依次为：个人资料、我的身份与房屋（带同住人待审批角标）、我的认证与申诉、我的同住人申请、系统设置；`PortalUserMenu.vue` 在末尾追加"退出登录" |
| 窄屏"我的"总览页 | `frontend/src/portal/Me.vue:1-13` | 复用 `PORTAL_USER_MENU` 渲染入口列表，与右上角菜单同源 |
| Web 身份相关页面标题/Tab | `frontend/src/portal/units/UnitsIdentity.vue:4`、`:7`；`UnitsApplications.vue:4`；`AppealCenter.vue:4`；`UnitsPick.vue:17` | 页面标题与 Tab 均含"我的"前缀 |
| Web 路由 | `frontend/src/router/index.js:26-32` | 存在 `/me`、`/me/settings`、`/me/profile` 等；**不存在任何隐私页路由** |
| 系统设置页 | `frontend/src/portal/me/MeStyle.vue:3-12` | 仅一个"界面风格"Tab，本次不改动该页 |
| 小程序身份三个 Tab | `miniprogram/utils/menu.js:2-6` | 我的身份与房屋、我的认证与申述（原文如此）、我的同住人申请 |
| 小程序身份面板标题 | `miniprogram/pages/units/components/IdentityPane.vue:18`、`ResidentPane.vue:5`、`AppealPane.vue` | 面板标题含"我的"前缀；`IdentityPane.vue:45` 正文引用"我的同住人申请" |
| 小程序隐私页 | `miniprogram/utils/privacy.js:1-11`、`miniprogram/pages/privacy/index.vue:1-14` | 版本 `2026-12-02`，6 个小节；页面标题"隐私保护指引" |
| 一级导航渲染（宽屏/窄屏共用） | `frontend/src/portal/PortalLayout.vue:126-127` | 侧栏与窄屏抽屉都读取 `visibleMenu(PORTAL_MENU, …)` |
| 窄屏底部 Tab 栏 | `frontend/src/portal/BottomTabBar.vue:21-27` | 独立配置：首页、业委会决议、投票、报销（仅业委会）、我的；不含财务公开/信息公开 |

## 决策记录

| 编号 | 决策项 | 决策值 | 日期 | 来源 | 受影响位置 |
|---|---|---|---|---|---|
| D-001 | 新入口菜单文案 | 「隐私保护指引」 | 2026-12-04 | 用户答复 Q1 | REQ-FUNC-418、US-397 |
| D-002 | 新入口位置 | 用户菜单中与「系统设置」并列，紧随其后；右上角菜单与窄屏"我的"页同源显示 | 2026-12-04 | 用户答复："隐私保护指引在'我的'里面和 系统设置并列" | REQ-FUNC-418、US-397 |
| D-003 | 隐私页内容来源 | 复用小程序现有 6 小节与版本号 `2026-12-02` | 2026-12-04 | 用户答复 Q3 | REQ-FUNC-419、REQ-NFUNC-093 |
| D-004 | 去掉"我的"的范围 | Web 与小程序一起改（用户菜单、Web 页面标题/Tab、小程序入口与面板标题） | 2026-12-04 | 用户答复 Q4 | REQ-FUNC-415~417、421 |
| D-005 | 新入口可见范围 | 所有已登录用户（与"系统设置"一致） | 2026-12-04 | 按 D-002 的并列关系推定，用户未提出例外 | REQ-FUNC-418 |

## 功能需求

| ID | 描述（系统应当…） | 来源 | 优先级 | 增量类型 | 备注 |
|---|---|---|---|---|---|
| REQ-FUNC-415 | 「我的身份与房屋」在以下位置统一显示为「身份与房屋」：右上角用户菜单、窄屏"我的"页入口、该页页面标题与身份 Tab；目标地址 `/units` 与同住人待审批数字角标行为不变 | 用户原话"D-004"；`frontend/src/layout/menus.js:30`、`frontend/src/portal/Me.vue:7`、`frontend/src/portal/units/UnitsIdentity.vue:4,7` | Must Have | 变更 | 变更前「我的身份与房屋」→ 变更后「身份与房屋」 |
| REQ-FUNC-416 | 「我的认证与申诉」在以下位置统一显示为「认证与申诉」：右上角用户菜单、窄屏"我的"页入口、认证与申诉页页面标题；目标地址 `/units/appeal` 不变 | 用户原话"D-004"；`frontend/src/layout/menus.js:31`、`frontend/src/portal/units/AppealCenter.vue:4` | Must Have | 变更 | 变更前「我的认证与申诉」→ 变更后「认证与申诉」 |
| REQ-FUNC-417 | 「我的同住人申请」在以下位置统一显示为「同住人申请」：右上角用户菜单、窄屏"我的"页入口、同住人申请页页面标题，以及身份页中指向该入口的正文引用；目标地址 `/units/applications` 不变 | 用户原话"D-004"；`frontend/src/layout/menus.js:32`、`frontend/src/portal/units/UnitsApplications.vue:4`、`frontend/src/portal/units/UnitsPick.vue:17` | Must Have | 变更 | 变更前「我的同住人申请」→ 变更后「同住人申请」 |
| REQ-FUNC-418 | 右上角用户菜单在「系统设置」之后新增入口「隐私保护指引」，点击后进入隐私保护页；窄屏"我的"页同步显示同一入口；该入口对所有已登录用户可见，位于「退出登录」分隔线之上 | 用户原话"在系统设置…加一个隐私保护"；D-001、D-002、D-005；`frontend/src/layout/menus.js:33`、`frontend/src/portal/Me.vue:7` | Must Have | 新增 | 文案取「隐私保护指引」，与小程序一致 |
| REQ-FUNC-419 | 提供 Web 隐私保护页，展示微信登录时需要阅读的《隐私保护指引》：页面显示标题、版本号 `2026-12-02` 与 6 个小节，内容与小程序隐私页一致；页面为只读展示，不提供编辑 | 用户原话"就是微信登录阅读的那个东西"；D-003；`miniprogram/utils/privacy.js:1-11`、`miniprogram/pages/privacy/index.vue:3-13` | Must Have | 新增 | 小节：一、账号与登录；二、您主动提供的信息；三、设备权限与第三方服务；四、登录状态与本地存储；五、查看、更正与注销；六、指引更新与隐私反馈 |
| REQ-FUNC-420 | Web 一级导航按「主页、财务公开、信息公开、业委会决议、投票/调查」的顺序显示；宽屏侧栏与窄屏抽屉使用相同顺序；各一级项的二级项内容与目标地址不变 | 用户原话"导航栏菜单顺序要调整一下。依次是 主页，财务公开， 信息公开，业委会决议，投票/调查"；`frontend/src/layout/menus.js:4-25`、`frontend/src/portal/PortalLayout.vue:126-127` | Must Have | 变更 | 变更前「主页、业委会决议、投票/调查、财务公开、信息公开」→ 变更后「主页、财务公开、信息公开、业委会决议、投票/调查」 |
| REQ-FUNC-421 | 小程序身份区域的三个 Tab 与对应面板标题同步去掉"我的"前缀：「身份与房屋」「认证与申诉」「同住人申请」；现有「我的认证与申述」一并更正为「认证与申诉」；页面内引用该入口的正文同步更新；Tab 顺序、面板内容与交互不变 | 用户答复 D-004；`miniprogram/utils/menu.js:2-6`、`miniprogram/pages/units/components/IdentityPane.vue:18,45`、`ResidentPane.vue:5`、`AppealPane.vue` | Must Have | 变更 | 变更前「我的身份与房屋 / 我的认证与申述 / 我的同住人申请」→ 变更后「身份与房屋 / 认证与申诉 / 同住人申请」 |

## 非功能需求

| ID | 描述（系统应当…） | 来源 | 优先级 | 增量类型 | 备注 |
|---|---|---|---|---|---|
| REQ-NFUNC-091 | 既有地址与跳转行为保持不变：`/units`、`/units/appeal`、`/units/applications`、`/me/settings` 以及一级项的二级地址继续可直达并正确高亮；旧书签不因本次文案与顺序调整失效 | `frontend/src/router/index.js:26-32`、`frontend/src/layout/menus.js:6-24` | Must Have | 继承 | 本次不删除、不改写任何既有路由 |
| REQ-NFUNC-092 | 导航顺序与用户菜单文案保持单一来源：宽屏侧栏、窄屏抽屉、右上角菜单与窄屏"我的"页渲染出的顺序和文案完全一致 | `frontend/src/layout/menus.js:1-2`、`frontend/src/portal/PortalLayout.vue:126`、`frontend/src/portal/PortalUserMenu.vue:20`、`frontend/src/portal/Me.vue:7` | Must Have | 继承 | 可断言：同一配置驱动多处渲染 |
| REQ-NFUNC-093 | 隐私页内容与小程序隐私页保持一致：6 个小节标题逐字相同，版本号显示 `2026-12-02`；今后任一端更新指引时两端需同步更新 | `miniprogram/utils/privacy.js:1-11`、`backend/apps/accounts/views.py:69-71` | Must Have | 新增 | 已由 D-003 确认复用 |
| REQ-NFUNC-094 | 隐私页可访问性与现有受保护页面一致：未登录用户直接访问隐私页地址时被引导到登录页（并保留登录后返回目标），登录后可正常阅读；窄屏下正文换行、不出现横向滚动 | `frontend/src/router/index.js:26-32`、`miniprogram/pages/privacy/index.vue:23` | Should Have | 新增 | 未登录处理与现有受保护路由一致 |

## 约束

| ID | 描述 | 来源 |
|---|---|---|
| C-100 | Web 与小程序展示的隐私指引文案保持同一版本（当前 `2026-12-02`）；同一版本号不得对应两套内容 | `miniprogram/utils/privacy.js:1`、`backend/apps/accounts/views.py:69-71` |
| C-101 | 本次为展示层调整：不新增后端接口、不改数据库、不改变登录鉴权与权限判定；隐私内容为只读展示 | 用户原话"就是微信登录阅读的那个东西"；现有 Web 端无隐私内容接口 |

## 超出范围

- 窄屏底部 Tab 栏（首页、业委会决议、投票、报销、我的）：其项目集合与一级导航不同，本次不调整其顺序与内容（`frontend/src/portal/BottomTabBar.vue:21-27`）。
- 系统设置页（`/me/settings`）的新增 Tab 或内容：经 D-002 确认，隐私入口放在"我的"菜单中与系统设置并列，不放入设置页内部。
- Web 登录页新增隐私勾选/同意控件：用户本轮只要求可阅读入口，未要求登录时必须勾选。
- 隐私指引条款本身的增删或版本升级；小程序隐私页现有标题与内容不变。
- 其他含"我的"字样的页面（如"我的申诉"子 Tab、"我的"总览页标题）：本次仅覆盖上述 3 个入口及其对应标题，除非用户另行提出。

## 待确认推断项

无。原 2 条 `[INFERRED]`（入口位置、隐私内容来源）已由用户决策 D-002、D-003 确认。

## 开放问题（已全部结论）

| ID | 问题 | 结论 |
|---|---|---|
| Q1 | 新入口文案用「隐私保护」还是「隐私保护指引」？ | 已定：D-001 采用「隐私保护指引」。原分析：与小程序文案一致，避免同一功能两个名称。 |
| Q2 | 「隐私保护」入口位置？ | 已定：D-002 放在用户菜单中与「系统设置」并列（紧随其后），右上角菜单与窄屏"我的"页同源显示。已评估未采纳：放在系统设置页内部（用户先选后改）、放在系统设置之前。 |
| Q3 | 隐私页内容来源？ | 已定：D-003 复用小程序现有 6 小节与版本号 `2026-12-02`。已评估未采纳：Web 单独维护内容、后端提供内容接口。 |
| Q4 | 去掉"我的"的范围？ | 已定：D-004 Web 与小程序一起改，覆盖用户菜单、Web 页面标题/Tab、小程序 Tab 与面板标题。 |
| Q5 | 「隐私保护指引」入口可见范围？ | 已定：D-005 所有已登录用户可见，与「系统设置」一致。 |
