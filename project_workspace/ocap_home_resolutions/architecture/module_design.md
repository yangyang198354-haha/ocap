<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-11-29T16:10:31.9759681+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>1.0.0</version>
  <input_files><file>requirements/requirements_spec.md</file><file>requirements/user_stories.md</file></input_files>
  <phase>PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

# Web 首页与决议模块

## 模块总览

| 模块 | 实施文件 | 职责 | 覆盖需求 / 故事 | 依赖 |
|---|---|---|---|---|
| MOD-233 欢迎卡日历天气 | 新建 `frontend/src/portal/HomeWeather.vue` | 当周日期、当前天气、位置授权与降级 | REQ-FUNC-390 / US-374 | 浏览器日期、Geolocation、Fetch 与天气服务 |
| MOD-234 首页摘要和导航 | 修改 `frontend/src/portal/Home.vue` | 组装欢迎卡、统一交互浅底色、展示房屋/待办/账户摘要并导航 | REQ-FUNC-390 至 395 / US-374 至 379 | MOD-233、既有认证/API、Vue Router |
| MOD-235 报表账户预选 | 修改 `frontend/src/portal/Reports.vue` | 从授权账户中预选并按账户加载报表 | REQ-FUNC-393 / US-377 | MOD-237、既有账户与报表 API |
| MOD-236 决议分区与分页区 | 修改 `frontend/src/portal/Resolutions.vue` | 排布和控制三个分区的分页 | REQ-FUNC-396、397 / US-380、381 | MOD-237、既有 PagerBar 与决议 API |
| MOD-237 分页状态 | 修改 `frontend/src/shared/usePaging.js` | 适配数组分页、隔离过期响应 | REQ-FUNC-393、397 / US-377、381 | Vue |

## MOD-233 欢迎卡日历天气

**IFC-458** `HomeWeather: DefineComponent`。不需父组件传身份或地点。归一化状态 `{label: string, status: 'loading' | 'ready' | 'unavailable', temperature?: number, condition?: string}`。在日期旁展示当周七天，今天用 `aria-current="date"` 或同等语义。用日期运算正确跨月和跨年，沿用浏览器日期语境。天气用独立区域和状态，保留日历、问候、身份的可读性。

