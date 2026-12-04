# software-developer 项目记忆

> 文件不存在或为空时视为没有项目经验；只有 kb-curator 维护「已验证」「用户偏好与禁止项」。

## 已验证

- [M-SD-049] OCAP 首次签字时固定审批实例正文、明细及附件快照；撤回修改重提后，旧签字文档继续使用旧快照，避免新正文套旧签字。— conf 0.6 · 证据 services.py:220-222 / TC-INT-7113 / GR-GROUP_D-001（ocap_approval_signature）· 首见 2026-12-03 · 命中 1

- M-SD-040（conf 0.6）：模式/枚举字段的互斥约束要在**写入端**校验，且创建（POST）与更新（PUT）两条写路径共用同一校验函数，补一处即覆盖两处（本例 `_validate_flow_payload`：HALF_MAJORITY 带 approver_ids → 400，并强制返回 `[]`）。被下游当作路由依据的**快照字段**（`flow_snapshot.approver_ids` 同时被 `TaskListView` 过滤和 `decide()` 守卫使用）一旦含脏值就产生"错位"缺陷；因此既要堵写入，又要写**数据迁移**清理历史快照与关联表，不能只改校验。证据：apps/approval/views.py、migrations/0002_clean_half_majority_approvers.py、commit f1f1800。关联 [[M-SA-028]]。

- [M-SD-050] OCAP 用户菜单与一级导航单一来源为 `frontend/src/layout/menus.js`（PORTAL_MENU / PORTAL_USER_MENU）；新增或改名一项会同时影响右上角菜单、宽屏侧栏、窄屏抽屉与窄屏“我的”总览，改完先跑 layout_menus + layout_e2e + web_nav_restructure。— conf 0.6 · 证据 GR-C-001 / menus.js / layout_e2e.spec.js（ocap_web_nav_menu_refine）· 首见 2026-12-04 · 命中 1

## 用户偏好与禁止项

## 待验证
