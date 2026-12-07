<file_header>
<author_agent>devops-engineer</author_agent><timestamp>2026-12-07T07:59:16+08:00</timestamp><project_name>ocap_cyber_langgraph</project_name><version>1.0.0</version><input_files><file>../architecture/module_design.md</file><file>../architecture/tech_stack.md</file><file>../development/implementation_plan.md</file><file>../testing/e2e_test_report.md</file></input_files><phase>PHASE_10</phase><status>APPROVED</status>
</file_header>
## 现状与影响

现有.github/workflows/ci.yml已安装backend/requirements.txt并执行后端全量、Web测试/构建、小程序测试/构建，main push成功后生成SHA锚定制品。本次无需修改CI配置：新增langgraph==1.2.25由现有安装步骤获取，新增29项由全量runner发现，无新服务或必需环境变量。LangSmith显式禁用，不能把安装langsmith依赖当成授权外发。

## 流水线概览与阶段

Source → 三端检查/测试/构建 → SHA制品及校验 → 人工授权E2部署 → 目标验证。CI不自动部署。

|PIPE|触发|实际命令/行为|成功标准|失败处理|
|---|---|---|---|---|
|PIPE-01|main push、PR、手动|checkout；Python3.13/Node20|源码锚点可追溯|abort-and-notify|
|PIPE-02|backend job|pip install -r requirements.txt；manage.py check --settings=config.test_settings|退出0、Django5.2|abort-and-notify|
|PIPE-03|backend job|python manage.py test --settings=config.test_settings -v 2|baseline零新增失败|abort-and-notify|
|PIPE-04|frontend job|npm ci；主题strict检查；npx vitest run --passWithNoTests；npm run build -- --base=/ocap/|全退出0|abort-and-notify|
|PIPE-05|miniprogram job|npm install --legacy-peer-deps；npx vitest run --passWithNoTests；npm run build:mp-weixin|全退出0|abort-and-notify|
|PIPE-06|main push且三job成功|git archive HEAD:backend；下载同SHA Web包；sha256sum -c SHA256SUMS|全部校验通过|abort-and-notify|
|PIPE-07|另行E2授权|deployment_plan步骤与验证|全通过才发布成功|按计划回滚|

## 环境矩阵

|配置|画像测试环境|
|---|---|
|目标|树莓派raspberrypi，/home/yangyang/ocap|
|运行|现有gunicorn/backend及独立cyber-worker，单实例停机recreate|
|数据|既有MySQL ocap；凭据只从目标配置读取|
|虚拟环境|backend/venv及模板cyber/venv，实际systemd路径预检决定|
|发布|本轮backend-only tar/scp/systemd；不发布客户端、不改nginx/timer/FreeArk|
|授权|需要用户对E2明确授权；本次仅E1，未连接目标|

## 制品管理

CI存GitHub Actions ocap-release-<SHA>，含COMMIT、SHA256SUMS及后端/Web tar。只有已提交并推送、三端CI全过的确切SHA可作为CI发布来源。当前新LangGraph文件尚未提交，现HEAD的git archive不包含它们，不能称现有CI制品已包含本改造；commit/push未授权。

若将来授权发布当前工作树，先冻结并人工核对backend文件清单与SHA256，再按清单打包；记录HEAD加工作树manifest/hash，单独标WORKTREE制品，不能套用旧CI通过状态。排除.env、venv、var、media、uploads、数据库、__pycache__及本地报告；必须含apps/cyber/definitions/{profile,skills}.json、0005迁移和新Python模块。tar清单拒绝绝对路径、..和意外symlink，不覆盖目标运行状态。本轮未生成发布包。

## 当前质量证据

D已APPROVED：后台1517=1514pass+3既有skip，新增29全过；PM独立全量同计数；Web781、mini179通过。引用testing四报告及output/cyber-langgraph-PM-D-final.log，不冒称本代理实跑或远程CI已运行。本轮不重复测试。
