<template>
  <section class="execution-audit" aria-label="执行追踪与性能诊断">
    <h3>执行概览</h3>
    <p v-if="delivery" class="cyber-muted">从问题入队到服务端首次尝试发送 · 草稿首字 {{ ms(delivery.draft) }} · 正文首字 {{ ms(delivery.delta) }} · 完成 {{ ms(delivery.done) }}</p>
    <p v-if="!audits?.length" class="cyber-muted">尚无统一执行统计：任务可能尚未开始、统计尚未写入，或属于历史记录。起止时间、执行者、SQL 来源等未记录。旧记录见原始追踪。</p>
    <article v-for="audit in audits || []" :key="audit.attempt" class="execution-attempt">
      <h4>执行尝试 {{ audit.attempt }}</h4>
      <dl class="execution-metrics">
        <template v-for="[key, label] in metrics" :key="key"><dt>{{ label }}</dt><dd>{{ ms(audit[key]) }}</dd></template>
        <dt>专家数</dt><dd>{{ audit.counters?.experts ?? '未记录' }}</dd>
        <dt>逻辑查询次数</dt><dd>{{ audit.counters?.logical_queries ?? '未记录' }}</dd>
        <dt>模型请求次数（含重试）</dt><dd>{{ audit.counters?.model_requests ?? '未记录' }}</dd>
        <dt>外部请求次数（含重试）</dt><dd>{{ audit.counters?.external_requests ?? '未记录' }}</dd>
        <dt>SQL 执行次数</dt><dd>{{ audit.sql?.count ?? '未记录' }}</dd>
      </dl>
      <p class="cyber-muted">{{ date(audit.started_at) }} → {{ date(audit.ended_at) }} · 北京时间。父子及并行耗时存在重叠，不可相加；模型请求包含流式消费与数据库回调。</p>
      <p v-if="audit.attempt > 1" class="cyber-muted">总耗时从原请求入队计至本次结束，包含之前的尝试；重试重新入队时间未采集，重试排队耗时显示“未记录”。</p>
      <h3>阶段时间线</h3>
      <div class="execution-scroll"><table><thead><tr><th>阶段 / 执行者</th><th>开始 / 结束（北京时间）</th><th>持续时间 / 距启动</th><th>状态</th></tr></thead><tbody>
        <tr v-for="row in ops(audit).filter(r => r.kind === 'stage')" :key="row.id"><td>{{ stage(row.stage) }}<small>{{ actor(row.actor) }}</small></td><td>{{ date(row.started_at) }}<small>{{ date(row.ended_at) }}</small></td><td>{{ ms(row.elapsed_ms) }}<small>距启动 {{ ms(row.offset_ms) }}</small></td><td>{{ status(row.status) }}</td></tr>
      </tbody></table></div>
      <h4>关键决定与结果</h4>
      <ul><li v-for="(row, index) in audit.decisions || []" :key="index">{{ date(row.occurred_at) }} · {{ stage(row.stage) }} · {{ decision(row) }}</li></ul>
      <h3>任务、查询与实际调用</h3>
      <p v-if="audit.limits?.operations_dropped" role="status">采集已达上限，{{ audit.limits.operations_dropped }} 条操作未保留，以下数量仅代表已保留操作。</p>
      <div v-for="row in ops(audit).filter(r => r.kind === 'query' || r.kind === 'external_request' || ['delegate', 'output_review', 'privacy_discovery', 'validate_sources'].includes(r.name))" :key="row.id" class="execution-operation">
        <strong>{{ stage(row.stage) }} · {{ row.task_id || '无任务编号' }} · {{ actor(row.actor) }} · {{ names[row.name] || row.name }}</strong>
        <p>{{ status(row.status) }} · {{ date(row.started_at) }} → {{ date(row.ended_at) }} · {{ ms(row.elapsed_ms) }}<span v-if="row.code"> · {{ row.code }}</span></p>
        <p v-if="row.kind === 'query'">{{ source(row.source) }} · {{ methods[row.method] || row.method || '未记录' }} · 候选 {{ row.candidate_count ?? '未记录' }} · 返回 {{ row.returned_count ?? '未记录' }} · 返回上限 {{ row.limit ?? '未记录' }}<span v-if="row.scan_limit"> · 扫描上限 {{ row.scan_limit }}</span><span v-if="row.truncated"> · 已截断候选</span><span v-if="row.start || row.end"> · 日期 {{ row.start || '不限' }} 至 {{ row.end || '不限' }}</span><span v-if="row.minimum_cosine != null"> · 相似度阈值 {{ row.minimum_cosine }} / 覆盖率阈值 {{ row.minimum_coverage }}</span><span v-if="row.access_scope"> · {{ row.access_scope === 'current_user' ? '仅本人数据' : '成员可见数据' }}</span></p>
        <p v-if="row.kind === 'external_request'">{{ row.provider }} · {{ row.dispatched ? '已尝试发送请求' : '未发出请求' }}<span v-if="row.dispatched"> · 模型 {{ row.model || '未记录' }} · 提示词版本 {{ row.prompt_version || '不适用' }}</span> · 请求编号 {{ row.id }}</p>
        <p v-if="row.dns_ms != null">域名解析 {{ ms(row.dns_ms) }} · 响应头等待 {{ ms(row.headers_ms) }} · 首个有效增量 {{ ms(row.first_delta_ms) }}</p>
        <p v-if="row.reference_count != null">校验来源 {{ row.reference_count }} 条</p>
        <p v-if="row.entity_count != null">识别隐私实体 {{ row.entity_count }} 个</p>
        <div v-for="ref in row.references || []" :key="`${ref.post_id || ref.document_id}:${ref.revision}:${ref.locator}:${ref.article || ''}`">
          <p v-if="ref.post_id">公告 #{{ ref.post_id }} · 证据摘要 {{ ref.evidence_hash }}</p>
          <p v-else>资料 #{{ ref.document_id }} · 版本 {{ ref.revision }} · 位置 {{ ref.locator }} {{ ref.article || '' }}<span v-if="ref.excerpt_hash"> · 摘要 {{ ref.excerpt_hash }}</span></p>
          <p v-for="img in ref.images || []" :key="img.media_id">OCR 图片 {{ img.media_id }} · 原图 {{ img.sha256 }} · 文字 {{ img.text_hash }}</p>
        </div>
        <p v-if="row.ocr_image_count != null">已引用 OCR 图片 {{ row.ocr_image_count }} 张</p>
        <p v-if="row.query_hash">查询摘要 {{ row.query_hash }} · {{ row.ranking_mode === 'followup' ? '后续事实补查排序' : '初始证据排序' }}</p>
        <p v-if="row.candidate_hash">审核候选摘要 {{ row.candidate_hash }}<span v-if="row.quote_hash"> · 拒绝句摘要 {{ row.quote_hash }}</span></p>
        <p v-if="row.prompt_hash">提示词版本 {{ row.prompt_version }} · 摘要 {{ row.prompt_hash }}</p>
        <p v-if="row.claim_count != null">已绑定来源的主张 {{ row.claim_count }} 项 · 证据缺口 {{ row.gap_count }} 项 · 结果契约摘要 {{ row.contract_hash }}</p>
        <p v-if="row.evidence_input_hash && !row.date_facts?.length">证据输入摘要 {{ row.evidence_input_hash }}</p>
        <div v-if="row.date_facts?.length" class="execution-scroll" aria-label="日期证据传递"><strong>{{ row.name === 'delegate' ? '专家收到的日期证据' : '检索返回的日期证据' }}</strong><table><thead><tr><th>公告</th><th>日期角色</th><th>值与状态</th><th>OCR 图片</th></tr></thead><tbody><tr v-for="(fact,index) in row.date_facts" :key="index"><td>#{{ fact.post_id }}</td><td>{{ ({publication:'公告发布日期（北京时间）',signature:'决定落款日期（OCR）',delivery:'送达日期'})[fact.role] }}</td><td>{{ fact.date || ({not_observed:'该材料未见，不能确认',conflict:'OCR 日期冲突，需核对图片'})[fact.status] }}</td><td>{{ fact.media_ids.join(', ') || '公告元数据或正文' }}</td></tr></tbody></table><p v-if="row.evidence_input_hash">模型证据输入摘要 {{ row.evidence_input_hash }}</p></div>
        <small>操作 {{ row.id }}<span v-if="row.parent_id"> · 父操作 {{ row.parent_id }}</span></small>
      </div>
      <h3>性能诊断 · SQL 来源</h3>
      <p>SQL 累计 {{ ms(audit.sql?.elapsed_ms) }} · 未归属阶段时间 {{ ms(audit.unattributed_ms) }}（初始化、调度及收尾）。SQL 可能含锁等待。</p>
      <p v-for="(row, key) in audit.sql?.transactions || {}" :key="key">事务 {{ key }} · {{ row.count }} 次 · {{ ms(row.elapsed_ms) }} · 失败 {{ row.failures }} 次</p>
      <p class="cyber-muted">采集范围：answer 中的图节点与结果持久化、旧诊断写入；不含预算初始化之前、发送端、后台风险分析及汇总自身写入。</p>
      <p v-if="audit.sql?.overflow_count">SQL 分组已达上限，{{ audit.sql.overflow_count }} 次归入溢出组；分组总次数仍与总采集次数一致。</p>
      <div class="execution-scroll"><table><thead><tr><th>阶段 / 任务 / 用途</th><th>次数 / 失败 / 批量</th><th>累计 / 平均 / 最大</th><th>表、位置与指纹</th></tr></thead><tbody>
        <tr v-for="(row, index) in audit.sql?.groups || []" :key="index"><td>{{ stage(row.stage) }}<small>{{ row.task_id || '无任务编号' }} · {{ purposes[row.purpose] || row.purpose }} · {{ row.command }} · {{ row.database }}</small></td><td>{{ row.count }} / {{ row.failures }} / {{ row.batch_count }}</td><td>{{ ms(row.elapsed_ms) }}<small>{{ ms(row.average_ms) }} / {{ ms(row.max_ms) }}</small></td><td>{{ row.tables?.join(', ') || '未提取表名' }}<small>{{ row.location }}</small><details><summary>语句指纹</summary>{{ row.fingerprint }}</details></td></tr>
      </tbody></table></div>
    </article>
  </section>
