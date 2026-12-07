<file_header>
  <author_agent>system-architect</author_agent><timestamp>2026-12-06T18:40:22+08:00</timestamp>
  <project_name>ocap_cyber_langgraph</project_name><version>1.0.0</version>
  <input_files><file>../requirements/requirements_spec.md</file><file>../requirements/user_stories.md</file><file>architecture_design.md</file><file>module_design.md</file></input_files>
  <phase>PHASE_04</phase><status>APPROVED</status>
</file_header>

## 技术选型表

| 类别 | 选型/版本及出处 | 新增/沿用 | 理由/REQ | 风险 |
|---|---|---|---|---|
|语言|本地Python3.14.6，CI3.13；目标test精确版本未知（画像P4/P7、PM实测）|沿用|Django宿主；453～465|目标>=3.10须预检|
|Web|Django>=5.2,<6.0、DRF>=3.15,<4（backend/requirements.txt）；本地Django5.2.20由PM实测|沿用|全部业务边界|禁止Django6迁移|
|编排|langgraph==1.2.25，MIT、Python>=3.10、2026-12-01发布，[PyPI](https://pypi.org/project/langgraph/1.2.25/)|新增|用户指定真实图，NFUNC103|传递依赖与升级需回归|
|传递依赖|PM解析安装：langchain-core1.9.1、langgraph-checkpoint4.3.2、langsmith0.16.9、pydantic2.14.4；完整结果output/cyber-langgraph-dependency-plan.json及dependency-install.log|新增传递|LangGraph正常安装集合，不额外引入langchain大包或模型集成|安装结果不是永久锁；发布前pip check与目标解析，禁止启用远程追踪|
|持久化|现有MySQL/测试SQLite，新增一个JSON字段；不启用框架checkpointer|沿用|459/460/465、180天|中断不能任意位置续推理|
|模型/向量/ASR/OCR|现有providers配置及请求适配；豆包/DeepSeek、Ark向量、本地ASR/OCR|沿用|465|不修改Key/供应方；仅替身验证|
|前端/小程序|现有Vue3/Vite及uni-app，具体版本以各package.json为准|沿用|双端/API/SSE兼容|不承诺本轮真机或真实麦克风|
|任务/进程|现有CyberJob、run_cyber_worker、systemd、gunicorn/nginx（画像P7）|沿用|463、独立风险|保留硬截止及旧attempt隔离|
|定义|仓库JSON Profile/Skill，stdlib解析及严格白名单|新增资产|453/458|不支持用户上传任意定义、热更新、插件代码|
|测试/CI|Django test runner、vitest、现有GitHub Actions|沿用|NFUNC102|真实LangGraph不可mock；只替身外部供应方|
|部署|现有test物理机tar/scp/systemd，未获执行授权|沿用|既有P7/P8|无Docker/新服务/托管LangSmith|

公开资料访问日：2026-12-06。官方API依据：[Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)、[tracing_context](https://reference.langchain.com/python/langsmith/run_helpers/tracing_context)。包为MIT的出处为PyPI license expression；传递依赖许可清单与漏洞全量审计本轮未声称完成，发布前依赖检查需覆盖实际解析集合。不能把“Production/Stable”分类当作安全无漏洞证明。

PM已实际安装1.2.25、pip check通过，并在Python3.14运行StateGraph START→step→END及compile/invoke成功，tracing_context(enabled=False)可用；未调用模型，不能据此宣称目标Pi兼容已经验证。开发直接使用准备好的output/cyber-venv，无需再安装或改全局Python。

## 技术风险

- High：宿主LANGSMITH_*可能启用追踪。缓解：run_graph强制关闭上下文追踪、无callbacks/远程store，测试环境打开追踪变量仍断言无外发网络。
- High：取消/租约重试导致旧worker提交或重复委派。缓解：question行锁＋attempt fencing覆盖每个派发/持久化/发布点；结果只在最终审核事务发布；已有计划的不同attempt中断终止，不重跑已完成任务。
- High：任意GraphState落库复制PII。缓解：32KiB元数据白名单、无原文/查询/材料/模型答案字段；无通用检查点；与问答一起清理。
- Medium：多任务图并发与SQLite事务。缓解：沿用内存SQLite单并发兼容；生产/文件SQLite可按配置<=2，分支按任务id合并、Django连接清理；文件SQLite/实际worker时间线用于并行验证。
- Medium：Profile新介绍使旧文案测试失败。缓解：只适配合法文案预期，D独立验新人设、参数真实性与空库介绍，不保留旧字串来伪造通过。
- Medium：依赖任务和公开阶段映射误导进度。缓解：根任务实际预取，后继在expert阶段必要查询记trace；公开阶段不重复伪造，不发送未审核token。
- Medium：1.2.25传递依赖在目标aarch64/Python上的轮子可用性未知。缓解：发布预检导入、最小真图及pip check；不盲升级目标Python，必要时回B重新选择兼容版本。
- Low：本地脱敏诊断不能提供托管图可视化。以结构化计划/委派投影满足本轮审计，后续可在独立授权下增加UI，不扩大本轮范围。
