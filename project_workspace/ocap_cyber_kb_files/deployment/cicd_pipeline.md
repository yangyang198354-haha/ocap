<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-12-18T17:03:33.8018270+08:00</timestamp>
  <project_name>ocap_cyber_kb_files</project_name>
  <version>1.0.0</version>
  <input_files><file>architecture/architecture_design.md</file><file>architecture/module_design.md</file><file>architecture/tech_stack.md</file><file>development/implementation_plan.md</file><file>testing/test_plan.md</file><file>testing/unit_test_report.md</file><file>testing/integration_test_report.md</file><file>testing/e2e_test_report.md</file></input_files>
  <phase>PHASE_10</phase>
  <status>APPROVED</status>
</file_header>

# CI/CD 流水线 — 赛博知识库文件夹/文件结构管理（ocap_cyber_kb_files）

## 现状与影响
- 现有 CI：`.github/workflows/ci.yml`（GitHub Actions，仓库 `github.com/yangyang198354-haha/ocap`，分支 `main`，触发 push/PR/main 与 workflow_dispatch；**只做校验与构建，不部署**，画像 P7）。
  - `backend` job（`ci.yml:18-56`）：Python 3.13、安装 mysqlclient 构建依赖与 Noto CJK 字体、`pip install -r backend/requirements.txt`、`python manage.py check --settings=config.test_settings`、Django 5.2 与字体断言、`python manage.py test --settings=config.test_settings -v 2`（全量自动发现 `tests/{unit,integration,e2e}/test_*.py`）。
  - `frontend` job（`ci.yml:58-100`）：Node 20、`npm ci`、主题定义检查、`npx vitest run --passWithNoTests`、`VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/`；push main 时打包 `ocap-web-<sha>.tar.gz` 上传 artifact。
  - `miniprogram` job（`ci.yml:102-124`）：vitest + 小程序构建（本专题不涉及）。
  - `release-artifacts` job（`ci.yml:126-158`）：push main 时把已验证 Web 构建与 `git archive HEAD:backend`、`COMMIT`、`SHA256SUMS` 上传为 `ocap-release-<sha>` artifact（仅归档，不部署）。
- 本次改动对 CI 的影响：
  - **测试**：新增 `backend/tests/unit/test_cyber_kb_files_unit.py`（3）、`backend/tests/integration/test_cyber_kb_files.py`（12）、`backend/tests/e2e/test_cyber_kb_files_journey.py`（2）均在既有 `backend/tests/` 目录，`manage.py test` 无参数全量发现自动执行；新增 `frontend/tests/cyber_kb_files.spec.js`（8）与既有 `cyber_admin.spec.js` 11→13 用例自动被 `npx vitest run` 发现。**无需修改 CI 测试命令**。
  - **依赖**：无新增 Python/Node 第三方依赖（`tech_stack.md`；`requirements.txt`/`package.json` 未变），安装步骤不变。
  - **构建/环境变量**：前端构建参数仍为 `VITE_API_BASE=/ocap/api/v1` 与 `--base=/ocap/`；无新服务、无新端口、无新环境变量。
  - **数据库/迁移**：手写 scoped 迁移 `backend/apps/cyber/migrations/0008_kb_folders.py`（画像 P6）；CI 使用 `config.test_settings` 的 SQLite 内存库按模型建表、不执行迁移（M-TE-047），迁移图/无漂移由 GROUP_C 独立脚本核验，真实 MySQL 迁移由 E2 部署计划 DEPLOY-004 执行并验证。
  - **契约测试**：`TC-INT-KB-012` 读取 `frontend/src/shared/api.js` 与 `backend/apps/cyber/urls.py`、`frontend/tests/cyber_kb_files.spec.js` 读取 api.js/urls.py；CI 为全仓 checkout，`frontend/` 与 `backend/` 同仓存在，无缺文件问题。
  - **结论：无需修改 `.github/workflows/ci.yml`**（按 M-DE-044：全量测试 job 自动覆盖新增测试目录/文件）。

