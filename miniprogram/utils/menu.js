import { MP_BOTTOM_TABS } from './portalTabs'
export { MP_BOTTOM_TABS }
import { beginPortalLeave } from './portalMotion'

import { PRIVACY_TITLE } from '../../shared/privacy.mjs'

export const MP_USER_TITLES = {
  housing: '我的房屋',
  verification: '房屋关联申请',
  residents: '同住管理',
  privacy: PRIVACY_TITLE
}

// MOD-181 / IFC-400：小程序菜单文案与分组。
export const MP_HOUSING_TABS = [
  { key: 'identity', label: MP_USER_TITLES.housing },
  { key: 'appeal', label: MP_USER_TITLES.verification },
  { key: 'applications', label: MP_USER_TITLES.residents }
]

export const MP_USER_ENTRIES = [
  { key: 'profile', label: '个人资料', url: '/pages/account/index' },
  { key: 'housing', label: MP_USER_TITLES.housing, url: '/pages/units/index' },
  { key: 'verification', label: MP_USER_TITLES.verification, url: '/pages/units/index?view=auth' },
  { key: 'residents', label: MP_USER_TITLES.residents, url: '/pages/units/index?view=manage' },
  { key: 'system', label: '主题外观', url: '/pages/settings/index?tab=style' },
  { key: 'privacy', label: MP_USER_TITLES.privacy, url: '/pages/privacy/index' }
]

export const MP_ACCOUNT_TABS = [
  { key: 'profile', label: '个人资料' },
  { key: 'phone', label: '绑定手机' },
  { key: 'password', label: '设置密码' },
  { key: 'email', label: '邮箱验证' },
  { key: 'cancel', label: '账号注销' }
]

export const MP_HOUSING_ENTRIES = MP_USER_ENTRIES.filter(item =>
  ['housing', 'verification', 'residents'].includes(item.key))
export const STYLE_URL = '/pages/settings/index?tab=style'

// switchTab 不支持查询参数，编辑请求只在下一次显示「我的」时消费。
let editRequested = false
export function openProfileEditor() {
  editRequested = true
  uni.switchTab({
    url: '/pages/me/index',
    fail() {
      editRequested = false
      uni.showToast({ title: '无法打开个人资料', icon: 'none' })
    }
  })
}
export function takeProfileEditRequest() {
  const requested = editRequested
  editRequested = false
  return requested
}

export function navigatePortal(url) {
  const target = MP_BOTTOM_TABS.findIndex(tab => tab.path === url)
  beginPortalLeave(target)
  if (target >= 0) return uni.switchTab({ url })
  return uni.navigateTo({ url })
}

export const isOwner = unit => ['HEAD', 'OWNER'].includes(unit?.role)
export const housingUrl = (view, id) => '/pages/units/index' +
  (view ? '?view=' + view + (id ? '&unit=' + encodeURIComponent(id) : '') : '')
export const goHousing = (view, id) => uni.navigateTo({ url: housingUrl(view, id) })
export const maskPhone = value => value ? value.replace(/^(\d{3})\d{4}(\d{4})$/, '$1****$2') : '未绑定'
