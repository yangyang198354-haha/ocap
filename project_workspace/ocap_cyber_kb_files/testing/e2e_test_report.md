<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-18T16:59:46+08:00
  <project_name>ocap_cyber_kb_files</project_name>
  <version>1.0.0</version>
  <input_files><file>testing/test_plan.md</file><file>testing/unit_test_report.md</file><file>testing/integration_test_report.md</file></input_files>
  <phase>PHASE_09</phase>
  <status>APPROVED</status>
</file_header>

## 摘要
critical path 口径：替代（离线 API 多步旅程，无浏览器 E2E 框架；按 M-TE-043 以最高层可执行端到端级 API 旅程替代，真实浏览器视觉/交互见人工清单 M-02）。
- 执行时间：2026-12-18；环境：Windows 本地开发机 `backend/`，`--settings=config.test_settings`（SQLite 内存库，按模型建表）。
- 命令：`python manage.py test tests.e2e.test_cyber_kb_files_journey tests.e2e.test_cyber_journeys tests.e2e.test_cyber_admin_config_journey tests.e2e.test_cyber_v2_timeline tests.e2e.test_cyber_langgraph tests.e2e.test_cyber_observability --settings=config.test_settings`
- 范围：新写离线 API 多步旅程 `backend/tests/e2e/test_cyber_kb_files_journey.py`（2）覆盖管理员整理知识库全流程与非管理员/冲突/搜索/审计旅程；既有赛博 E2E 5 文件（15）回归。
- **metrics：total = pass + fail + skip + blocked + not_testable = 17 + 0 + 0 + 0 + 0 = 17**
  - 分解：本专题新写 2 + 既有赛博 E2E 回归 15 = 17。
- 通过率 = pass/(pass+fail+blocked) = 17/17 = 100%。
- critical path 覆盖率 = 有 E2E 用例的 Must Have 故事 / Must Have 故事总数 = 12/12 = 100%（US-426/427/428/429/430/431/432/433/434/435/438 由 TC-E2E-KB-001 覆盖，US-437 由 TC-E2E-KB-002 覆盖）。
- critical path 通过率 = 12/12 = 100%。
- 判定模式：baseline；**本层门控：PASSED**（17/17 通过，无产品缺陷）。
- 附：前端生产构建 `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/` → `✓ built in 25.02s`（exit 0；仅既有 CSS 语法告警/大 chunk 提示，无构建错误）。

## 执行输出
```
$ python manage.py test tests.e2e.test_cyber_kb_files_journey tests.e2e.test_cyber_journeys tests.e2e.test_cyber_admin_config_journey tests.e2e.test_cyber_v2_timeline tests.e2e.test_cyber_langgraph tests.e2e.test_cyber_observability --settings=config.test_settings
Creating test database for alias 'default'...
Found 17 test(s).
System check identified no issues (0 silenced).
..Deleted sessions: 1
Deleted pending files: 0
...............
----------------------------------------------------------------------
Ran 17 tests in 80.800s

OK
Destroying test database for alias 'default'...
```
<evidence>Ran 17 tests in 80.800s
OK</evidence>

## 全量回归
- **后端全量（本地完整 repo）：**
  - 命令：`python manage.py test --settings=config.test_settings`
  - 结果：`Found 1831 test(s)` / `Ran 1831 tests in 294.072s` / `OK (skipped=4)`（exit 0，无 failure / error）。
  - 基线对比：GROUP_C 交接记录既有全量约 1814 条；本专题新增 17 条（unit 3 + integration 12 + e2e 2），1831 - 17 = 1814 与之吻合；**新增失败 = 0**；skipped=4 为既有跳过项，与失败无关。
- **前端全量：**
  - 命令：`npx vitest run --passWithNoTests`
  - 结果：`Test Files 89 passed (89)` / `Tests 828 passed (828)` / `Duration 1067.16s`（exit 0）。
  - 基线对比：GROUP_C 时 88 文件通过，新增 `cyber_kb_files.spec.js`（8）后 89 文件 / 828 用例全通过，**新增失败 = 0**。
- **前端构建：** `VITE_API_BASE=/ocap/api/v1 npm run build -- --base=/ocap/` → `✓ built in 25.02s`（exit 0；仅有既有 CSS 语法告警/大 chunk 提示，无构建错误）。
- **测试文件冻结核对：** `test_cyber_kb_files_unit.py` 16:37:33、`test_cyber_kb_files.py` 16:39:15、`test_cyber_kb_files_journey.py` 16:39:17、`cyber_kb_files.spec.js` 16:40:34（既有调整文件 `cyber_admin.spec.js` 16:24:15、`test_cyber_boundaries.py` 16:32:54）；所有最终运行（单元 16:41、集成 16:41 后、E2E 16:45、全量后端至 16:59、前端全量 16:41:50–16:59、构建）均晚于最后修改时间，运行后未再改动任何测试文件（冻结）。

## 用户旅程

### TC-E2E-KB-001：文件夹树与资料全生命周期旅程（critical path）
- 关联：US-426/427/428/429/430/431/432/433/434/435/438；AC-426-01/02, 427-01/02, 428-01, 429-01, 430-01/03, 431-01/02, 432-01, 433-01/02, 434-01, 435-01/02, 438-01/02；环境：SQLite 内存 + 临时 `CYBER_PRIVATE_ROOT`，mock `providers.fingerprint/embed/ocr`，真实 `claim_job/execute_job` 解析入队与 `rag.search`。

