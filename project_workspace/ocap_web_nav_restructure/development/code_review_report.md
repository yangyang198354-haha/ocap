<file_header>
  <author_agent>software-developer</author_agent>
  <timestamp>2026-12-03T22:33:54+08:00</timestamp>
  <project_name>ocap_web_nav_restructure</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_restructure/development/implementation_plan.md</file></input_files>
  <phase>PHASE_06</phase>
  <status>APPROVED</status>
</file_header>

# 代码评审报告 — Web 导航栏菜单调整

## 摘要

`git diff --stat -- frontend`：15 个文件，239 insertions / 208 deletions（产品代码 7 个文件；既有测试 8 个文件因导航信息架构变更做最小适配）。
五维平均分 **8.4**。问题统计：CRITICAL 0 / MAJOR 0 / MINOR 4（3 已修复，1 遗留可接受）。

自验证结论：受影响前端测试 20 个文件/套件全部通过（除 3 个与本改动无关的登录页既有失败，见下）；前端构建成功。

## 文件 → MOD/IFC 映射

| 文件 | MOD/IFC |
|---|---|
| `frontend/src/layout/menus.js` | MOD-238 / IFC-468、IFC-469 |
| `frontend/src/layout/SideNav.vue` | MOD-239 |
| `frontend/src/portal/PortalUserMenu.vue` | MOD-241 |
| `frontend/src/portal/Claims.vue` | MOD-242 / IFC-471、IFC-472 |
| `frontend/src/router/index.js` | MOD-243 |
| `frontend/src/portal/Home.vue` | MOD-244 |
| `frontend/src/portal/BottomTabBar.vue` | MOD-245 |
| `frontend/tests/*.spec.js`（8 个） | 既有测试适配，见"现有测试调整" |

## 自验证结果

| 命令 | 输出尾部 | 结论 |
|---|---|---|
| `npx vitest run tests/layout_menus.spec.js tests/layout_nav.spec.js tests/layout_router.spec.js tests/user_menu.spec.js tests/product_review_ui.spec.js tests/layout_pages.spec.js tests/layout_e2e.spec.js tests/qa_e2e_pages.spec.js` | `Test Files 2 failed | 6 passed (8)`；失败项仅 `TC-E2E-801`（login 第 3 个 Tab「邮箱」）、`TC-E2E-803`（`.auth-art .terminal-art`）、`TC-E2E-104`（/login 跨风格文本） | 与本改动无关的登录页既有失败；其余全部通过 |
| 同上（仅 `layout_pages` 885/914） | `Test Files 1 passed (1)` | 角标用例通过 |
| `npx vitest run tests/layout_contract.spec.js tests/multi_account_ux.spec.js tests/ui_blocks.spec.js tests/pages.spec.js tests/product_review_core.spec.js tests/approval_finality.spec.js` | `Test Files 6 passed (6)` | 引用 Claims 的其余测试全部通过 |
| `npm run build -- --base=/ocap/` | `✓ built in 9.00s` | 构建成功（仅有既有的 chunk >500kB 警告） |

**关于 3 个失败项的基线证据**（本改动未触碰登录页）：
- `git show HEAD:frontend/src/portal/Login.vue` 仅有「验证码」「密码」两个 `el-tab-pane`，与 `TC-E2E-801` 期望的「邮箱」不符；
- `git show HEAD:frontend/src/admin/AdminLogin.vue` 无 `.auth-art .terminal-art`，与 `TC-E2E-803` 断言不符；
- `TC-E2E-104` 的失败页仅 `/login`，属登录页跨风格文本差异。
上述断言所在的 `Login.vue`、`AdminLogin.vue`、登录美术组件均不在本次 diff 中，判定为既有失败。

## 按模块评审

### MOD-238（menus.js）
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 9/10 | 9/10 | 9/10 | 8/10 | 8/10 |

**CR 问题表**

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| CR-002 | MINOR | `menus.js:17-22` | 父项 key `finance` 与 `ADMIN_MENU.finance` 冲突，导致全局 key 唯一测试失败；改为 `portal.finance*` 并补图标键 | FIXED |

### MOD-239 / MOD-240（SideNav、SubNavBar）
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 9/10 | 9/10 | 10/10 | 9/10 | 8/10 |

无 CR。

### MOD-241（PortalUserMenu）
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 8/10 | 9/10 | 9/10 | 8/10 | 8/10 |

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| CR-001 | MINOR | `PortalUserMenu.vue:47-51` | 初版用 `housing[item.badge]` 读取，键名 `pendingReview` 与 getter `pendingReviewCount` 不一致导致角标不显示；增加映射表 | FIXED |

### MOD-242（Claims.vue）
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 8/10 | 9/10 | 7/10 | 7/10 | 8/10 |

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| CR-003 | MINOR | `Claims.vue:191-210` | 无 router 的测试挂载下 `useRoute()` 为空；增加 `localTab` 兜底，保证 `props.section` 兼容 | FIXED |
| CR-004 | MINOR | `Claims.vue:207-214` | 角标额外发起一次 `page_size=1` 的列表请求；轻量且复用现有接口（ADR-216），予以保留 | OPEN（可接受） |

### MOD-243 / 244 / 245（router、Home、BottomTabBar）
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 9/10 | 10/10 | 10/10 | 9/10 | 8/10 |

无 CR。

## 未解决的 CRITICAL

无。

## 遗留 MAJOR

无。

## 缺陷修复

不适用（本轮无缺陷回流）。

## 现有测试调整

| 文件 | 调整原因 |
|---|---|
| `layout_menus.spec.js` | 一级项由 9 项改为 5 项；财务公开子项断言；user menu 5 项；key 冲突修正后的 `portal.finance`；`resolveActive`/`nextOpenKey` 新映射 |
| `layout_nav.spec.js` | 展开/收起对象由「我的房屋/决议/报销」改为「业委会决议/财务公开」；移除侧栏我的房屋角标断言；SubNavBar 财务公开 3 项 |
| `layout_router.spec.js` | `/claims` 不再有固定 `props.section`，`/claims/todo` 改为 redirect |
| `user_menu.spec.js` | 下拉菜单由 3 项改为 6 项（含退出登录） |
| `product_review_ui.spec.js` | 左侧导航断言改为新一级项，移除已不再作为一级项的旧标签 |
| `layout_pages.spec.js` | 一级项数量、底栏文案、二级切换条、角标位置（侧栏→右上角下拉）、`/me` 总览 5 项、Claims 分区断言由 `.section-title` 改为 Tab |
| `layout_e2e.spec.js` | 宽屏/窄屏旅程同步新导航；`我的房屋` 改为直达 `/units`；`/me` 总览 5 项；底部 Tab 文案 |
| `qa_e2e_pages.spec.js` | 底部 Tab 文案「决议」→「业委会决议」 |
