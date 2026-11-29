<file_header>
  <author_agent>pm-orchestrator</author_agent>
  <timestamp>2026-11-29T16:40:28.0900515+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>1.0.0</version>
  <input_files><file>phase_status.md</file><file>testing/e2e_test_report.md</file><file>deployment/deployment_plan.md</file></input_files>
  <phase>PHASE_11a</phase>
  <status>APPROVED</status>
</file_header>

# Web 首页与决议交付报告

## 项目概览

OCAP 增量改进，项目画像 1.3.0。首页欢迎、房屋与待办、财务账户入口和三类决议分页均已实现，可用本地标准 Web 构建查看。工作区基线为 `f2c678d`。

交付状态为 `DELIVERED_WITH_ISSUES`。本地验收通过，真实设备的浏览器定位权限与天气可达性需在测试环境验收。部署执行组为 `NOT_AUTHORIZED`。

## 功能与默认值

- 欢迎卡展示当前周，标出当天。天气默认取成都市成华区，用户主动使用当前位置后查询近似地点。天气异常时继续显示日历和问候。
- 统一首页交互行与卡片入口的浅色悬停和焦点样式。财务摘要依次显示户名、已配置的账号和余额。任一字段点击进入对应账户的财务报表。
- 房屋和同住人待批申请分别预览前三条并显示总数。待我处理整卡直达本人待审批页签。
- 公开决议、我发起的、待我表决支持上一页、下一页、页码和每页 20、50、100 条。列表与分页区实测相隔 16 CSS 像素。

## 阶段与门控

| 阶段组 | 交付物 | 结论 |
|---|---|---|
| A | 需求规格与用户故事 | GR-A-001 通过，8 个必需故事、17 条验收标准 |
| B | 架构、模块和技术栈 | GR-B-001 通过，复用现有后端接口 |
| C | 实现计划、代码评审和 6 个 Web 产品文件 | GR-C-001 带条件通过；深色样式回流后 GR-C-002 通过 |
| D | 测试计划、单元、集成和端到端报告 | GR-D-001 记录 DEF-4200；GR-D-002 通过，修复关闭 |
| E1 | CI/CD 核对与测试环境 Web 静态包发布计划 | GR-E1-001 通过 |
| E2 | 测试环境发布执行 | NOT_AUTHORIZED |

## 核验证据

| 项目 | 实测结果 |
|---|---|
| Web 基线 | 独立 Git HEAD 快照 66 个测试文件，652 项全通过 |
| Web 完整回归 | 67 个测试文件，670 项全通过。完整测试进程先于回流样式修复启动 |
| 修复后的 Web 专项 | PM 在最终源码上独立执行 5 个测试文件，60 项通过，覆盖新验收、主题、品牌和修订后的待审旅程 |
| 新增用例 | 单元 7/7，集成 5/5，页面旅程 6/6，8/8 个必需故事覆盖 |
| 后端契约与相关 API | PM 独立复跑 70/70 |
| 小程序回归 | 23 个测试文件，158 项通过 |
| Chromium 本地验收 | 1280px 和 390px 下三个分区均验证 16px 间距、无横向溢出、前后翻页及每页 50 条；天气和定位替身、账户行单独悬停及预选、同住人待办直达均通过 |
| Chromium 深色回归 | Neon 与 Terminal 的决议和公告行均恢复网格与长标题自然换行 |
| Web 标准构建 | `frontend/dist` 构建完成，入口资源使用 `/ocap/assets/`，API 基址为 `/ocap/api/v1` |
| 主题生成和补丁检查 | `node scripts/themes/build.mjs --strict --check` 和 `git diff --check` 通过 |

## 现场验证与已知基线

- MAN-01 需要测试环境浏览器验证真实天气服务请求，以及 HTTPS 下真机位置授权和拒绝行为。本地用替身验证了两条分支和超时降级。
- 后端全量 1268 项，1265 项通过、2 项跳过。既有历史需求文档检查 TC-INT-485 在全量中失败，单独复跑通过。改动前的本机全量亦出现同一项失败。

部署与恢复流程见 `deployment/deployment_plan.md`。阶段记录、旧断言修订和一次缺陷回流见 `phase_status.md`。
