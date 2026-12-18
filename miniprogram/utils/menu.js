export const MP_USER_ENTRIES = [
  { key: 'user', label: '个人资料', url: '/pages/account/index' },
  { key: 'paint', label: '主题外观', url: '/pages/settings/index' },
  { key: 'lock', label: '隐私保护', url: '/pages/privacy/index' }
]

export const isOwner = unit => ['HEAD', 'OWNER'].includes(unit?.role)
export const housingUrl = (view, id) => '/pages/units/index' +
  (view ? '?view=' + view + (id ? '&unit=' + encodeURIComponent(id) : '') : '')
export const goHousing = (view, id) => uni.navigateTo({ url: housingUrl(view, id) })
export const maskPhone = value => value ? value.replace(/^(\d{3})\d{4}(\d{4})$/, '$1****$2') : '未绑定'
