<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-11-29T16:10:31.9759681+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>1.0.0</version>
  <input_files><file>requirements/requirements_spec.md</file><file>requirements/user_stories.md</file></input_files>
  <phase>PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

# Web 首页与决议技术栈

## 技术选型

| 类别 | 技术 | 版本与出处 | 类型 | 理由 / 关联需求 |
|---|---|---|---|---|
| 前端 | Vue、Vue Router | `^3.5.13`、`^4.4.5`（`frontend/package.json:23`） | 沿用 | 组件、状态和深链接 / REQ-FUNC-390 至 397 |
| 交互 | Element Plus、项目主题变量 | `^2.8.7`（`frontend/package.json:21`），已有 `PagerBar` 和管理快捷样式 | 沿用 | 翻页、焦点和界面反馈 / REQ-FUNC-391、396、397 |
| 天气 | Open-Meteo 当前天气 / 浏览器 Fetch、Geolocation | 公开端点 `/v1/forecast`；浏览器原生接口随运行环境发布。 [WEB: https://open-meteo.com/en/docs，访问日期 2026-11-29] [WEB: https://developer.mozilla.org/en-US/docs/Web/API/Geolocation/getCurrentPosition，访问日期 2026-11-29] | 新增外部数据访问 | 取得真实天气，支持固定地区与可选定位 / REQ-FUNC-390 |
| 构建与测试 | Vite、Vitest、Vue Test Utils | `^6.0.1`、`^2.1.9`、`^2.4.6`（`frontend/package.json:28`） | 沿用 | 构建及回归、mock 天气与现有契约 |
| 运行与发布 | 现有 CI 与 Web 静态目录 | 项目画像 P7、`.github/workflows/ci.yml:51` | 沿用 | 现有 GitHub Actions 与树莓派测试环境 |

无新增 npm 依赖。天气数据采用 CC BY 4.0；免费 API 适用于满足服务条款的非商业使用，并有供应商限频。 [WEB: https://open-meteo.com/en/terms，访问日期 2026-11-29]

## 技术风险

| 级别 | 风险 | 缓解 |
|---|---|---|
| Medium | 浏览器无法定位、天气服务网络不可达或返回不完整 | 成华区先加载，位置和网络请求设超时，缺失天气显示独立状态；业务卡列表单独加载。定位只在明确操作后进行。 |
| Medium | 报表、决议短时间内切换使请求与当前页面不匹配 | 账户先校验再筛选；分页请求保留参数快照，仅接受最新响应，过期时保留当前页状态。 |
| Low | 待我表决数组下载量随个人待办数增长 | 只分割现有完成权限过滤的结果；保持接口兼容性，后续有数据量证据再调整传输分页。 |
| Low | 天气用例意外连接外部数据源 | Vitest 在整个挂载环境拦截天气 URL，独立场景 mock 响应和定位，保留真实网络禁用。 |