| 步骤 | 操作 | 期望响应 | 实际响应 | 结果 |
|---|---|---|---|---|
| 1 | 管理员 POST folders 创建“法律法规”、其下“2026”、根下“临时” | 201，树三级结构正确 | 201；树根含 2 个文件夹，法律法规子节点 2026 | PASS |
| 2 | 上传 DOCX 到“2026”，标题“旧标题”，执行 INGEST job | 202；folder_id/folder_name 正确；source_date=当天；执行后 READY | 202；READY revision=1 version=1；rag.search 命中内容 | PASS |
| 3 | GET /admin/cyber/folders + folder_id 筛选 + q 标题搜索 | 子节点 document_count=1；root count=0；筛选/搜索返回该资料 | 符合 | PASS |
| 4 | 重命名资料为“条例汇编”（expected_version=1），不建 job | 200；version=2；revision/state/folder 不变；CyberJob 计数不变；RAG 来源标题变“条例汇编” | 符合 | PASS |
| 5 | 移动资料到“临时”→再移动回根目录（folder_id:null） | 200；folder_id 切换；version 3→4；root_document_count=1，2026 计数 0 | 符合 | PASS |
| 6 | 编辑标题/分类（不带文件，expected_revision=1）→执行 INGEST（替换文件带 folder_id=2026，expected_revision=2）→执行 INGEST | 202 重新排队；revision 2→3；version 5→6；source_date=当天；归属 2026；RAG 命中新内容/新标题 | 符合 | PASS |
| 7 | 重命名文件夹 2026→“年度法规”（v1→2）；移动“年度法规”到根（v2→3） | 200；资料仍在该文件夹；树根出现 3 个文件夹 | 符合 | PASS |
| 8 | 删除非空“年度法规”（expected_version=3） | 409 FOLDER_NOT_EMPTY | 409，结构不变 | PASS |
| 9 | 删除资料（expected_version=6）；再删“年度法规”与空“临时” | 200 state=DELETED；rag.search 返回 []；树只剩“法律法规”；空文件夹删除成功 | 符合 | PASS |
| 10 | 直接创建遗留资料（无 folder）；默认根目录查询；查询审计 | 遗留资料在 root 可见，fields 兼容（version=1/folder_id=None）；审计含 9 类动作与名称/标题 | 符合；9 类动作均在 AuditLog；CYBER_DOCUMENT_RENAMED detail.title=条例汇编 | PASS |

- 结论：PASS

### TC-E2E-KB-002：权限拒绝、版本冲突、循环与搜索/审计旅程
- 关联：US-437/439/436；AC-437-01/02/03, 439-01/02, 436-01/02；环境同上，普通用户与管理员双令牌。

| 步骤 | 操作 | 期望响应 | 实际响应 | 结果 |
|---|---|---|---|---|
| 1 | 管理员创建文件夹 A、A 下 A1；上传并解析资料“法规条例” | 201/202；READY | 创建成功、READY | PASS |
| 2 | 普通用户调用创建/重命名/删除文件夹、重命名/移动资料、查询审计（6 项） | 全部 403；文件夹/资料/审计计数不变 | 全部 403，三元组计数一致 | PASS |
| 3 | 匿名调用 4 个端点 | 全部 401 | 全部 401 | PASS |
| 4 | 管理员把 A 移到 A1 下 | 400 FOLDER_CYCLE | 400 FOLDER_CYCLE | PASS |
| 5 | 管理员用过期 expected_version=9 重命名文件夹/资料；改名成功后再用旧版本=1 提交 | 409 REVISION_CONFLICT；名称未被覆盖 | 均 409；仓库中 A-新 / 法规条例 保持 | PASS |
| 6 | 文件夹 A-新 内按标题关键字搜索、无匹配搜索、空文件夹 A1 查询 | 仅命中“法规条例”；无匹配 results=[]；A1 count=0 | 符合 | PASS |
| 7 | 管理员查询 /admin/audit-logs?object_type=cyber_document&action=CYBER_DOCUMENT_UPLOADED | 200；记录含 actor/action/object_type/detail.title=法规条例 | 符合 | PASS |

- 结论：PASS

## 缺陷
无（`<defects>` 为空）。本专题未发现产品缺陷；测试编写阶段仅修正测试断言对中文排序/API 查询返回顺序的假设（改为按名称/对象 id 查找），不涉及产品代码。

## 人工验证清单
（自动化不可覆盖项；E2 部署测试环境后执行）

| 编号 | 对应 AC / TC | 步骤 | 期望结果 | 所需设备或环境 | 是否 critical path |
|---|---|---|---|---|---|
| M-01 | 迁移 0008_kb_folders（M-TE-047） | 在测试环境 MySQL 备份后执行 `python manage.py migrate cyber` | 创建 cyber_cyberfolder、cyber_cyberdocument.folder/version 列与唯一约束 cyber_folder_sibling_unique；既有资料 folder=NULL/version=1 可查 | 树莓派 192.168.31.51 + MySQL ocap 库 | 否 |
| M-02 | AC-426-01, AC-427-01/02, AC-431-03, AC-432-03（视觉/交互） | 管理员浏览器打开“赛博→知识库” | 左侧树缩进/展开折叠正常；选中文件夹高亮；新建/重命名/移动/删除对话框与空状态/错误提示可见且响应式正常 | 浏览器 Chrome/Edge | 否 |
| M-03 | AC-437-02（真实并发） | 两个管理员会话/并发请求同时移动或重命名同一文件夹/资料 | 后提交者收到 409 冲突或串行等待；无重复同级文件夹/孤儿/环 | 测试环境 MySQL + 并发工具 | 否 |
| M-04 | AC-428-01, AC-432-01, AC-438-01/02（真实内容与旧数据） | 测试库放入升级前各分类旧资料，部署后抽查根目录、上传到文件夹、替换 PDF/DOCX 并问答检索 | 旧资料全部在根目录可见且字段一致；新上传/替换解析成功；问答来源标题为新标题，分类过滤不变 | 测试环境（真实文件存储/解析/模型配置） | 否 |
