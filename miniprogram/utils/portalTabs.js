export const MP_BOTTOM_TABS = [
  { label: '首页', path: '/pages/index/index', icon: 'home' },
  { label: '信息公开', path: '/pages/info/index', icon: 'doc', children: ['/pages/info/detail'] },
  { label: '赛博宇宙', path: '/pages/cyber/index', icon: 'orbit' },
  { label: '财务公开', path: '/pages/reports/overview', icon: 'wallet', children: ['/pages/reports/index', '/pages/reports/detail'] },
  {
    label: '我的', path: '/pages/me/index', icon: 'user',
    children: ['/pages/account/index', '/pages/account/user', '/pages/units/index', '/pages/settings/index', '/pages/privacy/index',
      '/pages/phone/index', '/pages/email/index', '/pages/cancel/index']
  }
]
