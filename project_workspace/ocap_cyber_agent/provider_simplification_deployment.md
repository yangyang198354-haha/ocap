# 火山统一配置与独立本地识别部署记录

日期：2026-12-05。状态：**已部署并验证**。最终后端代码 `964f264`，对应 GitHub CI 全绿后于 18:43:17 启用带软件资源保护的本地识别服务；Web 产物为相同前端源码的 `421b156` 构建。用户授权范围为代码实现、全量回归、提交推送及 GitHub 全绿后的树莓派测试部署。云端 API Key 尚未填写，LLM/embedding 真实调用未验证。

## 已完成的 CI 门槛

- 代码 `3fc429a`：本地回归通过，GitHub run `47507826966` 的 Web/小程序成功，后端发现先前遗留未提交的小程序 stream 文件，因此未部署。
- 补齐相关 stream 工具及单元测试后的 `421b15633cc1b57cbb6c00a92a2f3561ccdef23f`：[run 47508264000](https://github.com/yangyang198354-haha/ocap/actions/runs/47508264000) Backend、Web frontend、Mini program 全部 completed/success；已通过 check-runs API 独立核对三项结果。此后才连接测试机执行部署。

## 执行、回滚与重试

首次锚点 `20261205181740`：CI 门控及三项制品 SHA256 均通过，18:20:50 快照验证完成，18:22:32 独立 local-venv 安装完成。依赖仅安装到 `/home/yangyang/ocap/cyber/local-venv`，没有变更 FreeArk venv。切换 Web 后出现 403（静态目录继承了快照用的 umask 077，nginx 无读取权限），脚本自动恢复原 Web、后端代码与 worker.env，停用并移除新增单元；最终 `ROLLED_BACK`。已核验 ocap/Freeark 恢复 200，既有服务 active。

修正部署脚本，仅将待发布 Web 静态树的目录/文件设为 755/644，快照和环境配置保持私有。脚本本地编辑引入的 CRLF 被 bash -n 拦下，尚未执行；统一为 LF 后再次通过语法检查。

第二次锚点 `20261205182413`：18:25:19 快照验证完成，18:25:20 独立依赖已满足，18:25:45 `DEPLOYED_SUCCESSFULLY`。没有新增数据库迁移，没有改 nginx、FreeArk 代码、服务或密钥；只启动赛博自己的本地识别单元，并重启 ocap backend/worker。

后续资源核验发现 memory cgroup controller 缺失，因此先停止本地识别单元、补充软件资源保护，并按用户门槛重新回归及等待 CI。backend、worker、FreeArk 保持 active，Web 继续使用新版统一 Key 页面。

## 真模型结果与隔离证据

- 第二次 OCR：8.63s，识别生成的公开测试图 `OCAP 12345` 成功。
- 英文公开 WAV：6.04s，81 字符；同一音频转 MP3：4.56s，81 字符。
- 中文公开 WAV：3.28s，14 字符，包含中文。
- 样例来自 sherpa-onnx 官方脚本引用的公开模型仓库，未使用用户录音；[官方脚本](https://github.com/k2-fsa/sherpa-onnx/blob/master/scripts/sense-voice/run.sh)。测试图由本次生成，未调用远端 OCR/ASR。
- ASR int8、tokens、OCR 三个 ONNX 文件的 SHA256 在前后对比中全部一致。服务读取这些文件，执行代码来自赛博自己的独立 venv。
- Unix socket 和运行目录仅部署用户可访问（socket 实测 0700）。无新增 TCP 监听端口，CPUQuota 为一个 CPU、Nice=15、TasksMax=32；memory cgroup 缺失的事实及软件补偿见交付记录。
- Freeark 始终 active，8080 探针前后 200；部署后探针约 0.006s。没有重启或停止任何 Freeark 单元。

## 制品、预设与快照

部署源码为 Git 提交归档，后端增量 tar、Web dist tar、运维 tar 分开通过 scp 上传，SHA256：

- backend：`ec1910ec2b57ab2b953bef785a9c4228d109cf8b14a49e9a9e1f85698ab54af3`
- frontend：`d8878f9d19b194d9c983235bfcd7d451df1dcb2a530f3bdf6edf3b1765c4b2f9`
- ops：`a7dd544513614d4408e8cdf05f1dce19792f174a19688571357ad2719e645c63`

非密钥部署预设为火山对话 `doubao-seed-2-1-pro-260915`、现有火山 embedding 接入点、ASR/OCR 只读路径和私有 socket。没有复制 FreeArk Key；管理员仍需在后台填写自己有相应模型权限的统一火山 Key，才能验证云端 LLM/embedding。

`/home/yangyang/ocap/snapshots/` 保留两次 backend/Web/worker.env/nginx 配置/版本标记快照及共享模型哈希；旧 Web 目录保留 `ocap.old.20261205182413`。代码快照排除 venv、.env、var，回滚不会用快照覆盖运行时业务文件或反向迁移数据库。保留至少 7 天。部署脚本及原始制品位于本机 `output/cyber-provider-release-421b156/`，目标临时目录 `/tmp/ocap-provider-421b156/`。

若部署后管理员已修改配置或资料，长期回滚需重新核对数据兼容性，不自动回退这些用户写入。

## 最终资源保护部署与验收

后端全量 1418 项通过（3 个 Windows 环境跳过），Web 761 项、小程序工作区 176 项及两项构建通过。补丁 [964f264 的 CI run 47510223816](https://github.com/yangyang198354-haha/ocap/actions/runs/47510223816) Backend、Web、Mini 三项全部 success 后才执行增量部署；该补丁不改变 Web/小程序源码。

增量 tar 仅两份本地推理运行代码及一份测试，SHA256 `a981066edab1c7ca5c1f9b06c0f229422997ccc70882c51125e1a3f9683917d2`。目标两份运行文件的字节哈希与该 tar 一致；Git 在 Windows 归档时按属性导出 CRLF，与 Git blob 按 LF 规范化比对后内容完全一致。

锚点 `20261205184205`，快照 `/home/yangyang/ocap/snapshots/local-guard-before-20261205184205.tar.gz`。更新后重启 ocap backend/worker，启用自己的 local 服务；失败保护为恢复补丁前代码并保持 local 停止，不重新运行无软件资源保护的推理。18:43:17 输出 `GUARD_DEPLOYED_SUCCESSFULLY`，实际未触发本次补丁回滚。

| 真机样例（全部为公开/生成数据） | 结果 |
|---|---|
| 英文图 OCR | 8.40s，10 字符，含 12345 |
| 中文图 OCR | 6.86s，11 字符，含“业主”与 12345 |
| 英文 WAV | 5.93s，81 字符 |
| 同样例转 MP3 | 2.72s，81 字符 |
| 中文 WAV | 2.55s，14 字符 |

采样观测：子进程峰值 RSS `573833216` 字节（547.25MiB），主机最低可用内存 `778452992` 字节（742.39MiB），均未触发软件保护阈值。采用独立进程、先准入再传大载荷、640MiB 子进程 RSS 检查及 256MiB 主机内存底线，100ms 采样；不把它描述为内核瞬时硬限额。CPU 与 PIDs controller 存在，原 MemoryMax 声明保留用于未来内核支持，但当前不据此声称内核内存限制生效。

验收脚本对内网 8090 和外网 `https://ai-freeark.xin` 分别检查：3 条 SPA 路径均 200，5 项入口/Cyber/配置页 JS/CSS 均 200 且 SHA256 与磁盘产物一致，两个未认证 API 均为 401；发布产物存在“火山引擎 API Key”新页面。配置页入口为 `/ocap/admin/cyber/provider-config`。

backend、worker、local、freeark-backend 均 active，local 已 enabled；无 failed 单元，backend/local 自 18:42 起错误级 journal 无记录。TCP 仍仅原有 8000/8080/8090/9000，local 使用私有 Unix socket。FreeArk 内外网健康状态与基线一致，共享五份模型/配套文件哈希仍全部一致。

只读配置核对：`mode=ark_local`、`configured=false`、`key_present=false`，知识库资料数和索引数均 0；因此没有旧索引需要重建，也没有真实资料送到远端。本轮未发起付费云端探测。管理员在后台填写统一火山 Key 并点击“检测连接”后，才能验证 LLM/embedding 授权及实际连通；本地 ASR/OCR 已无需 Key。