## 流水线概览
```
[Source: push/PR → main]
  ├─ [PIPE-01~04 Backend] checkout → 依赖/字体 → Django check + version/font 断言 → 全量 Django 测试
  ├─ [PIPE-05~08 Frontend] checkout → npm ci → 主题检查 → vitest 全量 → vite build（base=/ocap/，VITE_API_BASE=/ocap/api/v1）
  ├─ [PIPE-09 Miniprogram] npm install → vitest → build:mp-weixin（本专题不涉及）
  └─ [PIPE-10 Release archive（仅 push main）] 汇总 web build + git archive backend → ocap-release-<sha> + SHA256SUMS

（CI 不部署；测试环境发布由 E2 在用户当轮授权后按 deployment_plan.md 执行 `ocap-deploy` 物理机 tar 流程）
```

## 阶段定义

| PIPE | 阶段 | 触发条件 | 命令 | 成功标准 | 失败处理 |
|---|---|---|---|---|---|
| PIPE-01 | 检出 | push / PR / workflow_dispatch 到 main | `actions/checkout@v4` | 退出码 0 | abort-and-notify |
| PIPE-02 | 后端依赖与字体 | 同上 | `apt-get install -y default-libmysqlclient-dev pkg-config fonts-noto-cjk`；`pip install -r backend/requirements.txt` | 退出码 0；Noto CJK 字体文件可读 | abort-and-notify |
| PIPE-03 | 后端静态/系统检查 | 同上 | `python manage.py check --settings=config.test_settings`；Django 5.2 断言与 `resolve_pdf_font()` | 输出 `System check identified no issues`；`Django 5.2.x`；字体路径可解析 | abort-and-notify |
| PIPE-04 | 后端全量测试 | 同上 | `python manage.py test --settings=config.test_settings -v 2` | 退出码 0；`Ran N tests` 且 `OK`；本专题新增 17 条（unit 3 + integration 12 + e2e 2）在列，既有基线零新增失败（本地实测 `Ran 1831 tests ... OK (skipped=4)`） | abort-and-notify（不跳过失败继续） |
| PIPE-05 | 前端依赖 | 同上 | `npm ci`（`frontend/package-lock.json`） | 退出码 0 | abort-and-notify |
| PIPE-06 | 主题定义检查 | 同上 | `node scripts/themes/build.mjs --strict --check` | 退出码 0，无漂移 | abort-and-notify |
| PIPE-07 | 前端全量测试 | 同上 | `npx vitest run --passWithNoTests` | 退出码 0；`Test Files 89 passed` / `Tests 828 passed`（本专题新增 8，本地实测） | abort-and-notify |
| PIPE-08 | 前端构建 | 同上 | `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/` | 退出码 0；生成 `frontend/dist/index.html`；资源路径以 `/ocap/assets/` 开头（本地实测 `✓ built in 25.02s`） | abort-and-notify |
| PIPE-09 | 小程序测试与构建 | 同上 | `npm install --no-audit --no-fund --legacy-peer-deps`；`npx vitest run --passWithNoTests`；`npm run build:mp-weixin` | 退出码 0 | abort-and-notify |
| PIPE-10 | 校验发布归档（仅 push main） | push main 且 PIPE-01~09 成功 | `git archive HEAD:backend` + 校验 Web tar 条目 + `sha256sum` 生成 `SHA256SUMS` | `ocap-release-<sha>` 上传成功；`manage.py` 与 `./index.html` 存在；无 `.env/venv/var/media/uploads/db.sqlite3` | abort-and-notify（不部署） |

## 环境矩阵

