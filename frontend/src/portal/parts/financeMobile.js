const formatter = new Intl.NumberFormat('zh-CN', { minimumFractionDigits:2, maximumFractionDigits:2 })
export function cash(value, masked, sign = '') {
  if (masked) return '••••••'
  if (value == null || value === '' || !Number.isFinite(Number(value))) return '—'
  return sign + '¥' + formatter.format(value)
}

export const periodLabel = row => row.period_type === 'YEAR'
  ? row.year + ' 年度' : row.year + ' 年第 ' + row.quarter + ' 季度'

export function monthly(accounts, key) {
  if (!accounts.length || accounts.some(a => a[key] == null)) return null
  return accounts.reduce((sum,a) => sum + Math.round(Number(a[key]) * 100), 0) / 100
}

export function byDate(a, b) {
  return String(b.occurred_on).localeCompare(String(a.occurred_on)) || b.id - a.id
}
