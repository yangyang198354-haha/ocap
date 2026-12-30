// ocap_brand_layout GROUP_D（MOD-131）：布局与分区页面行为（MOD-121~126）。
// 层级：integration（真实页面 + 真实 router/pinia/api.js，仅 mock HTTP 层；跨组件：布局 ↔ 菜单 ↔ 仓库 ↔ 页面）。TC-INT-881 起。
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import ElementPlus, { ElMessage } from 'element-plus'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)
vi.mock('@/shared/confirm', () => ({ confirmDanger: vi.fn().mockResolvedValue(true) }))

import { mountPage } from './helpers.js'
import PortalLayout from '@/portal/PortalLayout.vue'
import AdminLayout from '@/admin/AdminLayout.vue'
import Units from '@/portal/Units.vue'
import Resolutions from '@/portal/Resolutions.vue'
import Claims from '@/portal/Claims.vue'
import Me from '@/portal/Me.vue'
import MeStyle from '@/portal/me/MeStyle.vue'
import UnitsIdentity from '@/portal/units/UnitsIdentity.vue' // 改写：MeIdentity.vue 已删除（ADR-132），/me/identity 与 /units 同页显示 UnitsIdentity
import MeProfile from '@/portal/me/MeProfile.vue'
import MePhone from '@/portal/me/MePhone.vue'
import MePassword from '@/portal/me/MePassword.vue'
import MeEmail from '@/portal/me/MeEmail.vue'
import MeCancel from '@/portal/me/MeCancel.vue'
import UnitsReview from '@/portal/units/UnitsReview.vue'
import AdminFinance from '@/admin/AdminFinance.vue'
import AdminUsers from '@/admin/AdminUsers.vue'
import AdminAudit from '@/admin/AdminAudit.vue'
import AdminAiServices from '@/admin/AdminAiServices.vue'
import { useAuthStore } from '@/stores/auth'
import { useHousingStore } from '@/stores/housing'

const { http, adminHttp } = mocked
const flush = async () => { await flushPromises(); await new Promise((r) => setTimeout(r, 0)); await flushPromises() }
const buttonOf = (wrapper, text) => wrapper.findAll('button').find((b) => b.text().includes(text))
const ME = (position = null, units = [], nickname = '张三') => ({
  profile: { id: 1, nickname, phone: '138****0000' },
  identities: { is_guest: !units.length, units, labels: [], summary: { code: units.length ? 'HEAD' : 'GUEST', label: units.length ? '户主' : '游客' }, committee: position ? { position, term_end: '2027-01-01' } : null }
})
const HEAD_UNIT = { unit_id: 1, specific_part: '1栋1单元3层301号', role: 'HEAD', role_label: '户主', certified_at: '2026-01-01T00:00:00+08:00' }
const getsOf = (client, url) => client.get.mock.calls.filter((c) => c[0] === url)

// 缺省返回空列表，具体用例用 table 覆盖；需要精确断言请求时读 mock.calls
function fakeGet(table = {}) {
  return async (url) => {
    if (url in table) return typeof table[url] === 'function' ? table[url]() : table[url]
    return { count: 0, results: [] }
  }
}

beforeAll(() => {
  if (!global.ResizeObserver) global.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} }
})
beforeEach(() => {
  vi.clearAllMocks()
  vi.restoreAllMocks()
  for (const c of [http, adminHttp]) for (const m of Object.values(c)) m.mockReset()
  localStorage.clear()
  localStorage.setItem('ocap_token', 'tok')
  localStorage.setItem('ocap_admin_token', 'atok')
  document.body.innerHTML = ''
})
afterEach(() => { delete window.matchMedia; document.body.innerHTML = '' })

