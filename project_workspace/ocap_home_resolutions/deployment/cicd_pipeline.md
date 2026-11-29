<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-11-29T16:39:04.9497370+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>1.0.0</version>
  <input_files><file>architecture/module_design.md</file><file>testing/e2e_test_report.md</file><file>testing/integration_test_report.md</file><file>development/code_review_report.md</file></input_files>
  <phase>PHASE_10</phase>
  <status>APPROVED</status>
</file_header>

# Web 首页与决议 CI/CD 计划

## 现状与阶段

GitHub Actions 在 main 的 push、pull request 或手动触发时运行。天气用例由现有 Vitest 流程加载测试替身。本次沿用工作流、依赖和已有构建参数。测试环境发布使用获批后的人工步骤。

| 阶段 | 位置与触发 | 验证与失败处理 |
|---|---|---|
| PIPE-01 准备 | CI，每次工作流触发 | 检出被测提交。使用现有 Python 3.13、Node 20 与依赖安装步骤。失败中止作业。 |
| PIPE-02 Django | CI，backend | `python manage.py check --settings=config.test_settings`，`python manage.py test --settings=config.test_settings -v 2`。命令失败中止作业。 |
| PIPE-03 Web | CI，frontend 及仓库根 | frontend 运行 `npm ci`，仓库根运行 `node scripts/themes/build.mjs --strict --check`，frontend 运行 `npx vitest run --passWithNoTests` 和带 `VITE_API_BASE=/ocap/api/v1` 的 `npm run build -- --base=/ocap/`。任一步失败则修复后重跑。 |
| PIPE-04 小程序 | CI，miniprogram | `npm install --no-audit --no-fund --legacy-peer-deps` 后运行 `npx vitest run --passWithNoTests`。失败中止作业。 |
| PIPE-05 构建制品 | 获准后在开发机运行 | 按 DEPLOY-001 从已验证工作树生成静态包，记录 SHA-256 和源码标识。 |
| PIPE-06 发布与验收 | 获准后在树莓派测试环境操作 | 核验制品、保存快照、切换目录，按部署计划执行冒烟。有异常按相应步骤回滚。 |

## 环境与制品

| 项 | 树莓派测试环境 |
|---|---|
| 静态目录与 API | `/home/yangyang/ocap/web/ocap`，`/ocap/api/v1` |
| 访问入口 | 按项目画像 P7 的内网 HTTP 和外网 HTTPS 入口 |
| 天气外部依赖 | 由浏览器访问天气来源。目标环境真实可达性及权限归 MAN-01 验收 |
| 授权 | 按 P7、P9 在 E2 获当轮明确授权 |
| 保留 | 开发机保存 `ocap-web-<HEAD短号>-<TS>.tar.gz` 及摘要。目标机保留 `snapshots/web-<TS>.tar.gz` 至少 7 天，发布记录连接新包、旧入口和快照三份摘要 |

推送获准后可核对远端提交与制品源码。仅发布获准工作树时，记录完整 HEAD、相关工作树差异和新文件清单，不要求推送。

## 本地门控

GROUP_D 已通过。Web 隔离基线 652/652，全量 670/670。最后一次深色主题样式调整后专项 60/60，真实 Chromium 复验 1280px、390px 与两种深色主题。Django 契约及接口 70/70，小程序 158/158。标准 Web 构建 16.45 秒，退出 0。Windows 本地 Django 全量有一项既有历史文档检查不稳定，单独复跑通过。
