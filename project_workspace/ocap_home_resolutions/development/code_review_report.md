<file_header>
  <author_agent>software-developer</author_agent>
  <timestamp>2026-11-29T16:30:05.0931112+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>2.0.0</version>
  <input_files><file>development/implementation_plan.md</file><file>architecture/module_design.md</file><file>testing/e2e_test_report.md</file></input_files>
  <phase>PHASE_06</phase>
  <status>APPROVED</status>
</file_header>

# Web 首页与决议开发评审

## 摘要

在 6 个 Web 产品文件中完成 5 个模块，覆盖 17 项验收标准。五维平均 8.92／10。CRITICAL 0 项、MAJOR 0 项、MINOR 2 项。回流修复 DEF-4200。

| 模块 | 文件 | 接口 |
|---|---|---|
| MOD-233 | `frontend/src/portal/HomeWeather.vue` | IFC-458 至 IFC-460 |
| MOD-234 | `frontend/src/portal/Home.vue`、`frontend/src/theme/dark-surfaces.css` | IFC-461、IFC-462 |
| MOD-235 | `frontend/src/portal/Reports.vue` | IFC-463、IFC-464 |
| MOD-236 | `frontend/src/portal/Resolutions.vue` | IFC-465、IFC-466 |
| MOD-237 | `frontend/src/shared/usePaging.js` | IFC-467 |

## 自验证结果

| 命令或方法 | 结果 |
|---|---|
| `$env:VITE_API_BASE='/ocap/api/v1'; npm run build -- --base=/ocap/`，工作目录 `frontend` | 构建成功。Vite 6.4.5 转换 1900 个模块，`built in 54.99s`，保留现有大包体提示。 |
| 以 `node --input-type=module` 导入 `usePaging.js` 并通过 Node 断言 | 退出码 0。覆盖数组分页、每页条数、默认数组兼容、过期请求异常和清除分页。 |
| `git diff --check` | 退出码 0。 |
| `npx --no-install vitest run --passWithNoTests --config node_modules/.vite/ocap-groupc-vitest.mjs`，工作目录 `frontend` | 使用临时天气替身，本轮已返回 `product_review_ui.spec.js` 33 项、`content_editor.spec.js` 24 项通过。完整回归的最终结果由 GROUP_D 记录。 |
| 同一 Vitest 配置下的重点套件 | 开发已收到 `batch1118_resolution_nav.spec.js` 21 项全部通过。PM 独立复跑也为 21 项通过，`layout_pages.spec.js` 33 项通过、1 项为已知旧地址契约。 |
| PM 真实浏览器核验 | 桌面三个决议分区的列表与分页实距均为 16 px，能前后翻页、切换 50 条每页。两条财务账户逐行悬停，选择非默认账户时深链接正确。 |

本机默认沙箱无法为 Vite/Vitest 启动 esbuild，构建与测试在工具审批放行后运行。天气替身只处理组件使用的天气服务，不连真实天气接口。真实浏览器定位与目标环境网络可达性由后续验证覆盖。

## 按模块评审

| 模块 | 正确性 | 安全 | 性能 | 可维护性 | 可测性 |
|---|---:|---:|---:|---:|---:|
| MOD-233 | 9 | 9 | 9 | 8 | 9 |
| MOD-234 | 9 | 9 | 9 | 8 | 9 |
| MOD-235 | 9 | 10 | 9 | 9 | 9 |
| MOD-236 | 9 | 9 | 8 | 9 | 9 |
| MOD-237 | 9 | 9 | 9 | 9 | 9 |

| 问题 | 级别 | 位置 | 检查结果 | 状态 |
|---|---|---|---|---|
| CR-001 | MINOR | `HomeWeather.vue:fetchCurrentWeather` | 目标浏览器需能访问天气服务。请求设超时并独立降级，日期和其他首页功能仍可用。 | OPEN，待目标环境验证 |
| CR-002 | MINOR | `Resolutions.vue` 的数组分页 | 待我表决分区仍需从既有 API 获取完整结果。浏览器仅渲染当页，接口契约保持一致。 | OPEN，设计已记录 |

## 现有测试调整

待我处理卡有意由 `/units` 改为 `/units?tab=review`。GROUP_D 已更新受影响的旧断言。GROUP_C 的缺陷回流只改产品样式。

## 缺陷修复

| 缺陷 | 位置 | 根因 | 修改 |
|---|---|---|---|
| DEF-4200 | `frontend/src/portal/Home.vue:553`、`frontend/src/theme/dark-surfaces.css:229` | 整行改用原生链接后，深色主题的标题选择器失去匹配。首页局部布局选择器的优先级也覆盖了深色主题的网格规则。 | 首页行恢复单类选择器，由深色主题决定其网格布局。标题样式切换至 `.home-feed-title`，恢复折行以及悬停和键盘焦点时的强调色。 |

回流构建在 `frontend` 使用 `$env:VITE_API_BASE='/ocap/api/v1'; npm run build -- --base=/ocap/ --outDir node_modules/.vite/ocap-groupc-def4200`，生成隔离产物。Vite 转换 1900 个模块，`built in 26.11s`，退出码 0。`git diff --check` 退出码 0。

回流测试在 `frontend` 使用 `npx --no-install vitest run --passWithNoTests tests/home_resolutions.spec.js tests/home_role.spec.js tests/ui_blocks.spec.js tests/layout_css.spec.js --silent`。4 个文件共 51 项通过，退出码 0。
