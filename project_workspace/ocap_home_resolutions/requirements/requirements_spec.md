<file_header>
  <author_agent>requirement-analyst</author_agent>
  <timestamp>2026-11-29T16:06:55.5000909+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>1.0.0</version>
  <input_files><file>phase_status.md</file></input_files>
  <phase>PHASE_01</phase>
  <status>APPROVED</status>
</file_header>

# Web 首页与决议增量需求

## 执行摘要

用户希望首页提供天气、房屋和待处理事项的摘要，财务账户可以直接进入对应报表，三类决议列表便于连续浏览。本次有 8 条功能需求、0 条单列非功能需求。8 项用户明示需求均为 Must Have，Should Have 为 0。功能需求推断比例为 0 ÷ 8 = 0%。可逆的验收细节列于「待确认推断项」。

## 现有系统基线

| 范围 | 现有行为 |
|---|---|
| 欢迎 | 首页已有日期文案、问候与身份信息（`frontend/src/portal/Home.vue:5`）。 |
| 首页卡片 | 管理快捷有三个可点击子入口（`frontend/src/portal/Home.vue:119`）。房屋卡片显示套数并通向房屋身份页（`frontend/src/portal/Home.vue:23`）。 |
| 待我处理 | 仅有待审批同住人申请的产权业主显示此卡（`frontend/src/portal/Home.vue:272`）。「待我审批的同住人申请」为房屋身份页的既有待办入口（`frontend/src/router/index.js:45`），可查看申请人与房屋及提交时间（`frontend/src/portal/units/UnitsReview.vue:5`）。名为「待办」的独立管理菜单只对业委会开放（`frontend/src/layout/menus.js:33`）。 |
| 财务 | 首页只为现有可见账户明细的用户渲染启用账户的户名与余额（`frontend/src/portal/Home.vue:83`）。账务汇总已有可选账号（`backend/apps/ledger/views.py:55`）。报表页已有账户选择、当前账户标记及按账户查看报表（`frontend/src/portal/Reports.vue:60`、`frontend/src/portal/Reports.vue:128`、`frontend/src/portal/Reports.vue:171`）。 |
| 决议 | 「公开决议」「我发起的」「待我表决」共用列表布局（`frontend/src/layout/menus.js:15`、`frontend/src/router/index.js:52`）。已有分页区，尚无每页条数选择（`frontend/src/portal/Resolutions.vue:60`）。公开及我发起的列表按页返回，待我表决返回其现有待表决集合（`backend/apps/resolutions/views.py:83`）。 |

## 功能需求

