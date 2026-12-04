<file_header>
  <author_agent>software-developer</author_agent>
  <timestamp>2026-12-04T10:25:44+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/development/implementation_plan.md</file></input_files>
  <phase>PHASE_05,PHASE_06</phase>
  <status>APPROVED</status>
</file_header>

# 代码评审报告 — Web 用户菜单文案与导航顺序细化

## 摘要

- 改动：24 个既有文件修改、3 个新建文件；`git diff --stat` 为 `24 files changed, 135 insertions(+), 129 deletions(-)`，另有 3 个未跟踪新文件（页面、内容常量、隐私测试）。
- 五维平均分：9.0 / 10。
- 问题统计：CRITICAL 0（已修复 0）、MAJOR 0、MINOR 2。

## 文件 → MOD/IFC 映射

| 文件 | MOD / IFC |
|---|---|
| `frontend/src/portal/me/privacyContent.js` | MOD-301 / IFC-452 |
| `frontend/src/portal/me/MePrivacy.vue` | MOD-301 / IFC-452 |
| `frontend/src/router/index.js` | MOD-302 / IFC-453 |
| `frontend/src/layout/menus.js` | MOD-300 / IFC-450、IFC-451 |
| `frontend/src/portal/units/UnitsIdentity.vue` 等 4 个页面 | MOD-303 |
| `miniprogram/utils/menu.js`、`IdentityPane.vue`、`ResidentPane.vue` | MOD-304 / IFC-454 |
| frontend / miniprogram 测试文件 | 既有断言同步 + 新增隐私页用例 |

## 自验证结果

1. 前端全量测试（`frontend/`，`npx vitest run`）：
   ```
   Test Files  78 passed (78)
        Tests  748 passed (748)
     Duration  494.89s
   ```
2. 小程序全量测试（`miniprogram/`，`npx vitest run`）：
   ```
   Test Files  25 passed (25)
        Tests  171 passed (171)
     Duration  60.46s
   ```
3. 前端生产构建（`VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/`）：
   ```
   ✓ built in 9.32s
   （仅有既有 chunk >500kB 体积警告）
   ```
4. 小程序构建（`npm run build:mp-weixin`）：
   ```
   编译器版本：5.36（vue3）
   DONE  Build complete.
   ```

未验证项：无。

## 按模块评审

### MOD-300 菜单配置
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 9/10 | 10/10 | 10/10 | 9/10 | 9/10 |

**CR 问题表**

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| CR-001 | MINOR | `frontend/src/portal/PortalUserMenu.vue:46`、`UnitsIdentity.vue:1` | 注释仍写“我的身份与房屋”，不影响行为 | OPEN |

### MOD-301 Web 隐私页
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 9/10 | 10/10 | 10/10 | 8/10 | 10/10 |

| CR | 级别 | 位置 | 描述 | 状态 |
|---|---|---|---|---|
| CR-002 | MINOR | `frontend/src/portal/me/privacyContent.js:2` | 与小程序内容为两份常量，按 ADR-230 接受，靠 C-101 与测试同步 | OPEN |

### MOD-302 路由
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 10/10 | 10/10 | 10/10 | 10/10 | 9/10 |

无问题。

### MOD-303 Web 页面文案
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 10/10 | 10/10 | 10/10 | 9/10 | 8/10 |

无问题。

### MOD-304 小程序文案
| Correctness | Security | Performance | Maintainability | Testability |
|---|---|---|---|---|
| 10/10 | 10/10 | 10/10 | 9/10 | 8/10 |

无问题。

## 未解决的 CRITICAL

无。

## 遗留 MAJOR

无。

## 缺陷修复

不适用（首轮实现）。

## 现有测试调整

| 文件 | 调整原因 |
|---|---|
| `frontend/tests/layout_e2e.spec.js` | 一级顺序、用户菜单 6 项 + 隐私入口、窄屏总览 6 项 |
| `frontend/tests/layout_pages.spec.js` | 一级顺序、页面标题/Tab、总览入口 6 项 |
| `frontend/tests/layout_menus.spec.js` | 一级顺序、叶子项顺序、用户菜单 6 项与角标标签 |
| `frontend/tests/layout_nav.spec.js` | 可展开项顺序、无二级项顺序、入口文案 |
| `frontend/tests/user_menu.spec.js` | 菜单 7 项（含退出登录）与隐私入口 |
| `frontend/tests/web_nav_restructure.spec.js` | 一级顺序、用户菜单 6 项 |
| `frontend/tests/navigation_ia.spec.js` | 用户菜单 6 项、身份页 Tab 文案 |
| `frontend/tests/identity_property_e2e.spec.js` | 身份页标题/菜单文案 |
| `frontend/tests/identity_property_identity_page.spec.js` | 身份页 Tab 文案 |
| `frontend/tests/identity_property_menu_router.spec.js` | 菜单与角标文案 |
| `frontend/tests/identity_property_match_panel.spec.js` | 同住人申请入口与页面标题 |
| `miniprogram/tests/navigation_ia.spec.js` | 三个 Tab 新文案 |
| `miniprogram/tests/identity_property_pages.spec.js` | 面板标题断言 |
| `miniprogram/tests/product_review_ui.spec.js` | 用例标题中的旧入口名 |
