<file_header>
  <author_agent>devops-engineer</author_agent>
  <timestamp>2026-12-03T16:26:25.1835454+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>1.0.0</version>
  <input_files><file>architecture/architecture_design.md</file><file>architecture/module_design.md</file><file>architecture/tech_stack.md</file><file>development/implementation_plan.md</file><file>testing/test_plan.md</file><file>testing/unit_test_report.md</file><file>testing/integration_test_report.md</file><file>testing/e2e_test_report.md</file><file>phase_status.md</file></input_files>
  <phase>PHASE_10</phase>
  <status>APPROVED</status>
</file_header>

## 现状与影响

沿用 `.github/workflows/ci.yml`：main push、PR、手动触发；backend、frontend、miniprogram 三个并行 job，只有测试/构建，没有自动部署。A/B/C/D 已 APPROVED；D 为 PASS_WITH_CONDITIONS，本计划不关闭其环境/人工条件。PM明确授权本次最小CI修改：

- backend 原 apt 步骤追加 `fonts-noto-cjk`，验证实际 `/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc` 可读，通过 GITHUB_ENV 配置 `APPROVAL_PDF_FONT_PATH`；安装后用产品 `resolve_pdf_font()` 检查，字体缺失直接失败，不靠跳过PDF成功测试放行。
- 检查实际 Django 为5.2；requirements 本身仍为 `>=5.2,<6.0`，不改版本/锁文件。测试使用 `config.test_settings`，不访问目标MySQL。
- mini原vitest后追加 `npm run build:mp-weixin`；调用既有 `scripts/uni.cjs` 设置平铺源码 `UNI_INPUT_DIR`，不升级uni依赖、不发布微信版本。