**IFC-459** `fetchCurrentWeather(coords: {latitude: number; longitude: number}, signal?: AbortSignal): Promise<{temperature: number; condition: string}>`。请求 `GET https://api.open-meteo.com/v1/forecast`，`latitude` / `longitude` 是范围为 ±90 / ±180 的有限数值，`current=temperature_2m,weather_code`，温度采用摄氏度。默认坐标 `(30.6624, 104.0991)`，标记「成都市成华区」。HTTP 200 解析 `current.temperature_2m` 及 `current.weather_code`；代码按 WMO 表本地化，未知代码允许显示「天气状况未知」，无有效温度进入「天气暂不可用」。对请求设有限超时（例如 5 秒），卸载或新请求时取消/忽略旧结果。公开天气接口无需认证，使用原生 Fetch、`credentials: 'omit'` 和 `referrerPolicy: 'no-referrer'`；HTTP 非成功、超时、网络或 JSON 错误统一由组件降级。显示「天气数据：Open-Meteo」来源链接。 [WEB: https://open-meteo.com/en/docs，访问日期 2026-11-29] [WEB: https://open-meteo.com/en/terms，访问日期 2026-11-29] [WEB: https://mapcarta.com/25631526，访问日期 2026-11-29]

**IFC-460** `useCurrentLocation(): Promise<void>`。用户点击后按 `navigator.geolocation.getCurrentPosition` 权限流程单次定位，使用低精度选项和有限超时（例如 5 秒）。授权后验证并舍入到两位小数，向 IFC-459 提交；仅在该天气返回成功时同次提交「当前位置」及对应数据。浏览器不支持、拒绝、定位超时、坐标无效或定位天气请求失败时继续显示/尝试加载默认地区天气。不做反向地理编码，不持久化坐标；重复触发由按钮禁用或同代请求隔离保护。 [WEB: https://developer.mozilla.org/en-US/docs/Web/API/Geolocation/getCurrentPosition，访问日期 2026-11-29]

## MOD-234 首页摘要与导航

**IFC-461** 首页展示数据契约为 `UnitSummary[]`、`ReviewSummary[]`、`AccountSummary[]`。最小字段为：

- `UnitSummary = {unit_id: number; specific_part: string; role_label?: string; unit_type_label?: string; area_display?: string}`，从 `auth.me.identities.units` 读取已认证单位的前 3 条，沿用服务的自然顺序，标题继续显示完整数据的套数。主要标识为 `specific_part`，可带类型、面积和身份补充。 [CODE: backend/apps/identity/services.py:26]
- `ReviewSummary = {id: number; unit: {unit_id: number; specific_part: string}; applicant_name?: string; applicant?: {nickname?: string}; created_at: string}`。沿用 `meApi.housing()` 返回的 `pending_review_count` 计算可见性。仅产权业主且计数大于 0 时通过 `unitApi.residentApplicationsToReview()` 调用 `GET /api/v1/resident-applications/to-review`，200 返回按创建时间排序的已授权待审批集合。取前 3 条展示申请人（优先昵称，补用已授权姓名）、房屋及可选提交日期。HTTP 无输入参数，既有 `IsMember` 认证，服务器按当前用户产权限制结果；请求失败保留已知计数和待办入口。展示不使用手机号或账号编号。 [CODE: frontend/src/shared/api.js:60] [CODE: backend/apps/residency/urls.py:27] [CODE: backend/apps/residency/views.py:514]
- `AccountSummary = {id: number; name: string; account_no: string; balance: string; is_default: boolean; status: string}`。沿用 `GET /api/v1/ledger/accounts/summary?status=ENABLED&recent=0`，200 返回 `{total_balance: string; accounts: AccountSummary[]}`，授权为既有 `IsMember`。服务校正 `status` 和 `recent`；请求失败沿用原重试。保持 `!auth.isGuest` 展示条件。账户项标题顺序为户名、账号、余额，缺号省略账号；三项字号清晰上调，较长名称和编号允许自然换行，余额可完整读取。 [CODE: frontend/src/portal/Home.vue:97] [CODE: frontend/src/shared/api.js:158] [CODE: backend/apps/ledger/views.py:41]
- `GET /api/v1/me` 与 `GET /api/v1/me/housing` 沿用 `IsMember`，无新增请求参数或字段。前者返回 `identities.units`，后者提供 `pending_review_count: number`。 [CODE: frontend/src/shared/api.js:21] [CODE: backend/apps/residency/views.py:82]

**IFC-462** `{path: '/reports', query: {account_id: string}}` 用已经展示账户的正整数 ID 构造。账号、余额与户名属于同一块原生链接。防止触发外层既有的默认报表跳转。房屋卡保留 `/units`；待我处理整块用单个原生链接语义导航 `{path: '/units', query: {tab: 'review'}}`，子项无重复导航。既有审核页仍根据产权控制可见性。所有首页可导航条目支持浅色悬停与 `:focus-visible`，共用 `--surface-tint` 的视觉口径，静态卡内容不绑定新动作。从键盘可按自然焦点顺序找到同一入口。 [CODE: frontend/src/portal/Home.vue:482] [CODE: frontend/src/portal/Units.vue:30] [CODE: frontend/src/router/index.js:46]

## MOD-235 报表账户预选

**IFC-463** `requestedAccountId: string | null | (string | null)[] | undefined` 来自 `route.query.account_id`。仅当参数为单一十进制正整数并精确匹配当前启用账户列表中某个 ID 时采纳。缺失、格式错误、停用、未知 ID 或空集合按既有默认账户、第一项、无选择顺序回退。首次、同路由查询变化、账户列表刷新时根据已收到的授权账户数据同步；原有手动选账户需要立即生效并与 URL 所表示的选择相容。仅在选中有效账户后请求报表，切账户回第一页并清除旧账户数据或进入加载态，列表与详情保持同账户。旧请求无权覆盖当前选择。

**IFC-464** `ledgerApi.reports(params: {account_id: number; page: number; page_size: number; period_type?: string}): Promise<Page<ReportSummary>>`，沿用 `GET /api/v1/ledger/reports` 及 `IsMember`。有效请求返回 200 和已有分页对象；不合法账户 ID 维持服务器既有 400，未知账户维持 404。账户初始化使用同 IFC-461 汇总接口与 `recent=10`。 [CODE: frontend/src/shared/api.js:149] [CODE: backend/apps/ledger/urls.py:10] [CODE: backend/apps/ledger/views.py:169]

## MOD-236 决议分区与分页区

**IFC-465** `ResolutionScope = 'public' | 'mine' | 'todo'`。既有三个路由均传 `section: ResolutionScope` 给页面。 `GET /api/v1/resolutions?scope=<scope>&page=<number>&page_size=<number>` 沿用 `IsMember`。200 响应在公开和我发起分区是 `Page<ResolutionListItem>`（`Page<T> = {count: number; page: number; page_size: number; results: T[]}`），待我表决返回 `ResolutionListItem[]`，由前端从全量结果取页；数组总数取完整数组长度。仅在合法三分区间切换，页码正整，页大小采用 20、50、100，服务器上限 100。保留公开进行中优先排序及页内分组和待表决资格过滤。 [CODE: frontend/src/router/index.js:52] [CODE: frontend/src/shared/api.js:78] [CODE: backend/apps/resolutions/urls.py:9] [CODE: backend/apps/resolutions/views.py:74] [CODE: backend/apps/core/serializers.py:4]

**IFC-466** `PagerBar` 使用既有 `total: number`、`page: number`、`pageSize: number`、`sizable: true`，事件 `change(page: number)` 和 `update:pageSize(size: number)`。三分区共用布局；分页区与末卡或空态留出至少 12 CSS 像素，窄屏分页区可换行。分区或每页条数变化回第一页；同一分区翻页保持条数；单页和空列表仍显示总数与条数选择，隐藏越界按钮。 [CODE: frontend/src/shared/PagerBar.vue:4] [CODE: frontend/src/portal/Resolutions.vue:60]

## MOD-237 分页状态

**IFC-467** `usePaging<T>(opts: {fetch: (params: PagingParams) => Promise<Page<T> | T[]>; filters?: MaybeRef<Record<string, unknown>>; pageSize?: number; paginateArrays?: boolean}): PagingState<T>`。 `PagingParams = {page: number; page_size: number} & Record<string, unknown>`，保留 `items`、`total`、`page`、`pageSize`、`loading` 和 `reload()`、`goto(page: number)`、`resetAndLoad()`、`setPageSize(size: number)` 等入口。只有显式打开 `paginateArrays` 的数组结果按发起时页码和页大小截取，分页对象直接使用结果；默认数组调用方仍接收完整数据。异步响应以最新发起请求为准，同时保护加载态及旧失败提示。只清除确有旧分区或旧账户的展示，翻页保留其他页面既有行为。 [CODE: frontend/src/shared/usePaging.js:4]

## 需求覆盖表

| REQ | US | MOD |
|---|---|---|
| REQ-FUNC-390 | US-374 | MOD-233、234 |
| REQ-FUNC-391 | US-375 | MOD-234 |
| REQ-FUNC-392 | US-376 | MOD-234 |
| REQ-FUNC-393 | US-377 | MOD-234、235、237 |
| REQ-FUNC-394 | US-378 | MOD-234 |
| REQ-FUNC-395 | US-379 | MOD-234 |
| REQ-FUNC-396 | US-380 | MOD-236 |
| REQ-FUNC-397 | US-381 | MOD-236、237 |

## 依赖关系

- MOD-234 → MOD-233（IFC-458），经 Vue Router 导航至 MOD-235（IFC-462）。
- MOD-235 → MOD-237（IFC-467）。MOD-236 → MOD-237（IFC-467）及既有 PagerBar（IFC-466）。
- MOD-233、MOD-237 均不调用首页或报表页面，依赖无循环。

## 数据迁移

无。无新表、字段、索引或持久化状态。

## 受影响的运行单元

Web SPA 依现有 Vite 构建及项目画像 P7 树莓派测试环境静态发布。Django API、数据库、小程序及定时任务继续使用现有运行单元。

## 领域与外部依赖出处

| IFC / MOD | 事实 | 出处 |
|---|---|---|
| IFC-459 / MOD-233 | 公开天气端点、输入、当前天气形状与 WMO 代码 | [WEB: https://open-meteo.com/en/docs，访问日期 2026-11-29] |
| IFC-459 / MOD-233 | 免费非商业用途与 CC BY 4.0 | [WEB: https://open-meteo.com/en/terms，访问日期 2026-11-29] |
| IFC-460 / MOD-233 | 浏览器安全上下文、权限、超时选项 | [WEB: https://developer.mozilla.org/en-US/docs/Web/API/Geolocation/getCurrentPosition，访问日期 2026-11-29] |
| IFC-461、464、465 | 现有授权、字段和分页格式 | [CODE: backend/apps/core/permissions.py:28] [CODE: backend/apps/identity/services.py:26] [CODE: backend/apps/residency/views.py:514] [CODE: backend/apps/ledger/views.py:41] [CODE: backend/apps/ledger/views.py:169] [CODE: backend/apps/resolutions/views.py:74] |
| 本次范围 | 项目画像 P11 中的微信、短信及邮件接口无新用法 | [CODE: .codex/sdlc/project_profile.md:131] |

## 验证要点

C 自测用 Vitest 临时 setup 文件为 Open-Meteo 唯一 URL 拦截 `fetch`。通过 CLI `--config` 指向临时配置，沿用仓库 Vite 配置并设置 `test.setupFiles`。也可用 Node `--import` 预加载等价守卫。D 通过 `frontend/tests/` 中的 Vitest setup 和现有配置挂载同一作用域替身，为现有首页挂载用例一并隔离真实请求。用例可替换该固定端点的响应和地理定位回调以覆盖无 GPS、授权、拒绝、超时、接口失败。所有自动化测试使用替身。

验证首页真实链接和账户作用域一致、查询参数非法回退、不同角色的摘要可见性。决议覆盖各三分区的多页、按页大小重置、空态、跨页异步响应和已有排序。用浏览器验证浅色背景、键盘焦点以及列表和分页落点尺寸。
