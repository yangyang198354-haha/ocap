<file_header>
  <author_agent>kb-curator</author_agent>
  <timestamp>2026-11-29T16:41:15.9570774+08:00</timestamp>
  <project_name>ocap_home_resolutions</project_name>
  <version>0.1.0</version>
  <input_files><file>../_kb_distillation/distill_20261129T1641.md</file></input_files>
  <phase>PHASE_12</phase>
  <status>DRAFT</status>
</file_header>

# OCAP 首页与决议待应用记忆

项目记忆目录为只读。以下两行在可写会话中分别追加到目标文件的「已验证」区，每项账本状态目前为 `pending`。回读确认后将对应账本项标记为 `committed`。

## `.codex/agent-memory/software-developer/MEMORY.md`

- [M-SD-048] OCAP 首页信息流改为整行链接时，同步迁移 Neon 和 Terminal 主题中依赖标题标签的选择器，核对组件局部样式优先级，并在真实浏览器验证网格和长标题换行。— conf 0.6 · 证据 DEF-4200 / GR-C-002 / GR-D-002 · 首见 2026-11-29 · 命中 1

## `.codex/agent-memory/system-architect/MEMORY.md`

- [M-SA-032] OCAP 决议 public/mine 返回服务器分页对象，todo 返回数组。保持两种接口契约，由决议页显式开启 `usePaging({ paginateArrays: true })` 切分数组，默认数组调用方仍取完整结果。— conf 0.6 · 证据 IFC-465 / IFC-467 / GR-D-002 · 首见 2026-11-29 · 命中 1
