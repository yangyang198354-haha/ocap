# system-architect 项目记忆 — ocap_registry_import

> TRAE 不自动注入记忆：本文件由对应 `sdlc-*` 技能在开始时**显式 Read**。
> 只允许 agent 自己追加「待验证」区；「已验证」「用户偏好与禁止项」由 kb-curator 维护。

## 已验证
- [M-SA-033] 导航类增量改造优先"单棵菜单配置 + 递归可见性过滤"，避免侧栏/抽屉/页顶切换条三处重复过滤；Tab 与 URL 用 query 参数保持刷新与深链一致 — conf 0.7 · 证据 ocap-web-nav-GROUP_B-001 / GR-B-001 / ADR-214/215 · 首见 2026-12-03 · 命中 1
- [M-SA-004] DRF 查询参数不要用 `format`（会被渲染器后缀拦截），文件类型参数用 `file_type` — conf 0.6 · 证据 GR-B-001 / module_design IFC-158 / TC-INT-105 · 首见 2026-11-10 · 命中 1
- [M-SA-005] Django `bulk_create` 在 MySQL 不回填主键，需按业务键回查；`bulk_update` 不刷新 auto_now — conf 0.6 · 证据 GR-B-001 / apps/registry/importing.py 计划与应用实现 · 首见 2026-11-10 · 命中 1
- [M-SA-006] `Membership.source` 仅 12 字符，新来源值须 ≤12，否则把来源放进审计 detail — conf 0.6 · 证据 GR-B-001 / apps/residency/models.py:16 · 首见 2026-11-10 · 命中 1
- [M-SA-010] DRF 列表增加跨表派生字段优先固定 prefetch + 应用层计算，并用“每页查询数不随行数增长”测试守 N+1；跨表搜索用 Exists 避免 distinct 放大 — conf 0.6 · 证据 GR-B-001-F02 / TC-INT-397 · 首见 2026-11-11 · 命中 1
- [M-SA-011] 共享展示型聚合函数被多个输出面复用时，改口径前须枚举全部消费方，避免只改首页遗漏决议/报销文案 — conf 0.6 · 证据 GR-B-001 / GB-3 / module_design IFC-247 · 首见 2026-11-14 · 命中 1
- [M-SA-029] 列表已返回的聚合摘要足以支撑详情视图时，不为详情新增端点，减少分页与权限一致性成本 — conf 0.6 · 证据 ocap_profile_ux-GROUP_B-1-1 / approval/views.py:16-22 · 首见 2026-11-18 · 命中 1
- [M-SA-030] 纯前端角色化首页把模块顺序与 0 隐藏规则收敛为“能力档案 + 任务优先”的单一视图模型，可同时满足多角色 AC 并便于两端一致性测试 — conf 0.7 · 证据 ocap_role_home GR-B-001 / ADR-196 / TC-WEB-601~606 通过 · 首见 2026-11-25 · 命中 1
- [M-SA-031] 列表接口不返回参与状态时，只为卡片实际展示的前 N 条并发详情并用 allSettled 降级，避免无界 N+1 — conf 0.7 · 证据 ocap_role_home GR-B-001 / ADR-198 / TC-WEB-602、TC-INT-602 · 首见 2026-11-25 · 命中 1

## 用户偏好与禁止项

## 待验证
- [P-SA-005] 迁移拆分旧版无归属数据时，要提前定义“同人多号吸收并入”规则，否则全量重传会判成冲突 — 自记 2026-11-10 · 证据：设计推演（待真实历史数据迁移复现）
