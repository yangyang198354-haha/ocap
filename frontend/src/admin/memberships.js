const sources = { REGISTRY: '清册认证', APPEAL: '申诉通过', APPLICATION: '同住人申请' }

export const sourceLabel = row => sources[row.source] || '来源未登记'
export const personName = row => row.real_name || row.user.nickname || row.user.account_no || '用户 #' + row.user.id
export const unitInfo = row => [row.unit_type || '类型未登记', row.area ? row.area + ' ㎡' : '面积未登记'].join(' · ')

const preferenceKey = 'ocap_admin_memberships_view'
export function preferredMode() {
  try {
    const mode = localStorage.getItem(preferenceKey)
    if (['unit', 'columns'].includes(mode)) return mode
  } catch { /* 浏览器禁用本地存储时仍可查询 */ }
  return 'list'
}

export function rememberMode(mode) {
  try {
    localStorage.setItem(preferenceKey, mode)
  } catch { /* 仅保留本次选择 */ }
}
