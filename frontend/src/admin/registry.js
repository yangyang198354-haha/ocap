export const UNIT_TYPES = [
  { value: 'RESIDENCE', label: '住宅' },
  { value: 'APARTMENT', label: '公寓' },
  { value: 'SHOP', label: '商铺' },
  { value: 'PARKING', label: '车位' },
  { value: 'OTHER', label: '其他' }
]

export function typeLabel(code) {
  return UNIT_TYPES.find(item => item.value === code)?.label || code || '未登记'
}

export function actionLabel(row) {
  if (!row.owners?.length) return '登记'
  return !row.unit_type || row.owners.some(o => !o.phones?.length || !o.name) ? '补全' : '编辑'
}
