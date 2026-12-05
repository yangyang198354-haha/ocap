# 统一火山 Key 与独立本地识别交付记录

日期：2026-12-05。当前阶段：本地全量回归通过，代码 `964f264` 对应 GitHub CI 三项全绿后已部署测试环境，本地识别服务已启用并真机复验通过。云端仍待管理员填写自己的火山 API Key，未复制 FreeArk Key。

## 已实现

- 管理后台默认只填写一个火山 API Key；域名/模型是部署预设，ASR/OCR 不要求远端 Key。保存不调用模型，也不重启服务；显式“检测连接”才发两个最小模型请求，并限制检测频率。
- 对话预设为火山 `doubao-seed-2-1-pro-260915`；向量默认 `doubao-embedding-vision-251215`，部署时可设为账号已有 embedding 接入点。没有复制 FreeArk API Key。Key 必须有权访问两个预设；实际连通性须使用管理员自行配置的 Key 验证。
- 向量适配 `/embeddings/multimodal`、逐文本请求、单对象返回、顺序/归一化/维度校验和包含接口类型的指纹。保留标准接口及显式 legacy 回退。
- 沿用旧数据库字段保存统一 Key，无新增迁移。不同历史 Key 在新模式下明确冲突，只有管理员显式输入新 Key 才统一替换；空输入保留已有 Key。
- 新增 `ocap-cyber-local.service` 与独立虚拟环境依赖清单。通过私有 Unix socket 通信，模型文件只读；一次一个推理子进程，每请求结束退出，超时可终止，不让 gunicorn 各加载模型。
- ASR 使用现有 SenseVoice int8 权重，ffmpeg 将 WAV/MP3 标准化为 16kHz 单声道；不使用 shell 拼接命令，解码有时间/大小限制。OCR 使用现有 RapidOCR 权重和赛博自己安装的运行代码。
- 文字 PDF 无需 OCR；扫描/混合页面补充本地 OCR。已有文字但 OCR 补充失败时保留文本，并在管理员资料状态显示“解析不完整”；原索引模型不同仍拒绝混用，不自动删除或重建资料。
- 服务状态分别显示本地模型文件就绪与云端验证结果，不把已保存 Key 等同于模型可用。Windows 缺 Unix socket 时正确降级。

## 回归与修复

| 范围 | 最终结果 |
|---|---|
| 后端全量 | 最终资源保护版本 1418 tests，OK，skipped=3；64.964s（首版 1415 项通过） |
| Web 全量 | 81 files / 761 tests，全通过；222.41s |
| 小程序工作区全量 | 27 files / 176 tests，全通过；22.56s |
| Web 生产构建 | 通过，`VITE_API_BASE=/ocap/api/v1`、base `/ocap/` |
| 小程序构建 | 通过；未发布微信小程序 |
| 迁移漂移、主题生成、diff 检查 | No changes detected / 通过 |

后端使用 `output/cyber-venv` 的 Django 5.2 和 SQLite 内存库，Windows 临时目录为已批准的短路径。3 个跳过包含已有 2 个及新增 Linux-only Unix socket 实跑项；该项会由 Linux CI 执行。新增测试覆盖统一 Key 脱敏与空值保留、冲突、模型必需项、向量返回及指纹、显式检测/权限/限频、本地协议大小限制、解码参数、后台实际交互。

首轮发现并修复 Windows 缺 AF_UNIX 导致的 2 个状态接口错误；Web 首轮发现一处边框简写不满足既有主题检查，修复后重新全量通过。未通过降低测试要求掩盖失败。

检查前序 main 的 GitHub run `47504097488`，原失败为小程序赛博 API 定义未提交，导致双端接口契约检查失败。首次修复运行 `47507826966` 的 Web/小程序均通过，后端继续定位到依赖的 `miniprogram/utils/cyberStream.js` 也未提交（其余后端测试通过）。已完整核对该契约测试的两个客户端 API 与两个 stream 源码引用，补入原有 API、stream 工具及对应 stream 单元测试；没有跳过契约检查。其余既有小程序页面、导航和测试改动保留。小程序本地 176 项涵盖这些在途页面，GitHub 将对本次实际提交快照独立测试，不把两者混为同一源码范围。

本地日志：`output/cyber-provider-regression/`。不连接业务数据库做自动回归，不调用真实微信、短信、邮件或付费 AI。部署后再验证 Linux 本地模型与资源基线。

## 部署门槛及范围

用户明确要求本次提交 GitHub CI 全绿后才部署。需要保存精确 commit/run/check 证据。部署新增仅赛博本地服务、独立 venv、自己的环境预设；更新 Web、后端与必要 worker；不改动 FreeArk 文件、venv、服务、密钥、端口或数据库。

部署前生成后端/Web/赛博配置与受影响单元快照。模型路径按计划只读引用，保留旧数据库字段和旧依赖环境，失败时可回到旧代码、Web、配置及单元。ASR/OCR 真实样例、服务内存/超时和 FreeArk 健康都应在部署窗口验证并补记。

## 树莓派资源限制复核

提交 `421b156` 的 GitHub run `47508264000` 三项全部 success 后才开始部署。真模型 OCR、WAV/MP3、中文识别通过；共享模型哈希全部未变。随后核实该 Pi 的 cgroup controller 只有 `cpuset cpu io pids`，没有 memory，尽管 systemd 显示 MemoryAccounting=yes、MemoryMax=768MiB，实际 MemoryCurrent/Peak 为 not set，不能据声明值声称内存限制已生效。

因此先停止新建的本地识别服务，保留 backend/worker/FreeArk 运行，再补充：启动前要求可用内存至少 896MiB；推理期间以 100ms 间隔检查子进程 RSS（640MiB）和主机可用内存底线（256MiB），触发即结束隔离子进程；读取预算失败时拒绝新推理。采用两阶段协议，先用 ≤1KiB 的控制帧取得名额与预算，才发送大块数据，避免忙碌请求同时在服务端累积音频/图片。此为软件采样保护，不能称为内核瞬时硬上限；没有修改内核参数或重启 Pi。

新增三项资源/协议回归，后端完整重跑 1418 项通过。Web、小程序源码与此前全量通过版本相同；补丁提交 `964f264` 的 [GitHub run 47510223816](https://github.com/yangyang198354-haha/ocap/actions/runs/47510223816) 三项全部 success 后才启用服务。真机中英文 OCR、中文/WAV/MP3 均通过，采样子进程峰值 547.25MiB、主机最低可用内存 742.39MiB。最终部署证据另见 [部署记录](provider_simplification_deployment.md)。