</template>
<script setup>
defineProps({ audits: Array, delivery: Object })
const metrics = [['total_ms', '服务端总耗时'], ['queue_ms', '排队耗时'], ['execution_ms', '执行耗时'], ['task_work_ms', '专家任务累计耗时（可重叠）'], ['first_event_ms', '首个生成事件就绪'], ['final_answer_ms', '最终答案就绪']]
const stages = { route: '意图识别 route', plan: '任务规划 plan', retrieve: '数据查询 retrieve', expert: '专家分析 expert', fuse: '结果汇总 fuse', review: '输出审核 review', publish: '答案发布 publish', initialization: '初始化', all: '全程' }
const actors = { coordinator: '主协调器', legal: '法律专家', case: '案件专家', community: '小区信息专家', public: '公开查询专家', finance: '财务专家', tool: '查询工具', reviewers: '审核与来源校验器', privacy_checker: '隐私检查器', content_reviewer: '内容审核器', source_validator: '来源校验器' }
const statuses = { RUNNING: '执行中', COMPLETE: '成功', NO_EVIDENCE: '无数据', SKIPPED: '跳过', FAILED: '失败', CANCELLED: '取消' }
const purposes = { knowledge: '知识检索', business: '业务数据查询', source_validation: '来源校验', permissions: '账户与权限', scheduling: '调度与预算', context: '会话上下文', audit: '过程审计', draft: '思考与草稿写入', publish: '最终发布', unclassified: '未分类', overflow: '分组上限溢出' }
const names = { delegate: '任务执行', knowledge_search: '知识检索', business_query: '业务查询', provider_request: '实际服务请求', privacy_discovery: '隐私识别', output_review: '输出审核', validate_sources: '来源校验' }
const sources = { LAW: '法律知识库 · CyberChunk', CASE: '案件知识库 · CyberChunk', GENERAL: '小区资料库 · CyberChunk', public_info: '信息公开', resolutions: '决议', finance_accounts:'账户余额', finance_transactions:'公开流水', finance_categories:'收支分类', finance_statistics:'收支统计', finance_comparison:'同期对比', finance_ranking:'大额收支', finance_summary: '财务报表', my_claims: '本人申请' }
const methods = { body_ocr_relevance: '\u6b63\u6587\u4e0eOCR\u8054\u5408\u68c0\u7d22\uff0b\u76f8\u5173\u6027\u6392\u5e8f', database_and_application_similarity: '数据库读取＋应用内相似度计算', search: '关键词检索', recent: '近期列表', history: '历史列表' }
const decisions = { legal_gap_fallback: '\u5ba1\u6838\u62d2\u7edd\u539f\u7a3f\uff0c\u4ec5\u53d1\u5e03\u5f85\u6838\u5b9e\u63d0\u793a', route_resolved: '路由完成', route_rule: '命中规则', route_classifier: '调用路由模型', task_assigned: '任务分配并校验计划', result_persisted: '最终结果已保存', provider_retry: '服务请求重试', synthesis_not_needed: '无需模型综合，直接整理专家结果', synthesis_complete: '模型综合完成', synthesis_fallback: '综合失败，保留独立专家结果', synthesis_budget: '预算不足，跳过模型综合', synthesis_size: '输入过大，跳过模型综合', synthesis_comparison: '执行对比综合', synthesis_advice: '执行建议综合', synthesis_combined: '执行关联综合', context_independent: '独立问题', context_followup: '继承历史对象', context_rewrite: '改写历史答案' }
const rules = { relative_history: '历史时间范围延续', history_followup: '历史对象追问', identity: '身份介绍', recent_public: '近期公开通知', intent_domain: '独立问题领域规则', intent_0: '案件与司法关键词规则', intent_1: '法律判定关键词规则', intent_2: '财务关键词规则', intent_3: '小区知识关键词规则', intent_4: '法律类别规则', intent_5: '公开信息关键词规则' }
const actions = { selfintro: '身份介绍', clarify: '澄清问题', recent: '近期列表', search: '关键词检索', history: '历史列表', knowledge: '小区知识查询', case: '案件查询', legal: '法律查询', followup: '延续查询', rewrite: '改写历史答案' }
const ops = audit => [...new Map((audit.operations || []).map(r => [r.id, r])).values()]
const stage = value => stages[value] || value || '未记录'
const actor = value => actors[value] || value || '未记录'
const status = value => statuses[value] || value || '未记录'
const source = value => sources[value] || value || '未记录'
const ms = value => value == null ? '未记录' : `${Number(value).toFixed(1)} ms`
function date(value) {
  if (!value) return '未记录'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return '未记录'
  return new Intl.DateTimeFormat('zh-CN', { timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', fractionalSecondDigits: 3, hour12: false }).format(d)
}
function decision(row) {
  const pieces = [decisions[row.code] || row.code]
  if (row.code === 'react_decision') pieces[0] = '证据缺口检查与补充规划'
  if (row.round != null) pieces.push(`第 ${row.round} 轮`)
  if (row.gaps?.length) pieces.push(`待核实：${row.gaps.join(', ')}`)
  if (row.added_tasks?.length) pieces.push(`追加任务 ${row.added_tasks.join(', ')}`)
  if (row.stop_reason) pieces.push(`停止原因 ${row.stop_reason}`)
  if (row.digest) pieces.push(`计划 ${row.digest}`)
  if (row.rule) pieces.push(rules[row.rule] || row.rule)
  if (row.task_id) pieces.push(row.task_id)
  if (row.expert) pieces.push(actor(row.expert))
  if (row.skill) pieces.push(row.skill)
  if (row.completion === 'EVIDENCE_ONLY') pieces.push('仅查询证据')
  if (row.depends_on) pieces.push(`依赖 ${row.depends_on.join(', ') || '无'}`)
  if (row.domains) pieces.push(`领域 ${row.domains.map(source).join(', ')}`)
  if (row.actions) pieces.push(row.actions.map(value => actions[value] || value).join(', '))
  if (row.action) pieces.push(actions[row.action] || row.action)
  if (row.on_failure) pieces.push(row.on_failure === 'continue' ? '依赖失败时继续' : '依赖失败时跳过')
  if (row.history_used != null) pieces.push(row.history_used ? '使用历史' : '独立查询')
  if (row.wait_ms != null) pieces.push(`等待 ${ms(row.wait_ms)}`)
  if (row.citation_count != null) pieces.push(`最终引用 ${row.citation_count} 条`)
  return pieces.join(' · ')
}
</script>
<style scoped>
.execution-attempt { border-top: 1px solid var(--line); padding-top: 12px; margin-top: 12px; }
.execution-metrics { display: grid; grid-template-columns: minmax(150px, 1fr) 1fr; gap: 6px 12px; }
.execution-metrics dd { margin: 0; font-variant-numeric: tabular-nums; }
.execution-scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
th, td { padding: 8px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; overflow-wrap: anywhere; min-width: 100px; }
small { display: block; color: var(--muted); overflow-wrap: anywhere; }
.execution-operation { border-left: 3px solid var(--line); padding: 8px 12px; margin: 8px 0; }
.execution-operation p { margin: 4px 0; }
</style>
