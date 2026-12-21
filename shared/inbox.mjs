// Web 与微信共用。审批按流程实例，决议按当前修订，投票仅使用服务端给出的本人参与状态。
const types = {
  approval: ['待审批', '业务审批', 'task', '去审批', '#bb650a'],
  resolution: ['待表决', '决议表决', 'vote', '去表决', '#2967c7'],
  vote: ['待投票', '业主代表投票', 'vote', '去投票', '#2967c7'],
  review: ['待确认', '同住人确认', 'home', '去确认', '#8752c2'],
  advance: ['待核销', '备用金核销', 'wallet', '去核销', '#008675'],
  survey: ['待参与', '意见收集', 'doc', '去填写', '#077c96']
}
const rows = data => Array.isArray(data) ? data : data?.results || []

async function pages(fetchPage) {
  const result = []
  for (let page = 1; ; page++) {
    const data = await fetchPage({ page, page_size: 100 })
    const batch = rows(data)
    result.push(...batch)
    if (!batch.length || !(result.length < data.count)) return result
  }
}

// 各来源独立失败，不因某个接口不可用而隐藏其他任务。
export async function committeeInbox(api) {
  const results = await Promise.allSettled([
    pages(p => api.tasks({ ...p, view: 'todo', summary: 1 })),
    pages(p => api.resolutions('todo', { ...p, discovery: 1 })),
    pages(p => api.claims({ ...p, scope: 'mine', type: 'ADVANCE', status: 'APPROVED', unsettled: 1 }))
  ])
  return {
    tasks: results[0].value || [], resolutions: results[1].value || [], advances: results[2].value || [],
    failed: results.some(r => r.status === 'rejected')
  }
}

function when(value) {
  if (!value) return ''
  return String(value).slice(0, 16).replace('T', ' ')
}
const money = amount => amount == null ? '' : ' · ¥' + Number(amount).toFixed(2)
const claimLabels = { REIMBURSEMENT: '报销申请', ADVANCE: '备用金申请', SETTLEMENT: '核销申请' }
const scopeLabels = { EXPENSE: '财务（报销/备用金）', RESOLUTION: '决议', INCOME: '收入表' }

export function buildInbox({ committee, representative, tasks = [], resolutions = [], advances = [],
  polls = [], reviews = 0, units = [], now = Date.now() }) {
  const items = new Map()
  function add(type, id, title, sub, web, mini, { deadline, submitted, index, count = 1 } = {}) {
    const key = type + ':' + id
    const end = Date.parse(type === 'advance' && deadline ? deadline + 'T23:59:59+08:00' : deadline)
    const urgent = end - now < 86400000
    const [label, , , action, color] = types[type]
    items.set(key, { key, type, label, action, color, count, index, title, sub, web, mini, urgent,
      time: deadline ? when(deadline) + (type === 'advance' ? ' 前核销' : ' 截止') : submitted ? when(submitted) + ' 提交' : '',
      order: end || Date.parse(submitted) || Infinity, priority: urgent ? 0 : deadline ? 1 : 2 })
  }
  if (committee) {
    const ballots = new Set()
    for (const r of resolutions) {
      if (r.approval_mode !== 'HALF_MAJORITY') continue
      ballots.add(String(r.id))
      if (r.can_handle !== true || r.status !== 'PENDING' || !(Date.parse(r.vote_deadline) > now)) continue
      add('resolution', r.id, r.title, '业委会决议', '/resolutions/' + r.id,
        '/pages/resolutions/detail?id=' + r.id, { deadline: r.vote_deadline })
    }
    for (const [index, t] of tasks.entries()) {
      if (t.subject_type === 'resolution' && ballots.has(String(t.subject_id))) continue
      const id = t.instance_id
      const kind = claimLabels[t.claim_type] || scopeLabels[t.scope] || '业务审批'
      add('approval', id, t.title || t.subject_title || kind, kind + money(t.amount),
        '/tasks?id=' + id, '/pages/approvals/detail?id=' + id, { submitted: t.submitted_at, index })
    }
    for (const a of advances) {
      if (a.type !== 'ADVANCE' || a.status !== 'APPROVED' || a.settlement_id) continue
      add('advance', a.id, a.reason || '备用金核销', '备用金' + money(a.amount),
        '/claims?action=settle&id=' + a.id, '/pages/claims/index?advance=' + a.id,
        { deadline: a.expected_settle_on, submitted: a.created_at })
    }
  }
  for (const p of polls) {
    if (p.status !== 'OPEN' || !p.can_respond || p.responded !== false || (p.deadline && !(Date.parse(p.deadline) > now))) continue
    const vote = p.kind === 'REP_VOTE'
    if (vote ? !representative : p.kind !== 'SURVEY') continue
    add(vote ? 'vote' : 'survey', p.id, p.title, vote ? '业主代表投票' : '意见收集',
      '/polls/' + p.id, '/pages/polls/detail?id=' + p.id, { deadline: p.deadline })
  }
  if (reviews > 0) {
    const pending = units.filter(u => u.pending_application_count > 0)
    add('review', 'housing', '同住人申请 · ' + reviews + ' 条',
      pending.length === 1 ? pending[0].specific_part : '房屋信息', '/units?tab=review',
      '/pages/units/index?review=1', { count: reviews })
  }
  const list = [...items.values()].sort((a,b) => a.priority - b.priority || a.order - b.order)
  const total = list.reduce((n,x) => n + x.count, 0)
  const groups = [{ key: 'all', label: '全部', count: total }]
  for (const [key, [label, name, icon, , color]] of Object.entries(types)) {
    const count = list.reduce((n,x) => n + (x.type === key ? x.count : 0), 0)
    if (count) groups.push({ key, label, name, icon, color, count })
  }
  return { list, total, groups }
}
