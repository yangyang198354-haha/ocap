<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-12-04T10:30:10+08:00</timestamp>
  <project_name>ocap_web_nav_menu_refine</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_menu_refine/architecture/architecture_design.md</file><file>project_workspace/ocap_web_nav_menu_refine/development/implementation_plan.md</file><file>project_workspace/ocap_web_nav_menu_refine/testing/e2e_test_report.md</file></input_files>
  <phase>PHASE_10</phase>
  <status>APPROVED</status>
</file_header>

# CI/CD 流水线 — Web 用户菜单文案与导航顺序细化

## 流水线拓扑

沿用现有 `.github/workflows/ci.yml`，不新增 job、不引入容器化、不改 Secrets。

| 阶段 | Job | 触发 | 关键步骤 | 制品 | 门控 |
|---|---|---|---|---|---|
| 01 检查 | backend / frontend / miniprogram | push `main`、PR、手工 | checkout、装依赖、主题一致性 | 无 | 任一失败即停 |
| 02 测试 | backend | 同上 | `manage.py test` | 测试日志 | 0 失败 |
| 02 测试 | frontend | 同上 | `npx vitest run`（当前 748 例） | 测试日志 | 0 失败 |
| 02 测试 | miniprogram | 同上 | `npx vitest run`（当前 171 例） | 测试日志 | 0 失败 |
| 03 构建 | frontend | 同上 | `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/` | `frontend/dist` | `✓ built` |
| 03 构建 | miniprogram | 同上 | `npm run build:mp-weixin` | `dist/build/mp-weixin` | Build complete |
| 04 发布（手工） | — | 用户当轮授权后 | 见 `deployment_plan.md`（tar + scp + 原子替换） | 目标机静态目录 | E2 授权 |

## 环境矩阵

| 环境 | 用途 | 部署方式 | 数据库 | 前端入口 | 部署授权 |
|---|---|---|---|---|---|
| 本地 | 开发与测试 | — | 本地/测试库 | `http://localhost:5173` | 不需要 |
| 测试（内网） | 唯一可部署环境（画像 P7） | 手工 tar + scp + 目录切换 | MySQL 192.168.31.98 `ocap` | `http://192.168.31.51:8090/ocap/` | 需用户当轮明确授权 |
| 生产 | 画像 P7 中不存在 | — | — | — | 不适用 |

小程序不走本流水线发布：制品 `dist/build/mp-weixin` 由人工导入微信开发者工具并走微信审核（RU-4），本任务不含上传发布。

## 制品与版本

- 前端制品：`frontend/dist` 打包为 `frontend_dist.tar.gz`；与 commit SHA、SHA256 一并记入部署报告。
- 小程序制品：`dist/build/mp-weixin`，仅本地构建验证，不产出线上版本。
- 版本标签：沿用仓库现有方式（无标签发布流程）；本任务不创建 tag。

## 质量门禁

| 门禁 | 阈值 | 本次实测 |
|---|---|---|
| 后端测试 | 0 失败 | 未改后端，沿用基线 |
| 前端测试 | 0 失败（baseline：零新增失败） | 748/748 通过，新增失败 0 |
| 小程序测试 | 0 失败（baseline：零新增失败） | 171/171 通过，新增失败 0 |
| 前端构建 | 成功且 `index.html` 存在 | `✓ built in 9.32s` |
| 小程序构建 | Build complete | 已完成 |

## 与现有流水线的差异

- 无差异；仅测试数量变化（前端 744→748）。CI 现有命令已覆盖两端测试与构建，无需修改 `ci.yml`。
