// ocap_web_nav_restructure GROUP_D：Web 导航信息架构调整（US-389~395）。
// 层级：unit（纯配置/路由表）+ integration（真实组件 + 真实 store + 真实 api.js，仅 mock HTTP 层）。
// 新写用例：TC-UNIT-830~834、TC-INT-930~938。
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import ElementPlus from 'element-plus'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)
vi.mock('@/shared/confirm', () => ({ confirmDanger: vi.fn().mockResolvedValue(true) }))

import { mountPage } from './helpers.js'
import { PORTAL_MENU, PORTAL_USER_MENU, ADMIN_MENU, visibleMenu, resolveActive } from '@/layout/menus'
import router from '@/router'
import Claims from '@/portal/Claims.vue'
import PortalUserMenu from '@/portal/PortalUserMenu.vue'
import Home from '@/portal/Home.vue'
import BottomTabBar from '@/portal/BottomTabBar.vue'
import { useHousingStore } from '@/stores/housing'

const { http } = mocked
const flush = async () => { await flushPromises(); await new Promise((r) => setTimeout(r, 0)); await flushPromises() }
const empty = { results: [] }
const ME = ({ guest = false, position = null, labels = ['游客'] } = {}) => ({
  profile: { id: 1, nickname: '张三', phone: '138****0000' },
  identities: {
    is_guest: guest,
    units: [],
    committee: position ? { position } : null,
    labels
  }
})
const collectKeys = (menu, acc = []) => {
  for (const node of menu) {
    acc.push(node.key)
    if (node.children) collectKeys(node.children, acc)
  }
  return acc
}

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  localStorage.setItem('ocap_token', 'tok')
  document.body.innerHTML = ''
})
afterEach(() => { document.body.innerHTML = '' })

describe('导航配置（unit）', () => {
  it('TC-UNIT-830 / AC-389-01：左侧一级导航为 5 项，决议改名为“业委会决议”', () => {
    expect(PORTAL_MENU.map((i) => i.label)).toEqual(['主页', '财务公开', '信息公开', '业委会决议', '投票/调查', '赛博'])
    expect(PORTAL_MENU.map((i) => i.label)).not.toContain('决议')
  })

  it('TC-UNIT-831 / AC-390-01：财务公开下依次为财务报表、报销/备用金、收入表，路由分别为 /reports、/claims、/income', () => {
    const finance = PORTAL_MENU.find((i) => i.key === 'portal.finance')
    expect(finance.label).toBe('财务公开')
    expect(finance.children.map((c) => [c.label, c.to])).toEqual([
      ['财务报表', '/reports'],
      ['报销/备用金', '/claims'],
      ['收入表', '/income']
    ])
  })

  it('TC-UNIT-832 / AC-390-02：非业委会只剩财务报表；业委会可见三项；过滤不修改原配置', () => {
    const finance = PORTAL_MENU.find((i) => i.key === 'portal.finance')
    const guest = visibleMenu([finance], { isCommittee: false })[0]
    const member = visibleMenu([finance], { isCommittee: true })[0]
    expect(guest.children.map((c) => c.label)).toEqual(['财务报表'])
    expect(member.children.map((c) => c.label)).toEqual(['财务报表', '报销/备用金', '收入表'])
    expect(finance.children).toHaveLength(3)
  })

  it('TC-UNIT-833 / AC-390-04：门户、用户、管理三张菜单的 key 全局唯一', () => {
    const keys = [...collectKeys(PORTAL_MENU), ...collectKeys(PORTAL_USER_MENU), ...collectKeys(ADMIN_MENU)]
    expect(new Set(keys).size).toBe(keys.length)
  })

  it('TC-UNIT-834 / AC-395-01、AC-395-02：/claims 与 /claims/todo 均解析到“财务公开 > 报销/备用金”；用户菜单含三项房屋入口且顺序正确', () => {
    expect(resolveActive(PORTAL_MENU, '/claims').leaf.label).toBe('报销/备用金')
    expect(resolveActive(PORTAL_MENU, '/claims/todo').node.label).toBe('财务公开')
    expect(PORTAL_USER_MENU.map((i) => i.label)).toEqual([
      '个人资料', '身份与房屋', '认证与申诉', '同住人申请', '系统设置', '隐私保护指引'
    ])
    const unitItem = PORTAL_USER_MENU.find((i) => i.to === '/units')
    expect(unitItem.badge).toBe('pendingReview')
  })

  it('TC-UNIT-835 / AC-395-02：路由表登记 /claims/todo -> /claims?tab=todo，/claims 不再接收 props.section', () => {
    const routes = router.getRoutes()
    const todo = routes.find((r) => r.path === '/claims/todo')
    const claims = routes.find((r) => r.path === '/claims')
    expect(todo?.redirect).toEqual({ path: '/claims', query: { tab: 'todo' } })
    expect(claims?.props?.section).toBeUndefined()
  })
})