| ID | 系统应当 | 来源 | 优先级 | 增量类型与前后差异 |
|---|---|---|---|---|
| REQ-FUNC-390 | 欢迎卡显示日历和天气，提供使用当前位置查看天气的入口；定位不可用时，天气地点为「成都市成华区」。 | 原文第 1 项「加上日历和天气信息。天气可以结合gps 位置显示。没有gps 默认显示成都市，成华区天气。」 | Must Have | 变更。日期与问候 → 日历、天气及原有问候身份。 |
| REQ-FUNC-391 | 首页各卡片中有既有或新增操作的卡片入口及条目，悬停时使用接近「快捷管理」的淡色背景反馈。财务卡的账户条目逐行反馈。 | 原文第 2 项「有淡淡的背景颜色表示选中。这个很好。推广到所有卡片中，比如财务公开的两个账户。」 | Must Have | 变更。管理快捷的视觉反馈 → 首页同类可操作卡片或条目统一反馈。 |
| REQ-FUNC-392 | 在首页财务公开卡的账户摘要中，将同一账户已配置的账号显示在户名之后，并放大户名、账号及余额。 | 原文第 3 项「两个账户的户名，后面要显示账号。 账户名，账号和余额的字条太小，再大一些。」 | Must Have | 变更。小号户名和余额 → 更清晰的户名、账号及余额。适用于实际可见账户数。 |
| REQ-FUNC-393 | 从首页点击某账户的账号或余额时，进入现有财务报表页并预选同一账户，该页面随之显示该账户的报表。 | 原文第 4 项「点击账号或者余额，应该跳转到财务公开页面，并且选中所选的账户。」 | Must Have | 变更。指向报表默认账户 → 账户条目指向对应的报表账户。 |
| REQ-FUNC-394 | 「我的房屋」卡显示具体房屋条目的精简信息，并继续提供进入房屋明细的操作。 | 原文第 5 项「首页我的房屋卡片 共X套，点击查看明细，改为显示具体跳狙的摘要。」 | Must Have | 变更。套数及提示 → 真实房屋条目摘要，套数保留在标题。 |
| REQ-FUNC-395 | 「待我处理」卡显示本人待审批同住人申请的具体条目摘要，整卡通向该类待办。 | 原文第 6 项「待我处理 卡片里面也限制带我处理的摘要信息。点击这个卡片就渠道待办页面。」及 `frontend/src/portal/Home.vue:34`。 | Must Have | 变更。只显示计数并进入房屋默认页 → 显示申请摘要并直接进入同住人待审批视图。 |
| REQ-FUNC-396 | 三个决议二级页面的列表末卡与底部分页区留出明确的垂直间隔。 | 原文第 7 项「决议该案和地下分页 的标签距离太近。需要留合理距离。」 | Must Have | 变更。相邻排布 → 列表与分页之间有可见留白。 |
| REQ-FUNC-397 | 三个决议二级页面支持上一页、下一页、页码跳转及每页条数选择，并显示当前页面及总数。翻页和调整条数均作用于当前分区。 | 原文第 8 项「要有分页选项，往前翻页，每页显示几条等等。」 | Must Have | 变更。部分分区可翻页且条数固定 → 三个分区均可翻页及调整每页条数。 |

## 非功能需求

可读性、交互反馈、间距和导航边界纳入对应的功能验收标准。

## 约束

- C-425： 适用页面为 Web 门户。来源为原文第 2 项的鼠标悬停及第 7、8 项的决议二级导航，现有二级导航见 `frontend/src/layout/menus.js:15`。
- C-426： 沿用当前角色能看到的账户、房屋、待审批申请与决议范围。来源为 `frontend/src/portal/Home.vue:97`、`frontend/src/portal/Home.vue:272`、`frontend/src/portal/Home.vue:283` 与 `backend/apps/resolutions/views.py:77`。
- C-427： 保留公开决议现有的进行中优先与分组规则，以及当前各分区的业务筛选口径。来源为 `backend/apps/resolutions/views.py:83` 与 `frontend/src/portal/Resolutions.vue:130`。

## 待确认推断项

以下是已明示需求内的验收默认值。需求条数按功能表统计。

| 需求 | 可逆的验收默认值 | 推断依据 | 可确认人 |
|---|---|---|---|
| REQ-FUNC-390 | 当前日历展示日期与星期。天气显示地点、天气状况和温度。先呈现默认地点，用户主动使用当前位置。失败时显示可识别的天气不可用状态。 | 原文第 1 项允许结合定位，明确提供默认地点。 | PM／用户 |
| REQ-FUNC-392 | 账号缺失时省略账号文本。三项文字相对首页原摘要字号放大；新增账号字号不小于旧户名。 | 账户允许缺少账号（`backend/apps/ledger/models.py:10`）。 | PM／用户 |
| REQ-FUNC-394、REQ-FUNC-395 | 摘要上限各为前三条；房屋至少有房屋标识，待办至少有申请人及申请房屋。 | 原文要求摘要。既有首页待办审批最多预览三条（`frontend/src/portal/Home.vue:73`）。 | PM／用户 |
| REQ-FUNC-395 | 「待办页面」指房屋身份页的同住人待审批视图。 | 首页该卡只统计同住人申请，独立待办菜单面向业委会。 | PM／用户 |
| REQ-FUNC-396、REQ-FUNC-397 | 卡片边界与分页区边界至少间隔 12 CSS 像素；延用现有系统每页 20、50、100 条选项，默认 20 条；改变页大小回第一页。 | 需求要求可视间距及可选条数；既有分页选择见 `frontend/src/shared/PagerBar.vue:36`。 | PM／用户 |

## 开放问题

本阶段采用上表的可逆默认值，各业务入口及权限在现有代码中均可核对。
