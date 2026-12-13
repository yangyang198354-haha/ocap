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
  { key: 'system', label: '系统设置', url: '/pages/settings/index' },
  { key: 'privacy', label: MP_USER_TITLES.privacy, url: '/pages/privacy/index' }
]

export const MP_ACCOUNT_TABS = [
  { key: 'profile', label: '个人资料' },
  { key: 'phone', label: '绑定手机' },
  { key: 'email', label: '邮箱验证' },
  { key: 'cancel', label: '账号注销' }
]

export const MP_SETTINGS_TABS = [
  { key: 'style', label: '界面风格' }
]
