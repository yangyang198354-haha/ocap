export const MP_USER_TITLES = {
  housing: '房屋信息',
  verification: '身份核验',
  residents: '同住信息',
  privacy: '隐私保护'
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
  { key: 'verification', label: MP_USER_TITLES.verification, url: '/pages/units/index?tab=appeal' },
  { key: 'residents', label: MP_USER_TITLES.residents, url: '/pages/units/index?tab=applications' },
  { key: 'system', label: '系统设置', url: '/pages/settings/index' },
  { key: 'privacy', label: MP_USER_TITLES.privacy, url: '/pages/privacy/index' }
]

export const MP_ACCOUNT_TABS = [
  { key: 'profile', label: '个人资料' },
  { key: 'phone', label: '绑定手机' },
  { key: 'password', label: '设置密码' },
  { key: 'email', label: '邮箱验证' },
  { key: 'cancel', label: '账号注销' }
]

export const MP_SETTINGS_TABS = [
  { key: 'style', label: '界面风格' }
]

export const MP_BOTTOM_TABS = [
  { label: '首页', path: '/pages/index/index', icon: 'home' },
  { label: '信息公开', path: '/pages/info/index', icon: 'doc', children: ['/pages/info/detail'] },
  { label: '赛博', path: '/pages/cyber/index', icon: 'robot' },
  {
    label: '我的', path: '/pages/me/index', icon: 'user',
    children: ['/pages/account/index', '/pages/settings/index', '/pages/privacy/index',
      '/pages/phone/index', '/pages/email/index', '/pages/cancel/index']
  }
]

export function navigatePortal(url) {
  if (MP_BOTTOM_TABS.some((tab) => tab.path === url)) return uni.switchTab({ url })
  return uni.navigateTo({ url })
}