不新增产品包，pypdf/fitz仅为D/PM已有本地验收工具。CJK包与路径由PM于2026-12-03核实 [Ubuntu官方包](https://packages.ubuntu.com/en/noble/fonts-noto-cjk)，本agent未联网或安装。ubuntu-latest实际镜像上的安装和PDF探针仍待云端运行。

## 流水线概览

现有自动范围：[Source] → 三个并行分支 [后端依赖/版本/字体/系统检查 → 全部Unit+Integration+E2E+Smoke]、[Web主题检查 → vitest → Build]、[mini vitest → Build]。

人工发布范围：全部CI结果评审 → Package/校验和 → 用户明确授权及E1批准 → 测试环境单实例就地更新 → Smoke → 人工E2E/发布验收。GitHub Actions不增加Deploy job；不虚构staging或生产环境。

## 阶段定义

下表10个逻辑阶段；PIPE-02～06沿用现有job结构，不为分层重建流水线。失败统一 abort-and-notify：停止相应job/发布，使用Actions失败结果通知负责人；不跳过失败继续部署，不使用continue-on-error。

| PIPE | 阶段 | 触发条件 | 命令/位置 | 成功标准 | 失败处理 |
|---|---|---|---|---|---|
| PIPE-01 | Source | main push/PR/workflow_dispatch | actions/checkout@v4 | 记录提交；工作树来源可追溯 | abort-and-notify |
| PIPE-02 | 依赖/静态检查 | Source成功 | backend:原apt/pip安装、`python manage.py check --settings=config.test_settings`；版本/字体探针；根目录 `node scripts/themes/build.mjs --strict --check` | 全部exit0；Django5.2、字体可用 | abort-and-notify |
| PIPE-03 | Backend Unit | 02成功 | backend: `python manage.py test --settings=config.test_settings -v 2` 中unit | 原全量命令exit0，保留所有用例 | abort-and-notify |
| PIPE-04 | Integration | 同03，同一次runner | 同上integration；两端 `npx vitest run --passWithNoTests` | 原全量测试exit0，新增签字测试不skip | abort-and-notify |
| PIPE-05 | E2E/Smoke | 同03，同一次runner | 同上后端e2e/smoke、两端组件旅程 | 自动测试exit0，不代替真机/纸张验证 | abort-and-notify |
| PIPE-06 | Build | 对应客户端测试成功 | Web: `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/`；mini: `npm run build:mp-weixin` | exit0，frontend/dist及mini dist/build/mp-weixin存在 | abort-and-notify |
| PIPE-07 | Package | 三job成功并完成发布评审 | 开发机tar/sha256sum，见deployment_plan | 同一版本manifest+两份tar+校验和 | abort-and-notify |
| PIPE-08 | Deploy 测试 | E1批准、用户授权、预检通过 | deployment_plan DEPLOY-001～005，E2执行 | 逐步成功，不包括mini发布 | abort-and-notify；有变更按回滚计划 |
| PIPE-09 | Smoke | 部署成功 | 存活/日志/入口/认证签字/PDF，见计划 | 所有检查通过 | abort-and-notify；记录DEPLOYED_WITH_ISSUES交PM |
| PIPE-10 | 人工E2E/放行 | 09通过 | MAN-SIG-01～04及mini渠道检查 | 每项有设备/版本/证据与确认人 | abort-and-notify；保持release hold |

## 环境矩阵

| 配置项 | 测试（画像P7唯一已存在的目标环境） |
|---|---|
| 主机/路径 | 树莓派；`/home/yangyang/ocap/{backend,web,snapshots}` |
| 运行 | 单既有ocap-backend单元、gunicorn127.0.0.1:9000；nginx8090静态web/ocap |
| 资源 | 不调整实例/资源；部署预检可用磁盘≥2GB、内存≥500MB（skill阈值）；样张生成时复核OOM/临时磁盘 |
| 数据库/外部依赖 | 既有MySQL ocap；短信console；不调用真实短信/邮件/微信接口做CI测试 |
| 配置来源 | 目标backend/.env，systemd既有配置；不输出值。中文字体可用系统候选，或显式APPROVAL_PDF_FONT_PATH |
| 本地状态 | 保护.env、venv、var、附件/用户文件和数据库；代码快照不能覆盖这些状态 |
| 部署需确认 | 是；当前E2 NOT_AUTHORIZED，等待部署授权 |
| 同机共存 | Freeark既有服务/端口/目录/库全部保留，不改nginx配置或timer |

CI runner是验证执行器，不是新增部署环境。mini是独立客户端交付渠道，不把服务器tar更新当成微信发布。

## 制品管理

无已登记制品库；后端打包源码、目标沿用既有venv运行，不新增依赖安装阶段；Web在开发机/CI构建，避免树莓派本地构建风险。本次依赖不变；若目标venv不满足声明，停止并由PM另行确定依赖变更/回滚，不现场升级。现有CI不上传持久制品，不能假称已建立晋升仓库。

采用skill既有snapshots目录，`backend-<TS>.tar.gz`、`web-<TS>.tar.gz`是回滚锚点；发布包 `ocap-backend-<REV>.tar.gz`、`ocap-web-<REV>.tar.gz`，manifest记录完整HEAD、工作树清单、包SHA256及构建参数。待授权push后记录远端main核验；未授权push则按skill记录本地HEAD+工作树摘要，不自行push。数据库快照使用独立私有文件并保留迁移前/回滚前两份，包含签字与模板，不上传CI artifact。

晋升条件：三job真实结果及基线审查、全部新增测试成功、四项人工验收和Django5.2/目标CJK条件均明确记录；CI若因旧基线失败保持失败，不通过配置掩盖，交PM处理。当前云端未运行，不能称CI已绿。D已实测45新增全pass；后端1328=1321pass+5旧fail+2旧skip，mini171pass，Web组合728=724pass+4旧fail（组合而非一次全728）。两端build为C/PM冻结产品后真实exit0，六页真实业务PDF解析/看图通过；这些证据不等于目标/Linux/微信验收。
