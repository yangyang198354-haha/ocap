# 赛博意图识别：语料扫描生成「关键词→专家」词库 实现方案

## Repository Research（已核实）

**问题**：意图识别的关键词靠 [routing.py](file:///c:/Users/yanggyan/MyProject/OCAP/backend/apps/cyber/routing.py) 里几段硬编码正则，覆盖少；词库散落在 4 处未统一。

**现有分散词表**：
- `routing.py`：`_CASE_RE` / `_LEGAL_STRONG_RE` / `_LEGAL_WEAK_RE` / `_FINANCE_RE` / `_KNOWLEDGE_RE` / `_PUBLIC_RE`（域路由）+ `_GREETING/_IDENTITY/_SCOPE_OUT/_COMMUNITY`（特殊直出）
- [passages.py](file:///c:/Users/yanggyan/MyProject/OCAP/backend/apps/cyber/passages.py#L6)：`FOCUS`（LAW 检索聚焦，仅 6 词）
- [privacy.py](file:///c:/Users/yanggyan/MyProject/OCAP/backend/apps/cyber/privacy.py#L18)：`LEGAL_TERMS`（26 词，隐私审阅用，语义不同，本轮不动）
- [public_evidence.py](file:///c:/Users/yanggyan/MyProject/OCAP/backend/apps/cyber/public_evidence.py#L14)：`EVENT_GROUPS`

**可扫描语料**（均在应用库，开发机禁连测试库 → 只能由目标机上的管理命令就地扫描）：
1. RAG 法规：[CyberDocument](file:///c:/Users/yanggyan/MyProject/OCAP/backend/apps/cyber/models.py#L18) `kind='LAW'` → `CyberChunk.text`，**天然已带法律法规标签**。
2. 信息公开 OCR：[ContentPost](file:///c:/Users/yanggyan/MyProject/OCAP/backend/apps/content/models.py#L7) + [ContentPostSearch](file:///c:/Users/yanggyan/MyProject/OCAP/backend/apps/content/models.py#L104)（`body_text`/`ocr_text`）。`ContentPost` 无分类/标签字段 → 必须靠规则分类打标。

**专家**（[experts.py](file:///c:/Users/yanggyan/MyProject/OCAP/backend/apps/cyber/experts.py)）：`community`(GENERAL) / `public`(public_info,finance_summary…) / `case`(CASE) / `legal`(LAW) / `risk`。

**用户决策**：① 词库接入路由与检索（保留人工种子兜底）；② OCR 标签只写 JSON 制品、不落库（零迁移）；③ 本轮只做代码+测试+fixture 基线，不碰测试机，部署运行另行授权。

**约束**：P4/P8 禁止开发机连测试库；生成器必须纯 DB 扫描 + 规则提取（不调 LLM/embedding），才能离线可测、可在目标机安全运行。

## Files and Modules

| 文件 | 改动 |
|---|---|
| `backend/apps/cyber/thesaurus.py` | **新增**。词库核心：种子词表、`KeywordEntry`、制品加载/合并/缓存、`intent_rules()`、`law_focus_terms()`、`classify_law()` |
| `backend/apps/cyber/routing.py` | 域路由正则不再硬编码，改从 `thesaurus.intent_rules()` 取（懒加载+按 mtime 失效）；保留 greeting/identity/out_of_scope 与所有 guard 逻辑不变 |
| `backend/apps/cyber/passages.py` | 新增 `focus_terms()` = 种子 FOCUS ∪ 词库法律聚焦词；`FOCUS` 保留为向后兼容种子 |
| `backend/apps/cyber/rag.py` | LAW 检索聚焦改用 `passages.focus_terms()`（替换 `from .passages import FOCUS` 的直接使用） |
| `backend/apps/cyber/management/commands/build_thesaurus.py` | **新增**。管理命令：扫描 RAG LAW chunks + OCR 文本，打法律法规标签、抽关键词，写 JSON 制品 + 可选 CSV 报告；支持 `--dry-run`、`--limit`、`--report` |
| `backend/tests/unit/test_cyber_thesaurus.py` | **新增**。种子加载、合并去重、制品缺失/损坏回退、`classify_law` |
| `backend/tests/integration/test_cyber_thesaurus_builder.py` | **新增**。在测试库 seed LAW 文档 + OCR 帖子，跑 `build_thesaurus`，断言制品内容；断言不调 provider |
| `backend/tests/unit/test_cyber_v2.py` | 扩充域路由用例：新增种子法规名问题走 `legal/LAW`（规则命中、不进分类器） |

不改动：`privacy.py`（语义不同，避免影响隐私审阅）、数据库模型/迁移（按决策②不落库）、前端、`experts.py`。

## Implementation Steps（依赖序）

1. **新建 `thesaurus.py`**
   - `@dataclass(frozen=True) KeywordEntry`：`keyword, expert, domain, action, tag, strength('strong'|'weak'), weight, source('seed'|'rag_law'|'ocr_law')`。
   - `SEED`：把现有 `routing.py` 的 case/legal_strong/legal_weak/finance/knowledge/public 词项迁移为种子条目（expert/domain/action/tag/strength 一一对应）；法律种子额外补入常见法规名（民法典、物业管理条例、业主大会和业主委员会指导规则、建设工程质量管理条例、消防法、住宅专项维修资金管理办法…）与 `privacy.LEGAL_TERMS` 中属路由语义的子集；法条号模式 `第…条` 归 `strength=strong`（沿用现状）。
   - 复用 `ARTICLE_RE`；新增 `LAW_NAME_RE`（种子法规名 + 泛化 `r'[\u4e00-\u9fff]{2,20}(?:法典|法|条例|规定|规则|办法|细则|司法解释)'`）。
   - `_artifact_path()`：优先 `CYBER_THESAURUS_PATH` 环境变量，否则 `Path(settings.BASE_DIR)/'var'/'cyber'/'thesaurus.json'`。
   - `load(force=False)`：按文件 mtime 缓存解析制品；制品缺失/损坏/版本不符 → 静默回退纯种子（try/except 包住）。
   - `entries()`：种子 ∪ 制品条目，按 `(keyword, domain)` 去重，制品权重/来源覆盖种子但保留种子 `strength`。
   - `intent_rules()`：按优先级 `case → law_strong → finance → knowledge → law_weak → public` 编译为 `(compiled_re, action, domain, strength)` 元组（与现 `_INTENT_RULES` 同序），结果按 thesaurus 签名缓存。
   - `law_focus_terms()`：种子 `passages.FOCUS` ∪ 制品中 `tag=law 且 weight≥阈值` 的词，去重保序。
   - `classify_law(text)` → `(is_law: bool, matched_laws: list[str], articles: list[str], focus: list[str])`：命中法规名或（法条号 + 法律标记词）即为法规引用；供生成器与复用。

2. **改 `routing.py` 接入**
   - 删除 `_CASE_RE/_LEGAL_*_RE/_FINANCE_RE/_KNOWLEDGE_RE/_PUBLIC_RE` 的硬编码 pattern 字符串；改为模块级函数 `_intent_compiled()` 调 `thesaurus.intent_rules()`，并拆出 guard 用的 `case_re / law_strong_re / law_weak_re / public_re`（同样来自词库，缓存）。
   - `_intent_plan` 的 guard 逻辑（`_CONTEXT_REF_RE`、含 `公开`、未解析日期、case+weak、weak+public 非 strong、named-party 多动作）**完全保留**，仅把其中引用的正则对象换成词库来源。
   - 保留 `_GREETING/_IDENTITY/_SCOPE_OUT/_COMMUNITY` 及 `direct=True` 行为不动。

3. **改 `passages.py` / `rag.py` 接入检索聚焦**
   - `passages.py`：保留 `FOCUS` 种子；新增 `focus_terms()` 懒加载并缓存（按词库签名）。
   - `rag.py`：`from .passages import passages, digest` 后用 `passages.focus_terms()`；`withdrawal` 分支的 `list(FOCUS)` 同步改 `list(passages.focus_terms())`。

4. **新增 `build_thesaurus` 管理命令**
   - 扫描 RAG LAW：`CyberChunk` join `CyberDocument(kind='LAW', active, READY)`，分页迭代；每条提取：文档标题（法规名，strong）、正文引用的法规名、`classify_law` 命中的 articles 与 focus 词；按文档频次计权重（不调 embedding）。
   - 扫描 OCR：`ContentPostSearch` 选 `body_text!='' or ocr_text!=''`，`--limit`（默认 5000，env 可覆盖）上限，按 id 分页；`classify_law` 打标；命中的写入 `ocr_law_posts`（post_id/title/matched_laws/articles/focus）。
   - 合并提取结果为条目（tag=law, expert=legal, domain=LAW, action=legal；法规名 strong，focus 词 strong）；写 `thesaurus.json`（含 entries/ocr_law_posts/stats）；`--report` 额外写 CSV 便于人工审阅；`--dry-run` 只打印摘要不落盘。
   - 命令内不 import providers，确保纯离线；打印统计摘要到 stdout。

5. **测试**
   - 单测：种子非空、`intent_rules` 顺序与强度正确、制品损坏/缺失回退种子、`classify_law` 正负例、`law_focus_terms` 包含种子。
   - 集成：seed 一个 LAW 文档（chunks 含「民法典」标题 + 「第九百四十六条」+ 「退场」）+ 一个 ContentPost 配 ContentPostSearch.ocr_text 含「依据物业管理条例第六十九条」；设 `CYBER_THESAURUS_PATH` 到 tmp；`call_command('build_thesaurus')`；断言制品含民法典/物业管理条例条目、ocr_law_posts 含该 post、focus 含退场；用 `unittest.mock` 断言 `providers.chat/embed` 未被调用。
   - 扩 `test_cyber_v2` 路由用例：`('业主大会和业主委员会指导规则', 'legal', 'LAW')` 等走规则命中。

6. **验证**：`check` → 定向测试 → 后端全量 → `compileall`。

## Dependencies and Considerations
- 制品在运行时被读取：必须 lenient + 种子兜底，任何异常都不能影响请求路由（已在 step1/step2 用 try/except + 缓存保证）。
- 性能：`load()` 按 mtime 缓存，`intent_rules()`/`focus_terms()` 按词库签名缓存编译结果，单次请求仅多一次 dict 查找，可忽略。
- 行为变化的边界：更多词 → 更多问题确定性路由到 legal。通过保留所有 guard（`公开`/对比指代/未解析日期/weak+public 让位分类器/named-party 多动作）控制误伤；生成词只收录真实 LAW 语料中出现的法规名与 focus 词（高精度）。法条号模式维持现状（已在 strong 里）。
- 本轮无真实数据：词库以种子 + fixture 提取为基线；真实富集需在测试机授权部署后执行 `python manage.py build_thesaurus`，制品随部署目录存在即生效。
- 制品路径用 `settings.BASE_DIR`；测试用 `CYBER_THESAURUS_PATH` 指向 tmp，避免污染仓库。

## Validation
- `cd backend; python manage.py check --settings=config.test_settings`
- 定向：`python manage.py test tests.unit.test_cyber_thesaurus tests.unit.test_cyber_v2 tests.unit.test_cyber_legal_stability tests.unit.test_cyber_rag_cache tests.integration.test_cyber_thesaurus_builder --settings=config.test_settings`
- 后端全量：`python manage.py test --settings=config.test_settings`
- 静态：`python -m compileall -q backend`

## Risks
- **制品损坏导致路由崩** → load 全程 try/except 回退种子；单测覆盖损坏/缺失。
- **正则编译开销** → 签名缓存；冷启动编译一次。
- **新增词误路由** → 保留全部 guard；weak 法仅在无 public 命中时路由；生成词高精度（真实语料出现）。
- **OCR 大表扫描慢/占内存** → 分页迭代 + `--limit` 上限 + 只读文本列；不加载 embedding。
- **本地无真实语料** → 预期内，基线靠种子+fixture；目标机运行另行授权（已与用户确认）。
