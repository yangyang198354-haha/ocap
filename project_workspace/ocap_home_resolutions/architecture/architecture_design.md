<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-11-29T16:10:31.9759681+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>1.0.0</version>
  <input_files><file>requirements/requirements_spec.md</file><file>requirements/user_stories.md</file></input_files>
  <phase>PHASE_03</phase>
  <status>APPROVED</status>
</file_header>

# Web 首页与决议架构

## 架构概览

此次增量由 Web 门户呈现，通过 Vue Router 连接首页、房屋待审、财务报表和决议列表。沿用登录、角色及现有数据入口（C-425 至 C-427）。独立的欢迎卡日历天气区读取浏览器位置和公开天气服务，功能区块可分别加载。关键质量属性为天气失败时可用（REQ-FUNC-390）、选中账户与数据一致（REQ-FUNC-393）、空态和跨分区翻页一致（REQ-FUNC-396、397）。

## 部署视图

Vue 源码经仓库现有 Vite 流程构建，GitHub Actions 继续执行既有 CI。构建产物沿用项目画像 P7 的测试环境静态发布，页面使用现有 Django API。天气查询由浏览器直接访问公开 HTTPS 端点。该功能仅更新 Web 静态产物。

## ADR

### ADR-210：默认地区天气及可选定位

- **Status** Proposed
- **Type** decision
- **Context** REQ-FUNC-390 要求成华区天气为默认并可使用位置，欢迎卡需要实际日历信息。
- **Options** 浏览器直连的优点是仅改 Web，缺点是受客户端外网网络及服务条款影响。Django 代理可让前端仅连接同源、集中缓存，代价是新入口、部署和后端持有定位数据。静态天气无法随地点和时间更新。
- **Decision** 浏览器显示当前自然周并高亮当天。通过 Open-Meteo 查询成都市成华区。用户触发定位时说明会将近似位置用于公开天气查询，授权后由浏览器单次读取位置并把经纬度取至两位小数，显示「当前位置」。此方案依赖浏览器安全上下文、用户授权和非商业使用。天气区显示数据署名。 [WEB: https://open-meteo.com/en/docs，访问日期 2026-11-29] [WEB: https://open-meteo.com/en/terms，访问日期 2026-11-29] [WEB: https://developer.mozilla.org/en-US/docs/Web/API/Geolocation/getCurrentPosition，访问日期 2026-11-29]
- **Consequences** 欢迎、身份和日历不等待天气，首页无需调整内部 API。第三方失败时显示明确状态，定位失败时继续用成华区；定位得到的原始坐标不持久化、不记入日志，也不发送身份数据。

### ADR-211：首页授权摘要与操作区

- **Status** Accepted
- **Type** constraint-driven
- **Context** REQ-FUNC-391、392、394、395 及 C-426。首页已有清单、账户和同住人待审批入口。
- **Options** 现有角色判断决定摘要展示范围。排除新增审批入口或用业委会「待办」来展示同住人申请，该页服务不同职责。排除使静态面板可点，避免扩大用户可操作范围（AC-375-02）。
- **Decision** 复用首页快捷管理浅色表面色与操作语义。房屋与同住人申请各预览三条并保留总数；同住人审批卡整卡进入 `/units?tab=review`。复用房屋与待办已有字段和权限。 [CODE: frontend/src/portal/Home.vue:23] [CODE: frontend/src/router/index.js:46] [CODE: backend/apps/residency/views.py:514]
- **Consequences** 角色布局、身份缓存和其他关键入口保持既有行为。新增申请摘要请求可能失败，已有计数和待审入口仍可用。

### ADR-212：按账户标识预选报表

- **Status** Proposed
- **Type** decision
- **Context** REQ-FUNC-392、393。首页获取账户编号、账户主键和余额，报表已有账户筛选。
- **Options** URL 查询参数可复制且刷新可重放，需要校验账户可选范围。跨页面内存状态省去 URL 参数，刷新与首次直达依赖会话状态。
- **Decision** 稳定的账户内部 ID 随 `/reports?account_id=<id>` 传递。在账户列表返回后验证并先完成预选，再发出首个报表请求。非法、不可见或缺失 ID 按既有默认账户规则回退。 [CODE: frontend/src/portal/Reports.vue:128] [CODE: frontend/src/portal/Reports.vue:168] [CODE: backend/apps/ledger/views.py:169]
- **Consequences** 账号和余额均可按账户导航，浏览器历史和刷新可复现链接。地址栏仅出现内部 ID，账号留在授权视图。需要避免旧请求覆盖后选账户数据。

### ADR-213：适配决议分区分页

- **Status** Proposed
- **Type** decision
- **Context** REQ-FUNC-396、397 及 C-427。公开、发起分区已有服务器分页，「待我表决」按权限返回整个数组。
- **Options** 在 Web 为决议启用数组分页兼容，现有消费者可继续读取数组，但待表决每页仍获取完整可见集合。为后端增加带标记的分页响应可缩减传输，并需维护两种服务端契约及验证所有调用方。
- **Decision** 复用 `usePaging`、`PagerBar`。仅决议列表启用对数组分页，分页对象按服务器结果处理。将分页区从末卡或空态边缘分开至少 12 CSS 像素。 [CODE: frontend/src/shared/usePaging.js:4] [CODE: frontend/src/shared/PagerBar.vue:4] [CODE: backend/apps/resolutions/views.py:84]
- **Consequences** 三页都有 20、50、100 条选择，小程序继续得到原响应。超大量待表决记录仍会增加传输成本，达到需分页传输的量级时可另行演进接口。

## 开放问题

- [ASSUMPTION] 项目画像的业委会测试门户属于无付费订阅及广告的私有或非营利用途，符合免费天气端点条款列出的示例。若运行用途变化，需重新评估供应方式。 [WEB: https://open-meteo.com/en/terms，访问日期 2026-11-29]