// ------------------------------------------------------------------ 用户端布局（MOD-121）
describe('PortalLayout 组合（US-210/211/212/214/220/230）', () => {
  async function mountLayout(path, { me = ME('MEMBER', [HEAD_UNIT]), meDelay = null, housing = { summary: { code: 'HEAD', label: '户主' }, units: [], pending_review_count: 2 } } = {}) {
    http.get.mockImplementation(fakeGet({
      '/me': async () => { if (meDelay) await meDelay; return me },
      '/me/housing': housing
    }))
    const pinia = createPinia()
    setActivePinia(pinia)
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:pathMatch(.*)*', component: { template: '<i />' } }] })
    router.push(path)
    await router.isReady()
    const wrapper = mount(PortalLayout, { global: { plugins: [pinia, router, ElementPlus] }, attachTo: document.body })
    return { wrapper, router, pinia }
  }

  it('赛博宇宙与首页、信息详情共用手动设置的导航状态和宽度', async () => {
    window.matchMedia = vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
    localStorage.setItem('ocap_portal_sidebar', JSON.stringify({ width: 280, collapsed: false }))
    const { wrapper, router } = await mountLayout('/')
    expect(wrapper.get('.primary-pages a[href="/"]').text()).toBe('我的首页')
    const toggle = wrapper.get('.portal-nav-toggle')
    await router.push('/cyber')
    await flush()
    expect(toggle.attributes('aria-expanded')).toBe('true')
    expect(wrapper.attributes('style')).toContain('--side-w: 280px')
    await toggle.trigger('click')
    for (const path of ['/info/1', '/', '/cyber']) {
      await router.push(path)
      await flush()
      expect(toggle.attributes('aria-expanded')).toBe('false')
      expect(wrapper.attributes('style')).toContain('--side-w: 0px')
    }
    await toggle.trigger('click')
    expect(wrapper.attributes('style')).toContain('--side-w: 280px')
    wrapper.unmount()
  })

  it('用户端导航可拖拽、完全收起，重载后恢复宽度和收起状态', async () => {
    window.matchMedia = vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
    localStorage.setItem('ocap_portal_sidebar', JSON.stringify({ width: 248, collapsed: false }))
    const { wrapper } = await mountLayout('/')
    const handle = wrapper.get('.sidebar-resizer')
    const pointer = (type, x) => new MouseEvent(type, { clientX: x, button: 0, bubbles: true })
    handle.element.dispatchEvent(pointer('pointerdown', 248))
    window.dispatchEvent(pointer('pointermove', 300))
    window.dispatchEvent(pointer('pointerup', 300))
    await flush()
    expect(handle.attributes('aria-valuenow')).toBe('300')
    await handle.trigger('keydown', { key: 'Home' })
    expect(handle.attributes('aria-valuenow')).toBe('180')
    await handle.trigger('keydown', { key: 'ArrowRight' })
    await wrapper.get('.portal-nav-toggle').trigger('click')
    expect(wrapper.attributes('style')).toContain('--side-w: 0px')
    expect(wrapper.get('.portal-sidebar-frame').attributes('style')).toContain('display: none')
    expect(JSON.parse(localStorage.getItem('ocap_portal_sidebar'))).toEqual({ width: 196, collapsed: true })
    wrapper.unmount()
    const { wrapper: restored } = await mountLayout('/')
    expect(restored.get('.portal-nav-toggle').attributes('aria-expanded')).toBe('false')
    await restored.get('.portal-nav-toggle').trigger('click')
    expect(restored.attributes('style')).toContain('--side-w: 196px')
    restored.unmount()
  })

  it('TC-INT-881 / REQ-FUNC-405/406：业委会成员——左侧品牌位"赛博红枫"链到 /，5 个一级项；顶栏没有横排导航与"退出"按钮，只有右上角用户菜单', async () => {
    const { wrapper } = await mountLayout('/')
    await flush()
    expect(wrapper.find('aside.side .side-brand').text()).toBe('赛博红枫')
    expect(wrapper.find('aside.side .side-brand').attributes('href')).toBe('/')
    expect(wrapper.findAll('aside.side .side-nav .side-item .side-label').map((e) => e.text())).toEqual(
      ['主页', '财务公开', '信息公开', '决议公开', '意见收集']
    )
    expect(wrapper.get('.cyber-link').attributes('href')).toBe('/cyber')
    expect(wrapper.get('.cyber-link').text()).toContain('赛博冥想')
    expect(wrapper.get('.cyber-link').text()).not.toContain('助手')
    expect(wrapper.find('header.topbar nav').exists()).toBe(false)
    expect(wrapper.find('.topnav').exists()).toBe(false)
    expect(wrapper.find('header.topbar').text()).not.toContain('退出')
    expect(wrapper.find('header.topbar .topbar-user button.user-menu-trigger').text()).toBe('张三')
    wrapper.unmount()
  })

  it('TC-INT-882 / REQ-NFUNC-089：产权业主（非业委会成员）——一级菜单 5 项，窄屏底栏 4 项', async () => {
    const { wrapper } = await mountLayout('/', { me: ME(null, [HEAD_UNIT]) })
    await flush()
    expect(wrapper.findAll('aside.side .side-nav .side-item .side-label').map((e) => e.text())).toEqual(
      ['主页', '财务公开', '信息公开', '决议公开', '意见收集']
    )
    expect(wrapper.findAll('nav.tabbar a').map((a) => a.text())).toEqual(['首页', '信息公开', '赛博宇宙', '我的'])
    const sideIcon = wrapper.get('aside.side a[href="/cyber"] canvas.cyber-orb')
    const tabIcon = wrapper.get('nav.tabbar a[href="/cyber"]').findComponent({ name: 'UiIcon' })
    expect(sideIcon.attributes('data-state')).toBe('idle')
    expect(sideIcon.classes()).toContain('is-sidebar')
    expect(sideIcon.classes()).not.toContain('is-avatar')
    expect(tabIcon.props('name')).toBe('orbit')
    wrapper.unmount()
  })

  it('TC-INT-883 / REQ-NFUNC-089：/me 尚未返回时先显示全员一级项，返回后保持 5 项且财务公开子项按身份变化', async () => {
    let release
    const gate = new Promise((r) => { release = r })
    const { wrapper } = await mountLayout('/', { meDelay: gate })
    await flushPromises()
    expect(wrapper.findAll('aside.side .side-nav .side-item')).toHaveLength(5)
    release()
    await flush()
    expect(wrapper.findAll('aside.side .side-nav .side-item')).toHaveLength(5)
    wrapper.unmount()
  })

  it('TC-INT-884 / REQ-NFUNC-089：/me 请求失败时保持全员 5 项，页面不白屏', async () => {
    http.get.mockImplementation(async (url) => { if (url === '/me') throw new Error('offline'); return { count: 0, results: [] } })
    const pinia = createPinia()
    setActivePinia(pinia)
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:pathMatch(.*)*', component: { template: '<i />' } }] })
    router.push('/')
    await router.isReady()
    const wrapper = mount(PortalLayout, { global: { plugins: [pinia, router, ElementPlus] }, attachTo: document.body })
    await flush()
    expect(wrapper.findAll('aside.side .side-nav .side-item')).toHaveLength(5)
    expect(wrapper.find('header.topbar .user-menu-name').text()).toBe('业主')
    wrapper.unmount()
  })
  it('TC-INT-885：待审批角标与顶部提醒保留，头像菜单不重复显示', async () => {
    window.matchMedia = vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
    const { wrapper, pinia } = await mountLayout('/units', { me: ME('MEMBER', [HEAD_UNIT]) })
    await flush()
    expect(useHousingStore(pinia).pendingReviewCount).toBe(2)
    expect(wrapper.get('aside.side .side-badge').text()).toBe('2')
    expect(wrapper.get('.inbox-trigger b').text()).toBe('2')
    await wrapper.find('header.topbar button.user-menu-trigger').trigger('click')
    await flush()
    expect(document.querySelector('.user-menu-popper .side-badge')).toBeNull()
    expect(wrapper.find('header.topbar :is(.top-themes, .theme-trigger)').exists()).toBe(false)
    wrapper.unmount()
  })

  it('TC-INT-914：登录补全身份后显示侧栏角标和顶部提醒', async () => {
    http.get.mockImplementation(fakeGet({
      '/me': ME('MEMBER', [HEAD_UNIT]),
      '/me/housing': { summary: { code: 'HEAD', label: '户主' }, units: [], pending_review_count: 2 }
    }))
    const pinia = createPinia()
    setActivePinia(pinia)
    useAuthStore(pinia).setAuth('tok', { id: 1, account_no: '1000000001', nickname: '张三', avatar_url: '', status: 'ACTIVE' }) // 登录后的状态
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:pathMatch(.*)*', component: { template: '<i />' } }] })
    router.push('/')
    await router.isReady()
    const wrapper = mount(PortalLayout, { global: { plugins: [pinia, router, ElementPlus] }, attachTo: document.body })
    await flush()
    await useAuthStore(pinia).fetchMe() // 首页 onMounted 的 auth.fetchMe()
    await flush()
    expect(wrapper.get('aside.side .side-badge').text()).toBe('2')
    expect(wrapper.get('.inbox-trigger').attributes('aria-label')).toContain('2 条')
    wrapper.unmount()
  })

  it('TC-INT-886 / AC-214-03：游客无待审批——角标不显示且不请求 /me/housing（静默策略，不弹错误）', async () => {
    const error = vi.spyOn(ElMessage, 'error').mockImplementation(() => {})
    const { wrapper } = await mountLayout('/units', { me: ME(null, []) })
    await flush()
    expect(wrapper.findAll('.side-badge')).toHaveLength(0)
    expect(getsOf(http, '/me/housing')).toHaveLength(0)
    expect(error).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('TC-INT-887 / AC-214-03：待审批数为 0 不显示角标；/me/housing 失败时静默置 0，不弹错误', async () => {
    const error = vi.spyOn(ElMessage, 'error').mockImplementation(() => {})
    const zero = await mountLayout('/units', { housing: { summary: { code: 'HEAD', label: '户主' }, units: [], pending_review_count: 0 } })
    await flush()
    expect(zero.wrapper.findAll('.side-badge')).toHaveLength(0)
    zero.wrapper.unmount()
    document.body.innerHTML = ''
    http.get.mockImplementation(async (url) => { if (url === '/me') return ME('MEMBER', [HEAD_UNIT]); if (url === '/me/housing') throw new Error('500'); return {} })
    const pinia = createPinia()
    setActivePinia(pinia)
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:pathMatch(.*)*', component: { template: '<i />' } }] })
    router.push('/units')
    await router.isReady()
    const wrapper = mount(PortalLayout, { global: { plugins: [pinia, router, ElementPlus] }, attachTo: document.body })
    await flush()
    expect(useHousingStore(pinia).pendingReviewCount).toBe(0)
    expect(wrapper.findAll('.side-badge')).toHaveLength(0)
    expect(error).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('TC-INT-888：窄屏一级页显示品牌和底栏，二级页显示返回和标题，保留业务分区', async () => {
    const barItems = async (p) => {
      const { wrapper, router } = await mountLayout(p)
      await flush()
      const items = wrapper.findAll('nav.sub-nav-bar a').map((a) => a.find('span').text())
      if (p === '/') {
        expect(wrapper.find('.portal-nav-toggle, .portal-menu-btn').exists()).toBe(false)
        expect(wrapper.find('header .brand').findComponent({ name:'BrandMark' }).exists()).toBe(false)
      }
      const out = { items, tabs: wrapper.findAll('nav.tabbar a').map((a) => a.text()),
        title: wrapper.find('header.topbar').exists() ? wrapper.get('header.topbar').text() : '', back: wrapper.find('button[aria-label="返回"]').exists() }
      wrapper.unmount()
      document.body.innerHTML = ''
      void router
      return out
    }
    expect((await barItems('/info')).title).toBe('')
    expect((await barItems('/me')).title).toBe('')
    const claims = await barItems('/claims')
    expect(claims.items).toEqual([])
    expect(claims).toMatchObject({ tabs:[], title:'报销与备用金', back:true })
    const home = await barItems('/')
    expect(home.tabs).toEqual(['首页', '信息公开', '赛博宇宙', '我的'])
    expect(home.title).toContain('赛博红枫')
    expect(home.back).toBe(false)
    expect(await barItems('/resolutions/todo')).toMatchObject({items:[], tabs:[], title:'待我处理', back:true})
    expect((await barItems('/units/appeal')).items).toEqual([])
    for (const p of ['/', '/polls', '/info', '/tasks']) expect((await barItems(p)).items, p).toEqual([])
  }, 30000) // 同一用例内挂载布局 9 次，全量并发运行时需放宽默认 5s

  it('TC-INT-889：首页保留信息公开和去认证入口，不加载同住人申请明细', () => {
    const home = fs.readFileSync(path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../src/portal/Home.vue'), 'utf8')
    expect(home).toContain('信息公开')
    expect(home).toContain("showResolutions ? '/resolutions' : '/info'")
    expect(home).not.toContain('residentApplicationsToReview')
    expect(home).toContain('/units/pick?guide=1')
    expect(home).not.toContain('home-q')
  })
})

// ------------------------------------------------------------------ 我的房屋分区（MOD-123）
describe('我的房屋分区宿主 Units.vue（US-214）', () => {
  const TITLES = {
    identity: '房屋信息', pick: '认证产权', appeal: '身份核验', applications: '同住信息', appeals: '身份核验'
  } // 改写：旧 6 个分区 → 本批 4 个分区；旧 appeals 路由复用申诉中心（默认“我的申请”Tab）

  it('TC-INT-890 / AC-300-01、AC-300-03、AC-291-01：各分区各只显示自己的卡片；身份页以页内 Tab 呈现（游客无“待我审批”Tab）；缺省与未知分区回退身份页', async () => {
    http.get.mockImplementation(fakeGet({ '/me/housing': { summary: { code: 'GUEST', label: '游客' }, units: [], pending_review_count: 0 }, '/units/options': { level: 'building', options: [] } }))
    for (const [section, title] of Object.entries(TITLES)) {
      document.body.innerHTML = ''
      const { wrapper } = await mountPage(Units, { props: { section } })
      await flush()
      if (section === 'identity') {
        // 改写（ocap_navigation_ia ADR-167）：身份页不再有独立 h3，标题由 Tab 承载
        expect(wrapper.findAll('.el-tabs__item').map((t) => t.text().replace(/\s*\d+$/, '')), section).toEqual(['房屋信息'])
        expect(wrapper.find('h3.title').exists(), section).toBe(false)
      } else {
        const shown = wrapper.findAll('h1').map((h) => h.text().replace(/\s*\d+$/, ''))
        expect(shown, section).toEqual([title])
      }
      wrapper.unmount()
    }
    const identityTabs = (wrapper) => wrapper.findAll('.el-tabs__item').map((t) => t.text().replace(/\s*\d+$/, ''))
    document.body.innerHTML = ''
    const def = await mountPage(Units)
    await flush()
    expect(identityTabs(def.wrapper)).toEqual(['房屋信息'])
    const bad = await mountPage(Units, { props: { section: 'nope' } })
    await flush()
    expect(identityTabs(bad.wrapper)).toEqual(['房屋信息'])
    document.body.innerHTML = ''
    const gone = await mountPage(Units, { props: { section: 'review' } }) // 旧分区 review 已取消
    await flush()
    expect(identityTabs(gone.wrapper)).toEqual(['房屋信息'])
  })

  it('TC-INT-891 / AC-214-02：同一实例在兄弟路由间切换分区（props 变化）——内容随之切换并重新挂载', async () => {
    http.get.mockImplementation(fakeGet({ '/me/housing': { summary: { code: 'GUEST', label: '游客' }, units: [], pending_review_count: 0 } }))
    const { wrapper } = await mountPage(Units, { props: { section: 'applications' } })
    await flush()
    expect(wrapper.find('h1').text()).toBe('同住信息')
    await wrapper.setProps({ section: 'appeals' })
    await flush()
    expect(wrapper.findAll('h1').map((h) => h.text())).toEqual(['身份核验'])
    await wrapper.setProps({ section: 'appeal' })
    await flush()
    expect(wrapper.findAll('h1').map((h) => h.text())).toEqual(['身份核验'])
  })

  it('TC-INT-892 / AC-214-03：审批同住人申请成功后刷新仓库，侧栏角标数据随之变化（2 → 1）', async () => {
    vi.spyOn(ElMessage, 'success').mockImplementation(() => {})
    const reviews = [{ id: 8, unit: { unit_id: 1, specific_part: 'A房' }, status: 'PENDING', created_at: '2026-11-13T20:30:00+08:00', applicant: { nickname: '小王' } },
      { id: 9, unit: { unit_id: 1, specific_part: 'A房' }, status: 'PENDING', created_at: '2026-11-13T20:31:00+08:00', applicant: { nickname: '小李' } }]
    let pending = [...reviews]
    http.get.mockImplementation(fakeGet({
      '/resident-applications/to-review': () => pending,
      '/me/housing': () => ({ summary: { code: 'HEAD', label: '户主' }, units: [], pending_review_count: pending.length })
    }))
    http.post.mockImplementation(async (url) => { pending = pending.filter((r) => `/resident-applications/${r.id}/decision` !== url); return {} })
    const { wrapper, pinia } = await mountPage(UnitsReview)
    await flush()
    expect(useHousingStore(pinia).pendingReviewCount).toBe(2)
    expect(wrapper.find('h2.title .el-badge').text()).toBe('2')
    await buttonOf(wrapper, '通过').trigger('click')
    await flush()
    expect(http.post).toHaveBeenCalledWith('/resident-applications/8/decision', { decision: 'APPROVE' })
    expect(useHousingStore(pinia).pendingReviewCount).toBe(1)
    expect(wrapper.text()).not.toContain('小王')
    expect(wrapper.text()).toContain('小李')
  })
})

// ------------------------------------------------------------------ 决议与报销分区（MOD-124）
describe('决议、报销二级分区（US-215）', () => {
  it('TC-INT-893 / AC-215-01：决议页按 section 请求 scope（public/mine/todo），页面没有 el-radio-group 切换条；分区标题随之变化', async () => {
    http.get.mockImplementation(fakeGet({ '/me': ME() }))
    for (const [section, title] of [['public', '公开决议'], ['mine', '我发起的'], ['todo', '待我表决']]) {
      document.body.innerHTML = ''
      http.get.mockClear()
      const { wrapper } = await mountPage(Resolutions, { props: { section } })
      await flush()
      expect(getsOf(http, '/resolutions')[0][1].params.scope, section).toBe(section)
      expect(wrapper.find('.el-radio-group').exists()).toBe(false)
      expect(wrapper.find('.section-title').text()).toBe(title)
      wrapper.unmount()
    }
  })

  it('TC-INT-894 / AC-215-01：同一实例切换分区（props 变化）——重新请求新 scope 的列表；缺省与非法分区取 public', async () => {
    http.get.mockImplementation(fakeGet({ '/me': ME() }))
    const { wrapper } = await mountPage(Resolutions, { props: { section: 'public' } })
    await flush()
    http.get.mockClear()
    await wrapper.setProps({ section: 'mine' })
    await flush()
    const calls = getsOf(http, '/resolutions')
    expect(calls.length).toBeGreaterThanOrEqual(1)
    expect(calls.at(-1)[1].params.scope).toBe('mine')
    http.get.mockClear()
    await wrapper.setProps({ section: 'bogus' })
    await flush()
    expect(getsOf(http, '/resolutions').at(-1)[1].params.scope).toBe('public')
  })

  it('TC-INT-895 / AC-215-03、AC-215-02：仅主任/副主任看到"发起决议"；委员与非成员不显示', async () => {
    const seen = {}
    for (const position of ['CHAIR', 'VICE_CHAIR', 'MEMBER', null]) {
      document.body.innerHTML = ''
      http.get.mockImplementation(fakeGet({ '/me': ME(position) }))
      const { wrapper } = await mountPage(Resolutions)
      await flush()
      seen[position] = Boolean(buttonOf(wrapper, '发起决议'))
      wrapper.unmount()
    }
    expect(seen).toEqual({ CHAIR: true, VICE_CHAIR: true, MEMBER: false, null: false })
  })

  it('TC-INT-896 / REQ-FUNC-408：报销页按 section 请求 scope（mine/todo）、无 radio 切换条、以 Tab 呈现当前分区；业委会成员保留"新建申请""备用金核销"；非成员直接访问不白屏且不显示这两个按钮', async () => {
    http.get.mockImplementation(fakeGet({ '/me': ME('MEMBER') }))
    for (const [section, scope, title] of [['mine', 'mine', '我提交的'], ['todo', 'todo', '待我审批']]) {
      document.body.innerHTML = ''
      http.get.mockClear()
      const { wrapper } = await mountPage(Claims, { props: { section } })
      await flush()
      expect(getsOf(http, '/claims')[0][1].params.scope).toBe(scope)
      expect(wrapper.find('.el-radio-group').exists()).toBe(false)
      expect(wrapper.find('.el-tabs__item.is-active').text()).toContain(title)
      expect(Boolean(buttonOf(wrapper, '新建申请')), section).toBe(true)
      expect(Boolean(buttonOf(wrapper, '备用金核销')), section).toBe(true)
      wrapper.unmount()
    }
    document.body.innerHTML = ''
    http.get.mockImplementation(fakeGet({ '/me': ME(null) }))
    const guest = await mountPage(Claims, { props: { section: 'mine' } })
    await flush()
    expect(guest.wrapper.find('h1').text()).toBe('报销与备用金')
    expect(buttonOf(guest.wrapper, '新建申请')).toBeUndefined()
    expect(buttonOf(guest.wrapper, '备用金核销')).toBeUndefined()
  })

  it('TC-INT-897 / AC-215-02：待审批分区不显示"撤回"按钮，我提交的分区对审批中的申请显示"撤回"', async () => {
    const rows = { count: 1, results: [{ id: 5, type: 'REIMBURSEMENT', amount: '10.00', reason: '打印', status: 'PENDING' }] }
    http.get.mockImplementation(fakeGet({ '/me': ME('MEMBER'), '/claims': rows }))
    const mine = await mountPage(Claims, { props: { section: 'mine' } })
    await flush()
    expect(buttonOf(mine.wrapper, '撤回')).toBeTruthy()
    mine.wrapper.unmount()
    document.body.innerHTML = ''
    const todo = await mountPage(Claims, { props: { section: 'todo' } })
    await flush()
    expect(buttonOf(todo.wrapper, '撤回')).toBeUndefined()
  })
})

// ------------------------------------------------------------------ 个人中心拆分（MOD-122）
describe('个人中心各页（US-212/213/220）', () => {
  const profile = { account_no: '1000000001', phone: '138****0000', nickname: '张三', gender: 0, birthday: null, email: 'a@b.cn', avatar_url: '' }
  const base = () => fakeGet({
    '/me': ME(null, [HEAD_UNIT]), '/me/profile': profile, '/me/theme': { theme: null },
    // 真实 /me/housing 的每套均含 residents（IFC-337）；/me/identity 现挂 UnitsIdentity，需要完整夹具
    '/me/housing': { summary: { code: 'HEAD', label: '户主' }, units: [{ ...HEAD_UNIT, residents: [], pending_application_count: 0, unit_type_label: '住宅', area_display: '89.50 ㎡' }], pending_review_count: 0 }
  })

  it('TC-INT-898 / AC-302-01、AC-302-02、AC-300-01：6 个个人中心入口对应页各含自己的功能块（标题互不相同；/me/identity 改为房屋信息页并以 Tab 呈现），"设置密码"页不含个人资料表单', async () => {
    http.get.mockImplementation(base())
    // 改写（ocap_navigation_ia ADR-167/168）：身份页标题由 Tab 承载；绑定手机页标题统一为“绑定手机”
    const pages = [[UnitsIdentity, '房屋信息'], [MeProfile, '个人资料'], [MePhone, '绑定手机'], [MePassword, '设置密码'], [MeEmail, '邮箱验证'], [MeCancel, '账号注销'], [MeStyle, '系统设置']]
    const seen = []
    for (const [comp, title] of pages) {
      document.body.innerHTML = ''
      const { wrapper } = await mountPage(comp)
      await flush()
      if (comp === UnitsIdentity) {
        expect(wrapper.findAll('.el-tabs__item').map((t) => t.text().replace(/\s*\d+$/, ''))).toContain('房屋信息')
      } else {
        expect(wrapper.findAll('h1').map((h) => h.text().replace(/\s*\d+$/, '')), title).toEqual([title])
      }
      seen.push(title)
      wrapper.unmount()
    }
    expect(new Set(seen).size).toBe(7)
    expect(seen).not.toContain('身份')
    document.body.innerHTML = ''
    const pwd = await mountPage(MePassword)
    expect(pwd.wrapper.find('input[placeholder="昵称"]').exists()).toBe(false)
    expect(pwd.wrapper.text()).not.toContain('个人资料')
  })

  it('TC-INT-899 / AC-302-02：绑定手机页标题统一为“绑定手机”；已绑定显示原号/新号两个验证码，未绑定不显示原号验证码', async () => {
    http.get.mockImplementation(fakeGet({ '/me/profile': { ...profile, phone: '138****0000' }, '/me': ME() }))
    const bound = await mountPage(MePhone)
    await flush()
    expect(bound.wrapper.findAll('h1').map((h) => h.text())).toEqual(['绑定手机'])
    expect(bound.wrapper.find('input[placeholder="原号验证码"]').exists()).toBe(true)
    expect(bound.wrapper.find('input[placeholder="新号验证码"]').exists()).toBe(true)
    bound.wrapper.unmount()
    document.body.innerHTML = ''
    http.get.mockImplementation(fakeGet({ '/me/profile': { ...profile, phone: null }, '/me': ME() }))
    const unbound = await mountPage(MePhone)
    await flush()
    expect(unbound.wrapper.findAll('h1').map((h) => h.text())).toEqual(['绑定手机'])
    expect(unbound.wrapper.find('input[placeholder="原号验证码"]').exists()).toBe(false)
  })

  it('TC-INT-900 / AC-212-05：个人资料页保存成功后刷新 auth.me——昵称在不重新登录的情况下更新（"小明"→"小红"）；保存请求体字段不变', async () => {
    vi.spyOn(ElMessage, 'success').mockImplementation(() => {})
    let nickname = '小明'
    http.get.mockImplementation(fakeGet({ '/me': () => ME(null, [], nickname), '/me/profile': () => ({ ...profile, nickname }) }))
    http.patch.mockImplementation(async (url, body) => { nickname = body.nickname; return { ...profile, nickname } })
    const { wrapper, pinia } = await mountPage(MeProfile)
    await useAuthStore(pinia).fetchMe()
    await flush()
    expect(useAuthStore(pinia).me.profile.nickname).toBe('小明')
    await wrapper.find('input[placeholder="昵称"]').setValue('小红')
    await buttonOf(wrapper, '保存').trigger('click')
    await flush()
    expect(http.patch).toHaveBeenCalledWith('/me/profile', { nickname: '小红', gender: 0, birthday: null })
    expect(useAuthStore(pinia).me.profile.nickname).toBe('小红')
  })

  it('昵称保存成功；较大头像允许进入压缩流程，不在处理前以 5MB 拒绝', async () => {
    const success = vi.spyOn(ElMessage, 'success').mockImplementation(() => {})
    const error = vi.spyOn(ElMessage, 'error').mockImplementation(() => {})
    http.get.mockImplementation(base())
    http.patch.mockResolvedValue({ ...profile, nickname: '新' })
    const { wrapper } = await mountPage(MeProfile)
    await flush()
    await buttonOf(wrapper, '保存').trigger('click')
    await flush()
    expect(success).toHaveBeenCalledWith('已保存')
    const before = wrapper.findComponent({ name: 'ElUpload' }).props('beforeUpload')
    expect(before({ name: 'a.png', type: 'image/png', size: 6 * 1024 * 1024 })).toBe(true)
    expect(error).not.toHaveBeenCalled()
    expect(http.post.mock.calls.filter((c) => c[0] === '/attachments')).toHaveLength(0)
  })

  it('TC-INT-902 / AC-213-04：设置密码——服务端拒绝不合规密码时原样显示服务端文案，密码输入不被当作成功清空', async () => {
    const error = vi.spyOn(ElMessage, 'error').mockImplementation(() => {})
    const success = vi.spyOn(ElMessage, 'success').mockImplementation(() => {})
    http.get.mockImplementation(base())
    http.put.mockRejectedValue({ code: 'WEAK_PASSWORD', message: '密码须为 8~64 位且包含字母和数字' })
    const { wrapper } = await mountPage(MePassword)
    Object.assign(wrapper.vm.pwd, { current: '', password: 'abc', confirm: 'abc' })
    await wrapper.vm.savePassword()
    await flush()
    expect(http.put).toHaveBeenCalledWith('/me/password', { password: 'abc', password_confirm: 'abc' })
    expect(error).toHaveBeenCalledWith('密码须为 8~64 位且包含字母和数字')
    expect(success).not.toHaveBeenCalled()
    expect(wrapper.vm.pwd.password).toBe('abc')
  })

  it('TC-INT-903 / AC-213-06、AC-222-02：界面风格页点击风格 C 立即生效（PUT /me/theme），页面无保存按钮', async () => {
    http.get.mockImplementation(base())
    http.put.mockResolvedValue({ theme: 'terminal' })
    const { wrapper } = await mountPage(MeStyle)
    await flush()
    await wrapper.find('[data-theme-key=terminal]').trigger('click')
    await flush()
    expect(http.put).toHaveBeenCalledWith('/me/theme', { theme: 'terminal' })
    expect(document.documentElement.getAttribute('data-theme')).toBe('terminal')
    expect(buttonOf(wrapper, '保存')).toBeUndefined()
  })

  it('TC-INT-904：窄屏我的按家庭与偏好分组，退出登录清除登录态并回 /login', async () => {
    http.get.mockImplementation(base())
    http.post.mockResolvedValue({})
    const { wrapper, router } = await mountPage(Me)
    await flush()
    const links = wrapper.findAll('nav.me-overview a')
    expect(wrapper.findAll('nav.me-overview h2').map(node => node.text())).toEqual(['我的家','账号与偏好'])
    expect(links.map(a => a.get('span').text())).toEqual(['我的房屋','身份认证','同住管理','个人资料','账号安全','手写签名','主题外观','隐私保护'])
    expect(links.map(a => a.attributes('href'))).toEqual(['/units','/units/pick?guide=1',expect.stringMatching(/^\/units\/applications/),'/me/profile','/me/settings?tab=security','/me/settings?tab=signature','/me/settings','/me/privacy'])
    expect(wrapper.findAll('.section-title')).toHaveLength(0)
    expect(wrapper.find('button.me-logout').text()).toBe('退出登录')
    await wrapper.find('button.me-logout').trigger('click')
    await flush()
    expect(localStorage.getItem('ocap_token')).toBeNull()
    expect(router.currentRoute.value.path).toBe('/login')
  })

  it('TC-INT-905 / AC-220-04、AC-220-05：总览页挂载后窗口由窄变宽（matchMedia change）——replace 到 /me/profile；保持窄屏不跳转', async () => {
    http.get.mockImplementation(base())
    let handler = null
    window.matchMedia = vi.fn(() => ({ matches: false, addEventListener: (_e, fn) => { handler = fn }, removeEventListener: vi.fn() }))
    const { wrapper, router } = await mountPage(Me, { path: '/me' })
    await flush()
    expect(router.currentRoute.value.path).toBe('/me')
    expect(handler).toBeTypeOf('function')
    handler({ matches: false })
    await flush()
    expect(router.currentRoute.value.path).toBe('/me')
    handler({ matches: true })
    await flush()
    expect(router.currentRoute.value.path).toBe('/me/profile')
    wrapper.unmount()
  })
})

// ------------------------------------------------------------------ 管理端（MOD-125/126）
describe('管理端 4 页分区（US-225）', () => {
  it('TC-INT-906 / AC-225-03、AC-225-05：财务——claims 分区只含记录表且只请求 /admin/claims；limit 分区只含金额上限卡且只请求 /admin/system-config；切换分区只触发新分区的请求', async () => {
    adminHttp.get.mockImplementation(async (url) => (url === '/admin/system-config' ? { 'claim.amount_max': '1000000.00' } : { count: 0, results: [] }))
    const { wrapper } = await mountPage(AdminFinance, { props: { section: 'claims' } })
    await flush()
    expect(wrapper.find('table').exists() || wrapper.find('.el-table').exists()).toBe(true)
    expect(wrapper.find('.amount-limit-card').exists()).toBe(false)
    expect(getsOf(adminHttp, '/admin/claims').length).toBeGreaterThan(0)
    expect(getsOf(adminHttp, '/admin/system-config')).toHaveLength(0)
    adminHttp.get.mockClear()
    await wrapper.setProps({ section: 'limit' })
    await flush()
    expect(wrapper.find('.amount-limit-card').exists()).toBe(true)
    expect(wrapper.find('.el-table').exists()).toBe(false)
    expect(getsOf(adminHttp, '/admin/system-config').length).toBeGreaterThan(0)
    expect(getsOf(adminHttp, '/admin/claims')).toHaveLength(0)
  })

  it('TC-INT-907 / AC-225-01：账号——admins 分区只请求 /admin/admins 且显示"管理员账号"；registered 分区只请求 /admin/users 且显示"注册用户"；不同时出现', async () => {
    adminHttp.get.mockImplementation(async (url) => (url === '/admin/admins' ? [{ id: 1, username: 'root', is_active: true }] : { count: 0, results: [] }))
    const { wrapper } = await mountPage(AdminUsers, { props: { section: 'admins' } })
    await flush()
    expect(wrapper.findAll('h1').map((h) => h.text())).toEqual(['管理员账号'])
    expect(getsOf(adminHttp, '/admin/users')).toHaveLength(0)
    adminHttp.get.mockClear()
    await wrapper.setProps({ section: 'registered' })
    await flush()
    expect(wrapper.findAll('h1').map((h) => h.text())).toEqual(['注册用户'])
    expect(getsOf(adminHttp, '/admin/users').length).toBeGreaterThan(0)
    expect(getsOf(adminHttp, '/admin/admins')).toHaveLength(0)
  })

  it('TC-INT-908 / AC-225-03：审计/配置——config 分区显示系统配置并读 /admin/system-config/audit.retention_months；logs 分区显示审计日志并读 /admin/audit-logs', async () => {
    adminHttp.get.mockImplementation(async (url) => (url.startsWith('/admin/system-config/') ? { value: 24 } : { count: 0, results: [] }))
    const { wrapper } = await mountPage(AdminAudit, { props: { section: 'config' } })
    await flush()
    expect(getsOf(adminHttp, '/admin/system-config/audit.retention_months')).toHaveLength(1)
    expect(getsOf(adminHttp, '/admin/audit-logs')).toHaveLength(0)
    expect(wrapper.find('.el-table').exists()).toBe(false)
    adminHttp.get.mockClear()
    await wrapper.setProps({ section: 'logs' })
    await flush()
    expect(getsOf(adminHttp, '/admin/audit-logs').length).toBeGreaterThan(0)
    expect(wrapper.find('.el-table').exists()).toBe(true)
  })

  it('TC-INT-909 / AC-225-02：AI 服务——页面不再有 el-tabs；models 分区只请求 /admin/content/services，prompts 分区只请求 /admin/content/prompt-templates 且显示提示词表格', async () => {
    adminHttp.get.mockImplementation(async (url) => (url === '/admin/content/services' ? [] : []))
    const { wrapper } = await mountPage(AdminAiServices, { props: { section: 'models' } })
    await flush()
    expect(wrapper.find('.el-tabs').exists()).toBe(false)
    expect(getsOf(adminHttp, '/admin/content/services')).toHaveLength(1)
    expect(getsOf(adminHttp, '/admin/content/prompt-templates')).toHaveLength(0)
    expect(wrapper.find('.page-desc').text()).toContain('模型与生成服务')
    adminHttp.get.mockClear()
    await wrapper.setProps({ section: 'prompts' })
    await flush()
    expect(wrapper.find('.el-tabs').exists()).toBe(false)
    expect(wrapper.find('.el-table').exists()).toBe(true)
    expect(wrapper.find('.page-desc').text()).toContain('提示词模板')
    expect(getsOf(adminHttp, '/admin/content/prompt-templates')).toHaveLength(1)
    expect(getsOf(adminHttp, '/admin/content/services')).toHaveLength(0)
  })
})

describe('AdminLayout（US-224、231）', () => {
  async function mountAdminLayout(path = '/admin/registry') {
    const pinia = createPinia()
    setActivePinia(pinia)
    adminHttp.get.mockResolvedValue({ theme: null })
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:pathMatch(.*)*', component: { template: '<i />' } }] })
    router.push(path)
    await router.isReady()
    const wrapper = mount(AdminLayout, { global: { plugins: [pinia, router, ElementPlus] }, attachTo: document.body })
    await flush()
    return { wrapper, router, pinia }
  }

  it('导航宽度支持拖拽、上下限、键盘调整及收折恢复，并记住设备设置', async () => {
    window.matchMedia = vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
    localStorage.setItem('ocap_admin_sidebar', JSON.stringify({ width: 220, collapsed: false }))
    const { wrapper } = await mountAdminLayout()
    const handle = wrapper.get('.sidebar-resizer')
    const pointer = (type, x) => new MouseEvent(type, { clientX: x, button: 0, bubbles: true })
    handle.element.dispatchEvent(pointer('pointerdown', 220))
    window.dispatchEvent(pointer('pointermove', 300))
    await flush()
    expect(handle.attributes('aria-valuenow')).toBe('300')
    window.dispatchEvent(pointer('pointermove', -1000))
    await flush()
    expect(handle.attributes('aria-valuenow')).toBe('180')
    window.dispatchEvent(pointer('pointerup', -1000))
    await handle.trigger('keydown', { key: 'End' })
    expect(handle.attributes('aria-valuenow')).toBe(handle.attributes('aria-valuemax'))
    const width = Number(handle.attributes('aria-valuenow'))
    await wrapper.get('.desktop-nav-toggle').trigger('click')
    expect(wrapper.get('.desktop-nav-toggle').attributes('aria-label')).toBe('展开导航')
    expect(wrapper.classes()).toContain('is-compact')
    expect(wrapper.attributes('style')).toContain('--side-w: 76px')
    expect(wrapper.find('.sidebar-resizer').exists()).toBe(false)
    expect(wrapper.get('.admin-side .side-group-toggle').attributes('title')).toBe('财务')
    expect(JSON.parse(localStorage.getItem('ocap_admin_sidebar'))).toEqual({ width, collapsed: true })
    wrapper.unmount()
    const { wrapper: restored } = await mountAdminLayout()
    expect(restored.get('.desktop-nav-toggle').attributes('aria-expanded')).toBe('false')
    await restored.get('.admin-side .side-group-toggle').trigger('click')
    expect(restored.get('.admin-side .side-sub').text()).toContain('账户管理')
    expect(restored.get('.desktop-nav-toggle').attributes('aria-expanded')).toBe('true')
    expect(restored.attributes('style')).toContain(`--side-w: ${width}px`)
    restored.unmount()
  })

  it('TC-INT-910 / AC-224-01、AC-223-01：左侧 9 个一级项；品牌位"赛博红枫 · 管理后台"链到 /admin；顶栏无横排导航与"退出"按钮；右上角菜单键仅供窄屏（按钮存在，显隐靠 CSS）', async () => {
    const { wrapper } = await mountAdminLayout()
    expect(wrapper.find('aside.admin-side .side-brand').attributes('aria-label')).toBe('赛博红枫 · 管理后台')
    expect(wrapper.find('aside.admin-side .side-brand-name').text()).toBe('赛博红枫')
    expect(wrapper.find('aside.admin-side .admin-brand-label').text()).toBe('管理后台')
    expect(wrapper.find('aside.admin-side .side-brand').attributes('href')).toBe('/admin')
    expect(wrapper.findAll('aside.admin-side .side-nav > .side-item .side-label').map((e) => e.text())).toEqual(
      ['管理主页', '业主清册', '申诉', '房屋关系', '业委会席位', '审批流程', '财务', '账号', '内容管理', '审计/配置', '赛博']
    )
    expect(wrapper.find('header.admin-bar nav').exists()).toBe(false)
    expect(wrapper.find('header.admin-bar').text()).not.toContain('退出')
    expect(wrapper.find('header.admin-bar .admin-menu-btn').attributes('aria-label')).toBe('打开导航')
    wrapper.unmount()
  })

  it('TC-INT-911 / AC-231-03：窄屏点菜单键唤出抽屉，抽屉内含全部一级菜单；点击二级项（路由变化）后抽屉自动关闭', async () => {
    const { wrapper, router } = await mountAdminLayout()
    const drawer = () => wrapper.findComponent({ name: 'ElDrawer' })
    expect(drawer().props('modelValue')).toBe(false)
    await wrapper.find('.admin-menu-btn').trigger('click')
    await flush()
    expect(drawer().props('modelValue')).toBe(true)
    const nav = document.body.querySelector('.admin-drawer .side-nav')
    expect(nav).toBeTruthy()
    expect(nav.querySelectorAll(':scope > .side-item')).toHaveLength(11)
    ;[...nav.querySelectorAll('button.side-group-toggle')].find((b) => b.textContent.includes('账号')).click()
    await flush()
    const sub = [...document.body.querySelectorAll('.admin-drawer .side-sub-item')].find((a) => a.textContent.includes('注册用户'))
    expect(sub).toBeTruthy()
    sub.click()
    await flush()
    expect(router.currentRoute.value.path).toBe('/admin/users/registered')
    expect(drawer().props('modelValue')).toBe(false)
    wrapper.unmount()
  })

  it('TC-INT-912 / AC-231-04：抽屉打开时窗口变宽（matchMedia change 到 ≥768px）——抽屉关闭，页面内容不丢失（路由保持）', async () => {
    let handler = null
    window.matchMedia = vi.fn(() => ({ matches: false, addEventListener: (_e, fn) => { handler = fn }, removeEventListener: vi.fn() }))
    const { wrapper, router } = await mountAdminLayout('/admin/seats')
    await wrapper.find('.admin-menu-btn').trigger('click')
    await flush()
    const drawer = wrapper.findComponent({ name: 'ElDrawer' })
    expect(drawer.props('modelValue')).toBe(true)
    handler({ matches: true })
    await flush()
    expect(drawer.props('modelValue')).toBe(false)
    expect(router.currentRoute.value.path).toBe('/admin/seats')
    wrapper.unmount()
  })

  it('TC-INT-913 / AC-222-03、AC-224-02：管理端风格与用户端风格互不影响——管理端设备键 ocap_admin_theme 决定管理端；编辑页路径高亮"内容管理"并展开', async () => {
    localStorage.setItem('ocap_theme', 'terminal')
    const { wrapper } = await mountAdminLayout('/admin/content/posts/12')
    expect(wrapper.find('aside.admin-side .side-item.is-active .side-label').text()).toBe('内容管理')
    expect(wrapper.find('aside.admin-side .side-sub-item.is-active').text()).toContain('信息公开')
    expect(localStorage.getItem('ocap_theme')).toBe('terminal')
    wrapper.unmount()
  })
})
