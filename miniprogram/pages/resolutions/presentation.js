import { formatDateTime } from '@/utils/labels'

export const collective = row => row?.approval_mode === 'HALF_MAJORITY'
export const pending = row => row?.status === 'PENDING'
export const representative = row => row?.source === 'REPRESENTATIVE'
export function closed(row, now) {
  return collective(row) && pending(row) &&
    (row.deadline_passed || !row.vote_deadline || !(Date.parse(row.vote_deadline) > now))
}
export function state(row, now) {
  if (closed(row, now)) return '结果统计中'
  if (pending(row)) return collective(row) ? '表决中' : '审批中'
  return { APPROVED: '已通过', REJECTED: '未通过', WITHDRAWN: '已撤回', CLOSED: '已结束' }[row.status] || '—'
}
export function deadline(row, now) {
  if (!row.vote_deadline) return ''
  const mins = Math.ceil((Date.parse(row.vote_deadline) - now) / 60000)
  const hint = closed(row, now) ? '已截止' : mins >= 1440 ? '剩余 ' + Math.floor(mins / 1440) + ' 天'
    : mins >= 60 ? '剩余 ' + Math.floor(mins / 60) + ' 小时' : '剩余 ' + mins + ' 分钟'
  return hint + ' · ' + formatDateTime(row.vote_deadline).slice(5) + ' 截止'
}
export const recordNo = id => 'R-' + String(id).padStart(4,'0')
export function ruleText(rule) {
  if (!rule || rule.base == null) return '同意票须超过表决基数的一半。'
  const mode = { ACTIVE: '有效委员席位', CONFIGURED_CAP: '核定委员席位' }[rule.mode]
  return (mode ? '按' + mode + '计算，' : '') + '表决基数为 ' + rule.base + ' 人，至少需要 ' + rule.required + ' 票同意。'
}