describe('报销/备用金双 Tab（integration）', () => {
  const claimTable = (todoTotal) => ({
    '/me': ME({ position: 'MEMBER', labels: ['户主', '业委会委员'] }),
    '/me/housing': { pending_review_count: 0, units: [] },
    '/me/limits': {},
    '/approval/flows': { results: [] },
    '/ledger/accounts': { results: [] },
    '/claims': (arg) => {
      const p = arg?.params || arg || {}
      if (Number(p.page_size) === 1) return { results: [], count: todoTotal, total: todoTotal }
      return { results: [], count: 0, total: 0 }
    }
  })
  const mountClaims = async (opts, todoTotal = 3) => {
    http.get.mockImplementation(async (url, arg) => {
      const hit = claimTable(todoTotal)[url]
      if (hit === undefined) return empty
      return typeof hit === 'function' ? hit(arg) : hit
    })
    return mountPage(Claims, opts)
  }
  const tabTexts = (wrapper) => wrapper.findAll('.el-tabs__item').map((t) => t.text().replace(/\s+/g, ''))
  const activeTab = (wrapper) => wrapper.find('.el-tabs__item.is-active').text().replace(/\s+/g, '')

  it('TC-INT-930 / AC-391-01：默认打开“我提交的”，列表请求 scope=mine', async () => {
    const { wrapper } = await mountClaims({ path: '/claims' })
    expect(tabTexts(wrapper)).toEqual(['我提交的', '待我审批3'])
    expect(activeTab(wrapper)).toBe('我提交的')
    expect(http.get.mock.calls.some(([url, arg]) => url === '/claims' && (arg?.params?.scope === 'mine'))).toBe(true)
    wrapper.unmount()
  })

  it('TC-INT-931 / AC-391-02：?tab=todo 打开“待我审批”，列表请求 scope=todo', async () => {
    const { wrapper } = await mountClaims({ path: '/claims?tab=todo' })
    expect(activeTab(wrapper)).toBe('待我审批3')
    expect(http.get.mock.calls.some(([url, arg]) => url === '/claims' && (arg?.params?.scope === 'todo') && Number(arg?.params?.page_size) !== 1)).toBe(true)
    wrapper.unmount()
  })

  it('TC-INT-932 / AC-391-03：切换 Tab 写入 URL query；切回“我提交的”清除 tab', async () => {
    const { wrapper, router } = await mountClaims({ path: '/claims' })
    wrapper.findAll('.el-tabs__item')[1].trigger('click')
    await flush()
    expect(router.currentRoute.value.query.tab).toBe('todo')
    expect(activeTab(wrapper)).toBe('待我审批3')
    wrapper.findAll('.el-tabs__item')[0].trigger('click')
    await flush()
    expect(router.currentRoute.value.query.tab).toBeUndefined()
    wrapper.unmount()
  })

  it('TC-INT-933 / AC-391-05、AC-391-06：待审批数 >0 显示数字，=0 不显示数字', async () => {
    const three = await mountClaims({ path: '/claims' }, 3)
    expect(three.wrapper.find('.el-tabs__item .el-badge__content').text()).toBe('3')
    three.wrapper.unmount()
    document.body.innerHTML = ''
    const zero = await mountClaims({ path: '/claims' }, 0)
    expect(zero.wrapper.find('.el-tabs__item .el-badge').exists()).toBe(false)
    zero.wrapper.unmount()
  })

  it('TC-INT-934 / AC-391-02：旧 props.section="todo" 仍打开“待我审批”（无 query 时兜底）', async () => {
    const { wrapper } = await mountClaims({ path: '/', props: { section: 'todo' } })
    expect(activeTab(wrapper)).toBe('待我审批3')
    wrapper.unmount()
  })
})