| 配置项 | CI（GitHub Actions） | 测试（内网）— 树莓派 192.168.31.51 | 测试（外网）— 同一主机经 frp |
|---|---|---|---|
| 实例数 | 托管 runner（每 job 1 台） | 1 台（与 Freeark 共存） | 同一台（复用 Freeark nginx `/ocap/` 反代 + frp/VPS） |
| 运行组件 | backend/frontend/miniprogram jobs | `ocap-backend`（gunicorn 127.0.0.1:9000，systemd）+ `ocap-cyber-worker`（systemd）+ nginx 8090 + 静态 `/home/yangyang/ocap/web/ocap` | 同内网主机，外网入口 `https://ai-freeark.xin/ocap/` |
| 数据存储 | SQLite `:memory:`（`config.test_settings`，模型建表不跑迁移） | MySQL `192.168.31.98:3306` 独立库 `ocap`（迁移 `cyber.0008_kb_folders`） | 同左 |
| 外部依赖 | 测试替身/内存（providers mock，无真实模型/微信/短信/邮件） | 短信 `console` 替身；赛博 provider 配置沿用现状（本专题不新增/不修改） | 同左 |
| 配置来源 | 仓库 `backend/config/test_settings.py`；前端构建 env `VITE_API_BASE=/ocap/api/v1`、`--base=/ocap/` | `/home/yangyang/ocap/backend/.env`（不入仓库、不打印内容）；`ocap-cyber-worker` 既有 worker.env/配置不变 | 同左 |
| 部署方式与策略 | 不部署（仅测试/构建/归档） | 物理机 tar 打包 → scp → 解包 → `migrate` → systemd 重启（策略 `recreate`，单实例无冗余；禁止 Docker/pscp 逐文件，画像 P8） | 同内网入口，nginx 本专题预计无需改动 |
| 部署需用户确认 | 不适用 | **是**（画像 P7；E2 授权只认用户当轮原话经 PM 写入 invocation 的 `PRODUCTION_DEPLOY_CONFIRM=true` + 环境名“测试环境”） | 是（同左，同一主机一次部署） |

> 画像 P7 无生产环境；本流水线与部署计划不设计任何生产环境或晋升阶段。

## 制品管理
- **存储位置**：
  - CI 归档（仅 push main）：GitHub Actions artifact `ocap-web-build-<sha>`（内含 `ocap-web-<sha>.tar.gz`）与 `ocap-release-<sha>`（含 `ocap-backend-<sha>.tar.gz`、`ocap-web-<sha>.tar.gz`、`COMMIT`、`SHA256SUMS`），保留期由 GitHub 默认策略决定。
  - 测试环境实际发布：沿用 `ocap-deploy` 物理机流程——E2 在开发机/部署机从本地代码构建前端 `frontend/dist` 与打包 `backend/`（`tar` 排除 `venv/.env/var/__pycache__`），`scp` 整包到目标机 `/tmp/`，目标机 `/home/yangyang/ocap/snapshots/` 保存回滚快照（`backend-$TS.tar.gz`、`web-$TS.tar.gz`、`db-$TS.sql`、nginx 备份）。
- **命名**：`backend-$TS.tar.gz` / `web-$TS.tar.gz` / `db-$TS.sql`（`TS=YYYYMMDDHHMMSS` 单次取得、全程复用）+ 本地/目标 `sha256sum`；版本标识 = 本地 `git rev-parse HEAD` + `git status --short` 摘要（未授权 push 时以本地工作树打包，画像 P9）+ tar SHA256 + `TS`（M-DE-006）。
- **晋升条件**：
  1. GROUP_D 门控 APPROVED（已满足：后端全量 1831 OK/skipped=4、前端 89 文件/828 用例、构建 exit 0）；
  2. E2 用户当轮明确授权（`PRODUCTION_DEPLOY_CONFIRM=true` + “测试环境”），且发布范围仅含本专题改动（当前 `git status` 仅本专题 13 个产品/测试文件 + 3 个新增测试文件 + 新增迁移/服务文件 + project_workspace 文档；若 E2 时出现其他在途改动，PM 须先与用户确认范围）；
  3. 部署预检与 DEPLOY-004 的迁移 plan 门控通过（见 deployment_plan.md）。
- **无制品库风险**：无中央制品库/镜像仓库（画像 P8 禁容器），制品与提交对应依赖人工记录的 HEAD/tar SHA256/TS 锚点；测试环境单机可接受；CI 归档仅作为记录，不自动部署。旧版回滚依赖目标机 `snapshots/` 保留（至少保留至下一次成功发布）。

## 变更记录
- 0.1.0（2026-12-18）：初版（PHASE_10）。结论：现有 `.github/workflows/ci.yml` 无需修改；新增 17 条后端测试与 8 条前端测试自动进入 CI；无新增依赖/服务/端口/环境变量；CI 仍不部署；登记本专题测试基线证据与测试环境 `recreate` 制品锚点要求。
