# 火山统一配置与独立本地识别部署记录

日期：2026-12-05。状态：Web/后台已部署，新增本地识别服务因补充内存保护而暂时停止，等待资源保护提交 CI 全绿再启用。用户授权范围为代码实现、全量回归、提交推送及 GitHub 全绿后的树莓派测试部署。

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

资源保护启用后的最终 CI、内外网与实际推理复验待追加。若部署后管理员已修改配置或资料，长期回滚需重新核对数据兼容性，不自动回退这些用户写入。