describe('右上角用户菜单角标（integration）', () => {
  const mountMenu = async (pinia = createPinia()) => {
    setActivePinia(pinia)
    const r = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:pathMatch(.*)*', component: { template: '<i />' } }] })
    r.push('/')
    await r.isReady()
    http.get.mockImplementation(async () => empty)
    const wrapper = mount(PortalUserMenu, { global: { plugins: [pinia, r, ElementPlus] }, attachTo: document.body })
    await flush()
    return { wrapper, router: r, pinia }
  }
  const items = () => [...document.body.querySelectorAll('.el-dropdown-menu__item')]

  it('TC-INT-935 / AC-392-01：菜单项顺序为个人资料、身份与房屋、认证与申诉、同住人申请、系统设置', async () => {
    const { wrapper, pinia } = await mountMenu()
    await wrapper.find('button.user-menu-trigger').trigger('click')
    await flush()
    useHousingStore(pinia).housing.pending_review_count = 2
    await flush()
    expect(items().map((e) => e.querySelector('.user-menu-item > span')?.textContent.trim()).filter(Boolean)).toEqual([
      '个人资料', '身份与房屋', '认证与申诉', '同住人申请', '系统设置', '隐私保护指引'
    ])
    wrapper.unmount()
  })

  it('TC-INT-936 / AC-392-05：同住人待审批 2 条时“身份与房屋”显示 2；0 时不显示数字', async () => {
    const { wrapper, pinia } = await mountMenu()
    await wrapper.find('button.user-menu-trigger').trigger('click')
    await flush()
    const housing = useHousingStore(pinia)
    housing.housing.pending_review_count = 2
    await flush()
    const target = () => items().find((e) => e.textContent.includes('身份与房屋'))
    expect(target().querySelector('.side-badge')?.textContent).toBe('2')
    housing.housing.pending_review_count = 0
    await flush()
    expect(target().querySelector('.side-badge')).toBeNull()
    wrapper.unmount()
  })
})

describe('首页管理快捷与手机底栏（integration）', () => {
  const homeTable = (taskCount) => ({
    '/me': ME({ position: 'MEMBER', labels: ['户主', '业委会委员'] }),
    '/me/housing': { pending_review_count: 0, units: [] },
    '/approval/tasks': { results: Array.from({ length: taskCount }, (_, i) => ({ instance_id: i + 1, scope: 'EXPENSE', subject_title: `报销#${i + 1}` })) },
    '/resolutions': empty,
    '/polls': empty,
    '/ledger/accounts/summary': { accounts: [], total_balance: '0.00' },
    '/info/posts': empty
  })

  it('TC-INT-937 / AC-393-01、AC-393-02、AC-393-05：管理快捷含“待办”并链接 /tasks；数量 >0 显示数字', async () => {
    http.get.mockImplementation(async (url) => homeTable(4)[url] ?? empty)
    const { wrapper } = await mountPage(Home)
    const manage = wrapper.findAll('section').find((s) => s.text().includes('管理快捷'))
    const todoLink = manage.findAll('a').find((a) => a.text().includes('待办'))
    expect(todoLink).toBeTruthy()
    expect(todoLink.attributes('href')).toBe('/tasks')
    expect(todoLink.find('.count-pill').text()).toBe('4')
    expect(wrapper.text()).not.toContain('待办审批 · 0')
    wrapper.unmount()
  })

  it('TC-INT-938 / AC-393-05：待办数量为 0 时隐藏数字', async () => {
    http.get.mockImplementation(async (url) => homeTable(0)[url] ?? empty)
    const { wrapper } = await mountPage(Home)
    const manage = wrapper.findAll('section').find((s) => s.text().includes('管理快捷'))
    const todoLink = manage.findAll('a').find((a) => a.text().includes('待办'))
    expect(todoLink.find('.count-pill').exists()).toBe(false)
    wrapper.unmount()
  })

  it('TC-INT-939 / AC-394-02：手机底部 Tab 显示“业委会决议”，不再有单独“决议”', async () => {
    http.get.mockImplementation(async () => empty)
    const { wrapper } = await mountPage(BottomTabBar)
    const labels = wrapper.findAll('.tabbar a').map((a) => a.text().trim())
    expect(labels).toContain('业委会决议')
    expect(labels).not.toContain('决议')
    wrapper.unmount()
  })
})
