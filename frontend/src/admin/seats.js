import { formatDateTime } from '@/shared/format'
import { POSITION_LABELS, statusLabel } from '@/shared/labels'

const fields = { CHAIR: 'chair', VICE_CHAIR: 'vice', MEMBER: 'member', REPRESENTATIVE: 'rep' }
export const positions = Object.entries(fields).map(([value, field]) => ({
  value, label: POSITION_LABELS[value], cap: 'cap_' + field, months: 'term_months_' + field,
  limit: value === 'REPRESENTATIVE' ? 500 : 50
}))
export const bindLabels = { BOUND: '已绑定', PENDING_BIND: '待绑定', CONFLICT: '绑定冲突' }
export const stateOf = row => row.bind_state || (row.user ? 'BOUND' : 'PENDING_BIND')
export const realName = row => row.holder_detail?.name || row.holder?.owner_name
export const nickname = row => row.holder_detail?.nickname || row.user?.nickname || row.user?.account_no
export const person = row => realName(row) || nickname(row) || '未登记姓名'
export const contact = row => row.holder_detail?.phone || row.user?.phone || '未登记'
export const address = row => row.holder_detail?.unit_text || row.holder?.unit_text || '未登记房屋'
export const unitInfo = row => [row.holder_detail?.unit_type, row.holder_detail?.area && row.holder_detail.area + ' ㎡'].filter(Boolean).join(' · ')
const reasons = {
  CHANGED: '职位变更', REVOKED: '管理员撤销', EXPIRED: '任期届满', NOT_OWNER: '不再具备产权业主资格',
  REGISTRY_CHANGED: '清册信息变更', ACCOUNT_CANCELLED: '用户注销', ACCOUNT_MERGED: '账号合并'
}
export const reason = row => reasons[row.end_reason] || statusLabel('seat', row.status)
export function expiring(row, today) {
  const days = (Date.parse(row.term_end) - Date.parse(today)) / 86400000
  return days >= 0 && days <= 30
}
export function termLabel(row, today) {
  if (row.status !== 'ACTIVE') return reason(row)
  if (row.effective === false) return today && row.term_end < today ? '已过期，待归档' : '待生效'
  const days = (Date.parse(row.term_end) - Date.parse(today)) / 86400000
  if (days === 0) return '今天到期'
  return expiring(row, today) ? '距到期 ' + days + ' 天' : '在任期内'
}
export function capacity(config, p) {
  const used = config.occupied?.[p.value]
  const limit = config[p.cap]
  if (limit == null) return '上限未配置'
  if (used == null) return '—'
  if (used === limit) return '已满额'
  return used > limit ? '超额 ' + (used - limit) + ' 席' : '余 ' + (limit - used) + ' 席'
}
export function blocked(config, p) {
  const used = config.occupied?.[p.value]
  return !config[p.months] || config[p.cap] == null || used >= config[p.cap]
}
export const endDate = row => row.ended_at ? formatDateTime(row.ended_at).slice(0, 10) : '未记录'
