// MOD-120 / IFC-316、IFC-317：导航菜单配置与纯函数（宽屏侧栏、窄屏切换条、管理端抽屉共用）。
// 约定：key 在全菜单内唯一；默认（首个）二级分区沿用旧路径；'/' 仅精确匹配。

import { PRIVACY_TITLE } from '../../../shared/privacy.mjs'
import { POLLS_TITLE } from '../../../shared/portal-titles.mjs'

export const PORTAL_TITLES = {
  claims: '报销与备用金',
  income: '收入表维护',
  resolutions: '议事表决',
  polls: POLLS_TITLE,
  cyber: '赛博宇宙'
}

export const PORTAL_MENU = [
  { key: 'home', label: '主页', audience: 'all', match: ['/'], to: '/' },
  // MOD-238：财务公开一级项全员可见，子项按身份过滤（财务报表全员；报销/备用金、收入表仅业委会）
  {
    key: 'portal.finance', label: '财务公开', audience: 'all', match: ['/reports', '/claims', '/income'],
    children: [
      { key: 'portal.finance.reports', label: '财务报表', audience: 'all', to: '/reports' },
      { key: 'portal.finance.claims', label: PORTAL_TITLES.claims, audience: 'committee', to: '/claims' },
      { key: 'portal.finance.income', label: PORTAL_TITLES.income, audience: 'committee', to: '/income' }
    ]
  },
  { key: 'info', label: '信息公开', audience: 'all', match: ['/info'], to: '/info' },
  {
    key: 'resolutions', label: PORTAL_TITLES.resolutions, audience: 'all', match: ['/resolutions'],
    children: [
      { key: 'resolutions.public', label: '议事记录', to: '/resolutions' },
      { key: 'resolutions.mine', label: '我发起的', to: '/resolutions/mine' },
      { key: 'resolutions.todo', label: '待我表决', to: '/resolutions/todo' }
    ]
  },
  { key: 'polls', label: PORTAL_TITLES.polls, audience: 'all', match: ['/polls'], to: '/polls' },
  { key: 'cyber', label: PORTAL_TITLES.cyber, audience: 'all', match: ['/cyber'], to: '/cyber' }
]

export const PORTAL_USER_TITLES = {
  housing: '房屋信息',
  verification: '房屋关联申请',
  residents: '同住信息',
  privacy: PRIVACY_TITLE
}

// 右上角菜单与窄屏“我的”页共用。
export const PORTAL_USER_MENU = [
  { key: 'me.profile', label: '个人资料', to: '/me/profile' },
  { key: 'me.units', label: PORTAL_USER_TITLES.housing, to: '/units', badge: 'pendingReview' },
  { key: 'me.appeal', label: PORTAL_USER_TITLES.verification, to: '/units/appeal' },
  { key: 'me.applications', label: PORTAL_USER_TITLES.residents, to: '/units/applications' },
  { key: 'me.settings', label: '系统设置', to: '/me/settings' },
  { key: 'me.privacy', label: PORTAL_USER_TITLES.privacy, to: '/me/privacy' }
]

// MOD-175 / REQ-NFUNC-061：展开/收起 400ms；悬停意图延迟 180ms。
export const USER_MENU_TIMING = { transitionMs: 400, hoverIntentMs: 180 }

