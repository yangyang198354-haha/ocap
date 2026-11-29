<file_header>
  <author_agent>software-developer</author_agent>
  <timestamp>2026-11-29T16:30:05.0931112+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>2.0.0</version>
  <input_files><file>requirements/user_stories.md</file><file>architecture/architecture_design.md</file><file>architecture/module_design.md</file><file>architecture/tech_stack.md</file><file>testing/e2e_test_report.md</file></input_files>
  <phase>PHASE_05</phase>
  <status>APPROVED</status>
</file_header>

# Web 首页与决议实现计划

## 实现概览

5 个模块，6 个 Web 产品文件。先完成独立欢迎组件与分页组合函数，再接入首页、报表与决议列表。回流修复涉及首页与既有深色主题样式。

| 序号 | 模块 | 文件 | 新建或修改 | 前置 | 复杂度 | 改动 | 状态 |
|---|---|---|---|---|---|---|---|
| 1 | MOD-233 | `frontend/src/portal/HomeWeather.vue` | 新建 | 无 | M | 当前周、成华区天气及可选定位 | DONE |
| 2 | MOD-237 | `frontend/src/shared/usePaging.js` | 修改 | 无 | M | 数组分页兼容、旧请求保护 | DONE |
| 3 | MOD-234 | `frontend/src/portal/Home.vue` | 修改 | MOD-233 | M | 房屋、待办、账户摘要及交互 | DONE |
| 4 | MOD-235 | `frontend/src/portal/Reports.vue` | 修改 | MOD-237 | M | 账户预选及列表加载 | DONE |
| 5 | MOD-236 | `frontend/src/portal/Resolutions.vue` | 修改 | MOD-237 | L | 各分区分页选项及间距 | DONE |
| 6 | MOD-234 | `frontend/src/theme/dark-surfaces.css` | 修改 | 首页链接结构 | L | 修复 DEF-4200，恢复深色主题的决议与公告行布局及标题折行 | DONE |

## 需求追溯

| 故事 | 验收标准 | 实现位置 | 状态 | 说明 |
|---|---|---|---|---|
| US-374 | AC-374-01 | `Home.vue:18`、`HomeWeather.vue` 的日历和 `onMounted` | DONE | 标注当日，加载成华区温度和状况。 |
| US-374 | AC-374-02 | `HomeWeather.vue:useCurrentLocation` | DONE | 授权后按近似坐标取天气，成功才切换地点与数值。 |
| US-374 | AC-374-03 | `HomeWeather.vue:useCurrentLocation`、`fetchCurrentWeather` | DONE | 定位失败回落默认天气，天气异常保留日期和问候。 |
| US-375 | AC-375-01 | `Home.vue` 的 `.home-action` 与整卡悬停规则 | DONE | 交互组件统一浅色高亮，账户逐行响应。 |
| US-375 | AC-375-02 | `Home.vue` 的原生链接及 `.home-action` 状态 | DONE | 移出还原，静态区保留原行为。 |
| US-376 | AC-376-01 | `Home.vue` 的 `.home-account-row` 及对应样式 | DONE | 户名、账号和余额的最小字号分别为 17、15、18 px。 |
| US-376 | AC-376-02 | `Home.vue` 的 `.home-account-list` | DONE | 缺账号省略字段，游客不渲染行级明细。 |
| US-377 | AC-377-01 | `Home.vue` 的账户链接、`Reports.vue:syncSelectedAccount` | DONE | 用内部 ID 预选并按同一账户加载列表和详情。 |
| US-377 | AC-377-02 | `Reports.vue:loadAccounts`、`syncSelectedAccount` | DONE | 跳过停用账户，非法 ID 回落默认或第一个启用账户。 |
| US-378 | AC-378-01 | `Home.vue` 的房屋卡与 `unitRows` | DONE | 保留总数与明细入口，展示前三条已授权房屋。 |
| US-378 | AC-378-02 | `Home.vue:bodyModules` | DONE | 沿用无房屋时隐藏卡片的规则。 |
| US-379 | AC-379-01 | `Home.vue:loadReviewItems`、`taskModules`、待处理卡链接 | DONE | 展示前三条申请人及房屋，整卡直达待审批页签。 |
| US-379 | AC-379-02 | `Home.vue:taskModules` 与初始化逻辑 | DONE | 只为产权业主且有待审批计数时加载摘要。 |
| US-380 | AC-380-01 | `Resolutions.vue` 的 `.res-pagination` | DONE | 决议末卡以下留出 16 px 分页上间距。 |
| US-380 | AC-380-02 | `Resolutions.vue` 的空态与 `.res-pagination` | DONE | 空态保持相同留白，窄屏分页部分可换行。 |
| US-381 | AC-381-01 | `Resolutions.vue:gotoPage`、`changePageSize`、`usePaging.js:load` | DONE | 三种分区均沿用 PagerBar，数组/服务端两种响应正确分页。 |
| US-381 | AC-381-02 | `Resolutions.vue` 的 `watch(scope)`、`usePaging.js:clear` | DONE | 分区变化回第 1 页，作废旧请求，空态保留每页条数选择。 |

## 迁移

本次仅修改 Web 客户端，无数据迁移。

## 架构偏差

无。

## 开放问题

- [ASSUMPTION] 当前周按浏览器本地日期在进入首页时生成。定位保持显式触发。
- 目标环境访问天气端点的可用性与实际浏览器授权需要现场验证。本地自动化验证使用替身。
