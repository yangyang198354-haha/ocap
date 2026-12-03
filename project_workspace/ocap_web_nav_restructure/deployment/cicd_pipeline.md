<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-12-03T23:08:00+08:00</timestamp>
  <project_name>ocap_web_nav_restructure</project_name>
  <version>1.0.0</version>
  <input_files><file>project_workspace/ocap_web_nav_restructure/architecture/architecture_design.md</file><file>project_workspace/ocap_web_nav_restructure/architecture/module_design.md</file><file>project_workspace/ocap_web_nav_restructure/development/implementation_plan.md</file><file>project_workspace/ocap_web_nav_restructure/testing/e2e_test_report.md</file></input_files>
  <phase>PHASE_10</phase>
  <status>APPROVED</status>
</file_header>

# CI/CD 流水线 — Web 导航栏菜单调整

## 现状与影响

- 现有 CI：GitHub Actions，工作流 [.github/workflows/ci.yml](file:///c:/Users/胖子熊/MyProject/ocap/.github/workflows/ci.yml)，分支 `main`，仅测试与构建、不部署。
  - `backend` job：Django check + 全量后端测试。
  - `frontend` job：主题定义校验 → `npx vitest run --passWithNoTests` → `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/`。
  - `miniprogram` job：测试 + `build:mp-weixin`。
- 本次改动：仅 `frontend/src` 7 个文件 + `frontend/tests` 新增/适配；无后端、无迁移、无依赖变更、无新环境变量。
- **结论：无需修改 CI 配置。** 新测试文件位于既有 `tests/**/*.spec.js` include 范围，frontend job 会自动覆盖。
- 风险提示：基线存在 3 个登录页既有失败（TC-E2E-801/803/104，见 e2e 报告），CI 的 frontend job 在 `main` 上本已为红；本次未引入新增失败，但也不会让 CI 转绿。修复登录页需单独立项，不纳入本次。

## 流水线概览

[Source] → [Lint/静态检查] → [Build] → [Unit] → [Integration] → [Package/制品] → [Deploy 测试环境] → [Smoke] → [E2E/回归]

本次为纯前端静态产物，后端与小程序阶段仅在 CI 中被动回归，不参与本次部署。

## 阶段定义

| PIPE | 阶段 | 触发条件 | 命令 | 成功标准 | 失败处理 |
|---|---|---|---|---|---|
| PIPE-01 | Source | push/PR 到 `main` | `actions/checkout@v4` | 检出成功 | abort-and-notify |
| PIPE-02 | 静态检查 | 同上 | `node scripts/themes/build.mjs --strict --check`；`python -m compileall -q backend` | 退出码 0 | abort-and-notify |
| PIPE-03 | 构建 | 同上 | `cd frontend && VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/` | 退出码 0 且生成 `dist/index.html` | abort-and-notify |
| PIPE-04 | Unit | 同上 | `cd frontend && npx vitest run tests/layout_menus.spec.js tests/navigation_ia.spec.js tests/identity_property_menu_router.spec.js tests/web_nav_restructure.spec.js` | 54/54 通过（baseline 零新增失败） | abort-and-notify |
| PIPE-05 | Integration | PIPE-04 通过 | `cd frontend && npx vitest run <9 个相关 spec>`（见集成报告） | 156/156 通过 | abort-and-notify |
| PIPE-06 | 全量回归 | PIPE-05 通过 | `cd frontend && npx vitest run` | 相对基线新增失败 = 0（当前 741/744，3 个既有失败） | abort-and-notify；既有失败单列，不阻断增量判定 |
| PIPE-07 | Package/制品 | PIPE-06 通过 | `tar -czf frontend_dist.tar.gz -C frontend/dist .`；记录 SHA256 与 `git rev-parse HEAD` | 包非空、SHA256 记录 | abort-and-notify |
| PIPE-08 | Deploy 测试环境 | **仅用户当轮授权后由 PM 发起 E2** | 见 `deployment_plan.md` | DEPLOY 全步骤成功 | 立即停止并按逆序回滚 |
| PIPE-09 | Smoke | PIPE-08 完成 | 内网/外网首页、静态资源、SPA 回退、Freeark 未受影响 | 全部 200 且 freeark 正常 | 判定部署失败并回滚 |
| PIPE-10 | E2E/回归 | PIPE-09 通过 | 人工清单 M-01~M-05（见 e2e 报告） | 全部符合预期 | 记录问题，由用户决定是否回滚 |

## 环境矩阵

| 配置项 | 测试（内网，唯一环境） |
|---|---|
| 主机 | 树莓派 `192.168.31.51`，用户 `yangyang`（免密 SSH） |
| 服务 | gunicorn `127.0.0.1:9000`（systemd `ocap-backend`）+ nginx `8090` |
| 数据库 | MySQL `192.168.31.98:3306`，库 `ocap`（本次不变更） |
| 访问入口 | `http://192.168.31.51:8090/ocap/`；外网 `https://ai-freeark.xin/ocap/` |
| 前端 base / API | `/ocap/` / `/ocap/api/v1` |
| 实例数 | 1（单实例，无冗余） |
| 部署需用户确认 | 是（画像 P7） |
| 配置来源 | 目标机 `/home/yangyang/ocap/backend/.env`（本次不触碰） |
| 生产环境 | 画像 P7 不存在，不设计晋升 |

## 制品管理

- 存储：目标机 `/home/yangyang/ocap/snapshots`（回滚快照）；本次发布包与产物来自开发机 `frontend/dist`，经 `/tmp/frontend_dist.tar.gz` 上传，不做长期制品库留存。
- 命名：`frontend_dist.tar.gz` + `SHA256` + 本地 `git rev-parse HEAD`（目标机无 git，以时间戳 `TS` 作为目录切换锚点）。
- 晋升条件：PIPE-06 全量回归零新增失败 + 构建成功 + 用户授权 E2。
- 风险：无制品库，无法按提交号直接回取历史构建；回滚依赖目标机 `web/ocap.old.<TS>` 与 `snapshots/web-<TS>.tar.gz` 双保险。
