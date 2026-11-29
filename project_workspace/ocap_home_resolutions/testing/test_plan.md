<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-11-29T16:33:02.1218428+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>1.0.0</version>
  <input_files><file>requirements/user_stories.md</file><file>architecture/module_design.md</file><file>development/implementation_plan.md</file><file>development/code_review_report.md</file></input_files>
  <phase>PHASE_07,PHASE_08,PHASE_09</phase>
  <status>APPROVED</status>
</file_header>

# 首页与决议测试计划

## 测试策略

以零新增失败为准。先运行 Vue 单组件单元与 Vue/真实 API 映射集成，再运行真实 Vue Router 旅程及全量 Web 回归。Vitest 2.1.9 + jsdom 在 Windows 开发机运行。Vitest 配置仅为固定天气 HTTPS 端点加载替身。后端用 Django 测试配置和内存 SQLite 验证 Web 与小程序 API 映射及字段。真实 CSS 由 PM 用本地 HTTP 替身和 Chromium 核验，真实天气服务及设备定位权限留给发布后现场检查。

后端完整基线由 PM 以 UTF-8 复跑获得，共 1268 项，1265 通过、1 项既有历史文档回归失败、2 跳过。改动前 Web 归档隔离基线为 66 文件、652 项全部通过。回流后用 PM 的 5 文件专项复跑及真实 Chromium 验证首页深色主题的决议和公告样式，同时核对本轮 Web 全量输出。

## AC 映射

| AC | 用例与层 | 前置及操作 | 预期 |
|---|---|---|---|
| AC-374-01 | UNIT-4200、E2E-4200 | 冻结跨年日期 2025-01-01，打开欢迎卡 | 周一到周日、当天及默认成华区天气，定位无请求 |
| AC-374-02 | UNIT-4201 | 授权后返回模拟经纬度并获取天气 | 经纬度仅传两位小数，显示当前位置、8℃ 和强雷雨 |
| AC-374-03 | UNIT-4202 至 4206 | 拒绝、无支持、超时、无效坐标或无效天气 | 回到成华区，日期仍显示，天气异常提示暂不可用 |
| AC-375-01 至 02 | E2E-4200、PM Chromium | 两个账户项目，触发或移出悬停，键盘聚焦并进入明细 | 单行反馈与导航可用，CSS 选择器与焦点匹配 |
| AC-376-01 至 02 | INT-4200、INT-4201、E2E-4200 | 完整账户、缺账号账户、游客 | 户名账号余额顺序正确，缺号省略，游客无账户明细 |
| AC-377-01 | INT-4200、INT-4204、E2E-4200 | 点击账号及余额，快速切换并乱序返回 | 预选账户和报表请求一致，迟到结果不能覆盖 |
| AC-377-02 | INT-4202、INT-4203 | 无查询、非法查询、停用账户或空列表 | 回落默认账户，空列表不请求报表 |
| AC-378-01 至 02 | INT-4201、E2E-4201 | 4 套及无关联房屋 | 前三条、正确总数、原有明细入口及无房时隐藏 |
| AC-379-01 至 02 | INT-4201、E2E-4201、既有 TC-WEB-916 / TC-INT-889 | 产权业主含 4 条申请与无产权登录态 | 前三条，直达待审批 Tab，无权不请求列表 |
| AC-380-01 至 02 | E2E-4202 至 4205、PM Chromium | 三分区列表有结果与空态 | 正常列表与空态分页不拥挤，间距声明至少 12px |
| AC-381-01 至 02 | E2E-4202 至 4205 | 110 条、三种作用域及 20/50/100 | 上一页、下一页、跳页、改页长及分区切换数据一致 |

新用例在 `frontend/tests/home_resolutions.spec.js`，按 describe 分为 unit、integration、e2e。既有测试更新 TC-WEB-501、TC-WEB-907、TC-WEB-916、TC-INT-889、TC-E2E-913 及角色和三主题用例的旧房屋文案、待办链接断言。

## 数据和不可测项

模拟四套房屋、四条申请、两条启用账户及一条停用账户，三分区各 110 条决议。接口替身覆盖响应两种形态、错误和竞态。测试无线上服务依赖。真实设备定位权限与第三方天气可达性纳入人工检查。jsdom 不计 CSS 像素，真实尺寸引用 PM Chromium 核验。

## 故事覆盖核对

| Must Have US | 已执行用例 | 层 |
|---|---|---|
| US-374 | TC-UNIT-4200 至 4206、TC-E2E-4200 | 单元、旅程 |
| US-375 | TC-E2E-4200、PM Chromium | 旅程 |
| US-376 | TC-INT-4200/4201、TC-E2E-4200 | 集成、旅程 |
| US-377 | TC-INT-4200/4202/4203/4204、TC-E2E-4200 | 集成、旅程 |
| US-378 | TC-INT-4201、TC-E2E-4201 | 集成、旅程 |
| US-379 | TC-INT-4201、TC-E2E-4201 | 集成、旅程 |
| US-380 | TC-E2E-4202 至 4205、PM Chromium | 旅程 |
| US-381 | TC-E2E-4202 至 4205 | 旅程 |
