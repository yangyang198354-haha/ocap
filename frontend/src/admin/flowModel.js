import { APPROVAL_MODE_TEXT, FLOW_SCOPE_TEXT, STEP_STRATEGY_LABELS } from '@/shared/labels'

export const voting = flow => flow.mode === 'HALF_MAJORITY'
export const person = user => user.real_name || user.display_name || user.real_names?.[0] || user.account_no || '用户#' + user.id
export const strategy = step => step.strategy === 'ALL' ? '会签' : '或签'
export const rule = step => step.strategy === 'ALL' ? '所有人同意才通过，任一人拒绝即驳回。' : '任一人同意即通过，全部拒绝才驳回。'
export const maxSteps = 50
let sequence = 0
export const newStep = () => ({ key: ++sequence, name: '', strategy: 'ANY', approvers: [] })

// 老流程只有平铺的审批人名单，与审批引擎一致，折算为单步或签。
export function normalize(flow) {
  let steps = flow.steps || []
  if (voting(flow)) steps = []
  else if (!steps.length && flow.approvers?.length) {
    steps = [{ name: flow.name, strategy: 'ANY', approvers: flow.approvers }]
  }
  return { ...flow, steps, approverCount: new Set(steps.flatMap(s => s.approvers.map(a => a.id))).size }
}

export function draftOf(row, copy = false) {
  return {
    name: copy ? row.name.slice(0, 56) + '（副本）' : row?.name || '',
    scope: row?.scope || 'RESOLUTION',
    mode: row?.mode || 'DESIGNATED',
    is_active: copy || (row?.is_active ?? true),
    steps: row?.steps.length ? row.steps.map(s => ({
      ...newStep(), name: s.name, strategy: s.strategy, approvers: [...s.approvers]
    })) : [newStep()]
  }
}

export function issues(flow, vote) {
  if (voting(flow)) return vote?.can_pass === false ? ['当前可投票人数不足以达到通过票数。'] : []
  if (!flow.steps.length) return ['未配置审批步骤。']
  return flow.steps.flatMap((s, i) => {
    const prefix = '第 ' + (i + 1) + ' 步'
    const invalid = s.approvers.filter(a => a.eligible === false)
    if (!s.approvers.length) return [prefix + '未设置审批人。']
    if (invalid.length) return [prefix + '的' + invalid.map(person).join('、') + '已无审批资格，请重新选择。']
    return []
  })
}

export function financeWarning(step) {
  if (!step.approvers.length) return ''
  if (step.approvers.length === 1) return '只有一名审批人，该成员本人发起时将无法提交。'
  return step.strategy === 'ALL' ? '发起人若在会签名单中，将无法集齐全部同意。' : ''
}

export function flowPayload(draft, row) {
  const data = { name: draft.name.trim(), scope: draft.scope, mode: draft.mode }
  if (row) {
    data.is_active = draft.is_active
    data.expected_version = row.version
  }
  if (voting(draft)) data.approver_ids = []
  else data.steps = draft.steps.map(s => ({
    name: s.name.trim(), strategy: s.strategy, approver_ids: s.approvers.map(a => a.id)
  }))
  return data
}

export function changes(row, draft) {
  if (!row) return []
  const result = []
  function compare(field, from, to) {
    if (from !== to) result.push({ field, from, to })
  }
  compare('流程名称', row.name, draft.name.trim())
  compare('适用范围', FLOW_SCOPE_TEXT[row.scope], FLOW_SCOPE_TEXT[draft.scope])
  compare('审批方式', APPROVAL_MODE_TEXT[row.mode], APPROVAL_MODE_TEXT[draft.mode])
  compare('状态', row.is_active ? '启用' : '停用', draft.is_active ? '启用' : '停用')
  const next = voting(draft) ? [] : draft.steps
  function describe(step) {
    if (!step) return '无'
    const people = step.approvers.map(a => person(a) + '（' + (a.account_no || '#' + a.id) + '）').sort().join('、')
    return [step.name.trim(), STEP_STRATEGY_LABELS[step.strategy], people].join(' · ')
  }
  for (let i = 0; i < Math.max(row.steps.length, next.length); i++) {
    compare('第 ' + (i + 1) + ' 步', describe(row.steps[i]), describe(next[i]))
  }
  return result
}