export const ADMIN_MENU = [
  { key: 'admin.home', label: '管理主页', audience: 'all', match: ['/admin/home'], to: '/admin/home' },
  { key: 'registry', label: '业主清册', audience: 'all', match: ['/admin/registry'], to: '/admin/registry' },
  { key: 'appeals', label: '申诉', audience: 'all', match: ['/admin/appeals'], to: '/admin/appeals' },
  { key: 'memberships', label: '房屋关系', audience: 'all', match: ['/admin/memberships'], to: '/admin/memberships' },
  { key: 'seats', label: '业委会角色', audience: 'all', match: ['/admin/seats'], to: '/admin/seats' },
  { key: 'flows', label: '审批流程', audience: 'all', match: ['/admin/flows'], to: '/admin/flows' },
  {
    key: 'finance', label: '财务', audience: 'all', match: ['/admin/finance'],
    children: [
      { key: 'finance.claims', label: '报销/备用金记录', to: '/admin/finance' },
      { key: 'finance.limit', label: '金额上限', to: '/admin/finance/limit' },
      { key: 'finance.categories', label: '收支类型管理', to: '/admin/finance/categories' },
      { key: 'finance.accounts', label: '账户管理', to: '/admin/finance/accounts' }
    ]
  },
  {
    key: 'users', label: '账号', audience: 'all', match: ['/admin/users'],
    children: [
      { key: 'users.admins', label: '管理员账号', to: '/admin/users' },
      { key: 'users.registered', label: '注册用户', to: '/admin/users/registered' }
    ]
  },
  {
    key: 'content', label: '内容管理', audience: 'all', match: ['/admin/content'],
    children: [
      { key: 'content.posts', label: '信息公开', to: '/admin/content/posts', activeOn: ['/admin/content/posts'] },
      { key: 'content.styles', label: '版式模板', to: '/admin/content/styles' },
      { key: 'content.media', label: '素材库', to: '/admin/content/media' },
      { key: 'content.models', label: 'AI 服务·模型与生成服务', to: '/admin/content/services' },
      { key: 'content.prompts', label: 'AI 服务·提示词模板', to: '/admin/content/services/prompts' },
      { key: 'content.platforms', label: '平台账户', to: '/admin/content/platforms' },
      { key: 'content.settings', label: '内容参数', to: '/admin/content/settings' }
    ]
  },
  {
    key: 'audit', label: '审计/配置', audience: 'all', match: ['/admin/audit'],
    children: [
      { key: 'audit.config', label: '系统配置', to: '/admin/audit' },
      { key: 'audit.logs', label: '审计日志', to: '/admin/audit/logs' }
    ]
  },
  {
    key: 'admin.cyber', label: '赛博', audience: 'all', match: ['/admin/cyber'],
    children: [
      { key: 'admin.cyber.knowledge', label: '知识库管理', to: '/admin/cyber/knowledge' },
      { key: 'admin.cyber.audit', label: '问答审计', to: '/admin/cyber/audits' },
      { key: 'admin.cyber.provider', label: '供应方配置', to: '/admin/cyber/provider-config' }
    ]
  }
]

// 旧地址兼容（REQ-FUNC-215）：/units#appeal → /units/appeal；/units#review 本身即目的地（身份页底部卡片，ADR-133）
export const LEGACY_UNITS_HASH = { '#appeal': '/units/appeal' }

export function isPathMatch(path, pattern) {
  if (typeof path !== 'string' || typeof pattern !== 'string') return false
  if (pattern === '/') return path === '/'
  return path === pattern || path.startsWith(`${pattern}/`)
}

// auth.me 未加载时 isCommittee 为 false，先显示全员项（AC-211-04）；不置灰
// MOD-238：子项同样按 audience 递归过滤（如财务公开下仅业委会成员可见报销/备用金与收入表）
export function visibleMenu(menu, ctx) {
  const isCommittee = Boolean(ctx?.isCommittee)
  const visible = (node) => node.audience !== 'committee' || isCommittee
  return (menu || []).filter(visible).map((node) => {
    if (!node.children) return node
    return { ...node, children: visibleMenu(node.children, ctx) }
  })
}

export function resolveActive(menu, path) {
  const none = { node: null, leaf: null }
  if (typeof path !== 'string' || !path) return none
  const node = (menu || []).find((item) => item.match.some((pattern) => isPathMatch(path, pattern)))
  if (!node) return none
  const children = node.children || []
  const leaf = children.find((item) => item.to === path) ||
    children.find((item) => (item.activeOn || []).some((pattern) => isPathMatch(path, pattern))) ||
    null
  return { node, leaf }
}

export function nextOpenKey(menu, path) {
  const { node } = resolveActive(menu, path)
  return node && node.children ? node.key : null
}
