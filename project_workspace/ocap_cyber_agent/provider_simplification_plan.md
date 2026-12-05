---
feature: ocap_cyber_provider_simplification
doc_type: proposal
status: IMPLEMENTING
date: 2026-12-05
owner: current-session
---

# 赛博 AI 服务与配置简化方案

## 目标与已确认决定

用户要求参考 FreeArk：LLM、embedding 使用火山引擎服务；ASR/OCR 利用树莓派已有模型；后台只需要配置 API Key。用户已明确选择“共用只读模型文件，赛博独立进程”。方案已由用户授权实施：修改代码、三端全量回归、提交推送，并在对应 GitHub CI 全绿后部署测试环境。部署不复制 FreeArk 密钥。

该决定替代原方案“ASR/OCR 也必须走外部供应方”的选择。保持 FreeArk 业务独立、赛博资料/数据库权限、回答隐私检查与 180 天管理员审计规则。

## 已核实的现状

2026-12-05 对本地 FreeArk 源码及树莓派进行只读核查，未输出或复制密钥、未调用付费模型。

- FreeArk 服务为 `freeark-backend.service`，工作目录 `/home/yangyang/Freeark/FreeArk`，一个 uvicorn worker；未发现单独命名的 ASR/OCR systemd 服务。ASR/OCR 是应用内模块，不是已有的独立通用 HTTP 服务。
- ASR：`sherpa-onnx 1.13.3`，模型目录 `/home/yangyang/Freeark/FreeArk/FreeArkWeb/backend/freearkweb/models/sense_voice_small/`，`model.int8.onnx` 约 229MiB 和 `tokens.txt` 均已存在。
- OCR：`rapidocr-onnxruntime 1.2.3`、`onnxruntime 1.27.0`，检测/识别/方向三个 ONNX 文件存在于 FreeArk venv 的 `rapidocr_onnxruntime/models/`。需同时定位并复用识别字典等配套只读资源，不能只检查权重文件。
- `/usr/bin/ffmpeg` 已存在，可用于音频格式标准化；使用其可执行文件，不使用或改动 FreeArk venv。
- FreeArk 实际对话预设：`https://api.deepseek.com/v1`，`deepseek-v4-flash`；向量预设：`https://ark.cn-beijing.volces.com/api/v3`，API style 为 `doubao_multimodal`，使用账号专属接入点。两类密钥分别配置且不同。因此不能宣称 FreeArk 当前两项都已用火山、同一个 Key。
- 赛博原配置四类均为空；当前标准 `/embeddings` 实现不能直接套用 FreeArk 的火山多模态向量配置。
- 树莓派 4GB RAM，调查时 available 约 1.2GB、swap 已满。共用文件不保证推理工作内存共用，独立进程仍要测量内存及对现有业务的影响。

## 目标结构

| 能力 | 新实现 | 管理员操作 |
|---|---|---|
| 对话、专家回答、隐私检查、风险分析 | 赛博独立调用火山对话接口 | 填写统一火山 API Key |
| 文档及问题向量化 | 赛博独立调用火山向量接口，适配 FreeArk 的多模态请求格式 | 复用同一 Key，模型/接入点由部署预设 |
| 语音识别 | 赛博独立本地推理进程加载已有 SenseVoice int8 只读模型 | 无 Key；显示就绪/不可用/繁忙 |
| 图片与扫描件 OCR | 同一赛博本地推理服务加载已有 RapidOCR 只读资源 | 无 Key；显示就绪/不可用/繁忙 |

Web/小程序 → ocap 后端 → 现有任务/编排与权限校验 → 火山 LLM/embedding，或赛博本地 ASR/OCR 服务。FreeArk 的服务、接口、venv、知识库、向量索引、配置和业务数据库均不参与赛博请求。

## 后台配置与预设

1. 默认页面改为“火山引擎 API Key”一个密码输入框，配“保存”和“检测连接”。已有 Key 只显示已设置/末尾脱敏；空输入保持原 Key，不自动读取 FreeArk 的凭据。
2. 显示四项独立状态：对话、向量、ASR、OCR。区分“已保存”“预设缺失”“验证通过”“Key 无权访问模型”“本地模型不可用”；不能把有 Key 等同于可用。
3. 两类远端能力共用赛博自己的 Key，前提是该 Key 所属项目有权使用两个预设模型/接入点。若权限不符，准确提示，不自动借用 FreeArk 的 Key，也不要求为本地 ASR/OCR 填 Key。
4. 火山域名、区域、接口类型、LLM 模型及 embedding 接入点由部署预设提供。默认页面不再要求填写 URL、主机白名单或模型名；高级运维设置可折叠、只对管理员开放，容量参数保留默认值。
5. API Key 无法单独决定区域和模型。embedding 可参考现有 FreeArk 的非密钥预设，部署到赛博自己的配置；账号专属接入点不硬编码进通用源码。LLM 按用户要求改走火山，具体已开通的模型/接入点需在实施前定好，不能把 FreeArk 当前的 DeepSeek 直连模型名照搬到火山。
6. 保存 Key 不应重启后端或 FreeArk。短缓存刷新配置即可生效；仅本地推理参数/容量变更按需重启赛博对应服务，操作移到高级区。
7. 新 Key 不进代码仓库、浏览器持久存储或日志；沿用管理员权限和脱敏审计。

## 本地推理隔离

