<file_header>
<author_agent>devops-engineer</author_agent><timestamp>2026-12-08T08:14:37+08:00</timestamp><project_name>ocap_cyber_observability</project_name><version>1.0.0</version><input_files><file>../architecture/module_design.md</file><file>../development/implementation_plan.md</file><file>../testing/e2e_test_report.md</file></input_files><phase>PHASE_10</phase><status>APPROVED</status>
</file_header>

## 现状与影响
现有.github/workflows/ci.yml已覆盖三端测试与构建及SHA制品；本轮无新增依赖、服务、CI配置或必需环境变量，不修改工作流。新增process/诊断及双端测试由既有runner自动发现。CI只测试/打包，不自动部署。

## 流水线
Source → 后端检查/全量、Web测试/构建、小程序测试/构建 → SHA制品 → 另行授权E2 → 目标验证。
|PIPE|现有行为|成功标准|失败|
|---|---|---|---|
|01|main push/PR/manual，checkout，Python3.13/Node20|源码SHA一致|abort-and-notify|
|02|backend pip install -r requirements.txt；manage.py check --settings=config.test_settings|退出0、Django5.2|abort-and-notify|
|03|manage.py test --settings=config.test_settings -v 2|baseline零新增失败|abort-and-notify|
|04|frontend npm ci；主题strict检查；npx vitest run --passWithNoTests；VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/|测试及真实构建退出0|abort-and-notify|
|05|miniprogram npm install --legacy-peer-deps；npx vitest run --passWithNoTests；npm run build:mp-weixin|测试/编译退出0，不等于微信发布|abort-and-notify|
|06|main push三job成功，git archive HEAD:backend及同SHA Web包，SHA256SUMS校验|完整同SHA|abort-and-notify|

## 环境矩阵
仅画像P7测试Pi，/home/yangyang/ocap，既有backend与cyber-worker（双venv、同源码）及web/ocap静态。物理tar/scp/systemd单实例recreate；需维护窗口。无生产、容器、新监控平台、nginx或timer变更。小程序编译产物交既有人工发布流程，ocap-deploy不负责微信发布。

## 制品与版本
远端GitHub Actions ocap-release-<SHA>包含COMMIT、SHA256SUMS、后端与Web包。仅确认已提交/推送且CI全过的SHA可称CI制品。当前改造尚未提交，旧HEAD archive不包含新增观测模块/0006/双端变更。
如未来明确授权发布工作树，先核对允许文件manifest并冻结，记录HEAD+各文件SHA256，标WORKTREE；不可直接打包整个脏工作区。backend排除.env、venv、var、media、uploads、数据库和缓存；必须含observability.py、observation_logs.py、0006_trace_details.py及definitions两JSON。Web只打包同版本构建dist；两包tar拒绝绝对路径、..和symlink。保存hash与旧文件存在性manifest供逐文件恢复。

## 质量证据
D已APPROVED：backend1537=1534pass+3既有skip，新增20全过；PM独立1537同结果151.256秒，output/obs-PM-D-release.log。Web783、mini181全过；C两端真实构建通过。这里只引用报告，不声称本代理执行测试、远端CI或设备验收。CR463维护MINOR保留。