- 新增独立 `ocap-cyber-local.service`，虚拟环境、缓存与临时目录均位于 `/home/yangyang/ocap/cyber/`，不复用 FreeArk 的 Python 环境或正在运行的识别器。
- 通过 `/run/ocap-cyber/` 下受权限保护的 Unix socket 对接 ocap 后端及 worker；不对外开放端口，不复用 8000/8080/9000，不让外部用户直接调用推理服务。
- systemd 显式将所需 FreeArk 模型/字典路径设为只读；可写目录仅赛博运行目录。禁止首次请求自动下载、覆盖或升级已有模型，禁止向 FreeArk venv 写缓存。
- 独立 venv 按现有已验证版本安装需要的依赖，先核对 aarch64/Python 兼容性。即使读取 OCR 包内模型，运行代码仍来自赛博自己的依赖安装。
- 单推理进程、全局并发先限定 1，ASR 和 OCR 共用准入限额，采用有界队列、超时和取消。惰性加载、空闲释放策略与 CPU/内存限制经 Pi 压测决定；不可将四个 gunicorn worker 各加载一份模型。
- 系统级 `CPUQuota`、`MemoryHigh/MemoryMax`、低优先级等只作用于赛博服务。单进程也可能同时驻留两套引擎，资源不足时回收空闲模型或采用可退出的受控推理子进程；不依赖“共用文件”来保证内存占用。
- 推理服务停止/繁忙仅影响对应语音/文档处理，文字问答仍可用；不得重启或停止任何 FreeArk 服务。保留部署前后现有业务探针与资源基线。
- 当前模型位于 FreeArk 部署树和 venv，后续 FreeArk 更新可能改变路径。使用部署清单和校验值检查，缺失时准确报不可用，不自动重载 FreeArk 或修改其路径；将来可单独迁移到共享只读模型目录，需另行计划。

## 必需的接口适配

1. **火山 embedding**：参考 FreeArk `_DoubaoMultimodalEmbeddings`，使用 `/embeddings/multimodal`，每段文本单独请求，解析 `data.embedding`；保留赛博的向量归一化、维度检查、模型指纹和消息/时间限额。保持标准接口与多模态接口的预设区分，不能混用返回结构。
2. **火山 LLM**：复用兼容 Chat Completions 的适配，默认火山地址与已开通模型；校验超时、错误及结构化隐私检查输出。保留回答脱敏后才向用户发送的门控及公开处理进度。
3. **音频**：当前浏览器 WAV 保留浏览器采样率，小程序使用 MP3；必须统一为 16kHz、单声道 PCM 后送本地 ASR。服务端用已有 ffmpeg 有界解码/重采样，禁止字符串拼接 shell 命令，限制音频时长、输出大小和执行时间，离页取消能停止处理。
4. **文档**：DOCX/文字 PDF 优先提取文字；PDF OCR 依据页内图片及文字情况补充，避免每页无条件 OCR。低文字量页/扫描页、独立图片走本地 OCR；混合页面用覆盖测试避免只因已有文字就漏掉图片信息。文字提取成功时不因 OCR 可选补充失败丢弃已有文本，但必须标明解析不完整，不将不完整材料误标为完整索引。
5. **RAG**：更换 embedding 模型/接口预设时检测指纹变化。旧索引禁止混用；管理员明确启动赛博自己的重建，先生成新版本、验证后切换，避免无提示删除或重建全部资料。绝不读取/改写 FreeArk 索引。

## 改动与实施顺序

1. 更新需求/故事和架构决策：以本方案及用户只读模型复用答复为来源，确认火山 LLM 预设。
2. 后端配置兼容：引入统一 Key 与部署预设，兼容已有配置行；保留旧 ASR/OCR 字段但停止作为必填，暂不删列，便于回滚。禁止静默合并已有不同密钥；遇历史不一致先报配置冲突。
3. 完成火山向量/对话适配、本地推理服务及 WAV/MP3 标准化。
4. 简化后台页面、分能力状态检测；显式“检测连接”才发最小付费请求，普通打开/保存页面不调用模型。
5. 验证：统一 Key 权限、向量排序/维度及模型切换、中文语音、48kHz WAV/MP3、DOCX/文字 PDF/扫描 PDF/混合页/图片、权限/脱敏/取消/超时、MySQL 迁移（如有）、Pi 并发与 FreeArk 基线。先用假提供商做回归，再在授权下做最小真实火山验证。
6. 产出精确部署清单、快照与逆序回滚；部署时只增加赛博本地服务和自己的配置，不改 FreeArk。当前页面已部署的版本继续运行，后续部署另按当轮授权执行。

## 验收结果应达到

- 管理员只填一个有相应模型权限的火山 API Key，地址和模型已由部署预设，文字问答与 RAG 可用。
- ASR/OCR 无任何远端 Key，使用已存在的本地模型；依赖未就绪时逐项报错，不拖垮文字问答。
- 共用只读文件，不共用应用进程、venv、配置或业务数据；赛博服务停启不影响 FreeArk，负载测试符合事先记录的现有业务基线。
- 现有隐私门控、管理员权限、保留期和资料撤销语义保持可测；用户页面不恢复已要求移除的告知段落。

参考：FreeArk `api/asr_service.py`、`api/rag_service.py`、`api/langgraph_chat/orchestrator.py`；火山官方 [Base URL 与鉴权](https://docs.volcengine.com/docs/ark/base-url-and-authentication?lang=en)、[对话 API](https://docs.volcengine.com/docs/ark/chat-api?lang=en)、[官方 SDK 向量调用说明](https://github.com/volcengine/ark-runtime-go/blob/main/docs/usage.md)。
