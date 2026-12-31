import { readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus, { ElSelect } from 'element-plus'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)

import App from '@/App.vue'
import Home from '@/portal/Home.vue'
import HomeWeather from '@/portal/HomeWeather.vue'
import { welcomeDate } from '../../shared/home-weather.mjs'
import Reports from '@/portal/Reports.vue'
import Resolutions from '@/portal/Resolutions.vue'
import router from '@/router'
import { mountPage, routeTable } from './helpers.js'

const { http } = mocked
const units = [1, 2, 3, 4].map((unit_id) => ({
  unit_id, specific_part: unit_id + '栋1单元101号', role: 'HEAD', role_label: '户主', residents: []
}))
const applications = units.map((unit) => ({
  id: unit.unit_id, unit, status: 'PENDING', created_at: '2026-11-28T10:00:00+08:00',
  applicant: { id: unit.unit_id + 10, nickname: '申请人' + unit.unit_id }
}))
const accounts = [
  { id: 7, name: '公共收益', account_no: '000123', balance: '123.00', is_default: true, status: 'ENABLED' },
  { id: 8, name: '维修资金', account_no: '000456', balance: '456.00', status: 'ENABLED' }
]
const emptyPage = { count: 0, results: [] }
const result = (id) => ({ count: 1, results: [{ id, period_type: 'YEAR', year: 2000 + id }] })
const me = (ownedUnits = units) => ({
  profile: { id: 99, nickname: '住户' },
  identities: { is_guest: !ownedUnits.length, units: ownedUnits, labels: ownedUnits.length ? ['户主'] : ['游客'] }
})
const housing = (ownedUnits = units) => ({
  summary: { code: 'HEAD', label: '户主' }, units: ownedUnits, pending_review_count: 4
})

function installRoutes(overrides = {}) {
  http.get.mockImplementation(routeTable({
    '/me': me(),
    '/me/housing': housing(),
    '/me/theme': {},
    '/me/limits': {},
    '/ledger/accounts/summary': { accounts, total_balance: '579.00' },
    '/ledger/reports': ({ params }) => result(params.account_id),
    '/resident-applications/to-review': applications,
    '/resident-applications/mine': [],
    '/appeals/mine': [],
    '/resolutions': emptyPage,
    '/approval/flows': emptyPage,
    '/polls': emptyPage,
    '/info/posts': emptyPage,
    ...overrides
  }))
}

const wrappers = []
const track = (wrapper) => { wrappers.push(wrapper); return wrapper }
const reply = (current) => Promise.resolve(Response.json({ current }))
const summary = (wrapper) => wrapper.get('.home-weather-summary').text()
const calls = (path) => http.get.mock.calls.filter(([url]) => url === path)
const readPortal = (filename) => readFileSync(resolve(dirname(fileURLToPath(import.meta.url)), '../src/portal', filename), 'utf8')
const geography = Object.getOwnPropertyDescriptor(navigator, 'geolocation')

function setPosition(callback) {
  Object.defineProperty(navigator, 'geolocation', {
    configurable: true, value: callback && { getCurrentPosition: callback }
  })
}

beforeEach(() => {
  http.get.mockReset()
  localStorage.clear()
  localStorage.setItem('ocap_token', 'local-test-token')
})

afterEach(() => {
  for (const wrapper of wrappers.splice(0)) wrapper.unmount()
  vi.useRealTimers()
  vi.unstubAllGlobals()
  if (geography) Object.defineProperty(navigator, 'geolocation', geography)
  else delete navigator.geolocation
  localStorage.clear()
})

describe('unit', () => {
  it('TC-UNIT-4200 / AC-374-01 在跨年周标明当天，并请求成华区天气且不调用定位', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(2025, 0, 1, 12))
    const position = vi.fn()
    setPosition(position)
    const weather = vi.fn(() => reply({ temperature_2m: 19, weather_code: 2 }))
    vi.stubGlobal('fetch', weather)
    const wrapper = track(mount(HomeWeather))
    await flushPromises()
    expect(wrapper.get('[aria-current="date"]').attributes('datetime')).toBe('2025-01-01')
    expect(wrapper.get('.home-calendar-weekday').text()).toBe('星期三')
    expect(wrapper.get('.home-calendar-lunar').text()).toContain('腊月初二')
    expect(summary(wrapper)).toMatch(/成都市成华区.*19°C.*多云/)
    const [url, options] = weather.mock.calls[0]
    expect(url.origin + url.pathname).toBe('https://api.open-meteo.com/v1/forecast')
    expect(Object.fromEntries(url.searchParams)).toEqual({
      latitude: '30.6624', longitude: '104.0991', current: 'temperature_2m,weather_code'
    })
    expect(options).toMatchObject({ credentials: 'omit', referrerPolicy: 'no-referrer' })
    expect(position).not.toHaveBeenCalled()
  })

  it('旧浏览器不支持农历时只省略农历行，仍保留公历与星期', () => {
    const unsupported = vi.spyOn(Intl.DateTimeFormat.prototype, 'resolvedOptions').mockReturnValue({ calendar: 'gregory' })
    try {
      expect(welcomeDate(new Date('2026-12-01T12:00:00+08:00'))).toEqual({
        key: '2026-12-01', solar: '2026年12月1日', weekday: '星期二', lunar: ''
      })
    } finally { unsupported.mockRestore() }
  })

  it('中国时区跨日后更新公历与农历', async () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-01T15:59:50Z'))
    vi.stubGlobal('fetch', vi.fn(() => reply({ temperature_2m: 11.3, weather_code: 0 })))
    const wrapper = track(mount(HomeWeather))
    await flushPromises()
    expect(wrapper.get('.home-calendar-lunar').text()).toContain('十月廿三')
    await vi.advanceTimersByTimeAsync(30000)
    expect(wrapper.get('.home-calendar-date').attributes('datetime')).toBe('2026-12-02')
    expect(wrapper.get('.home-calendar-lunar').text()).toContain('十月廿四')
    expect(summary(wrapper)).toContain('11.3°C')
  })

  it('TC-UNIT-4201 / AC-374-02 只在用户操作后发送两位小数定位并显示对应数据', async () => {
    const position = vi.fn((accept) => accept({ coords: { latitude: 31.234567, longitude: 121.48765 } }))
    setPosition(position)
    const weather = vi.fn()
      .mockImplementationOnce(() => reply({ temperature_2m: 19, weather_code: 2 }))
      .mockImplementationOnce(() => reply({ temperature_2m: 8, weather_code: 97 }))
    vi.stubGlobal('fetch', weather)
    const wrapper = track(mount(HomeWeather))
    await flushPromises()
    expect(summary(wrapper)).toContain('成都市成华区')
    await wrapper.get('button').trigger('click')
    await flushPromises()
    expect(position).toHaveBeenCalledOnce()
    expect(position.mock.calls[0][2]).toMatchObject({ enableHighAccuracy: false, timeout: 5000 })
    expect(weather.mock.calls[1][0].searchParams.get('latitude')).toBe('31.23')
    expect(weather.mock.calls[1][0].searchParams.get('longitude')).toBe('121.49')
    expect(summary(wrapper)).toMatch(/当前位置.*8°C.*强雷雨/)
  })

  it.each([
    ['TC-UNIT-4202', '拒绝', (_accept, reject) => reject({ code: 1 })],
    ['TC-UNIT-4203', '无支持', undefined],
    ['TC-UNIT-4204', '超时', (_accept, reject) => reject({ code: 3 })],
    ['TC-UNIT-4205', '无效坐标', (accept) => accept({ coords: { latitude: 91, longitude: 120 } })]
  ])('%s / AC-374-03 定位%s时保留默认天气', async (_id, _label, position) => {
    setPosition(position)
    const weather = vi.fn(() => reply({ temperature_2m: 19, weather_code: 2 }))
    vi.stubGlobal('fetch', weather)
    const wrapper = track(mount(HomeWeather))
    await flushPromises()
    await wrapper.get('button').trigger('click')
    await flushPromises()
    expect(weather).toHaveBeenCalledOnce()
    expect(summary(wrapper)).toMatch(/成都市成华区.*19°C.*多云/)
    expect(wrapper.text()).toContain('已切回成华区')
    expect(wrapper.get('.home-calendar-date').exists()).toBe(true)
  })

  it('TC-UNIT-4206 / AC-374-03 无效温度保留日期并显示天气暂不可用', async () => {
    vi.stubGlobal('fetch', vi.fn(() => reply({ temperature_2m: '19', weather_code: 2 })))
    const wrapper = track(mount(HomeWeather))
    await flushPromises()
    expect(summary(wrapper)).toMatch(/成都市成华区.*天气暂不可用/)
    expect(wrapper.get('.home-calendar-weekday').text()).toMatch(/星期[一二三四五六日]/)
  })
})

describe('integration', () => {
  it('首页按分合计本月收支，最近三笔跨账户按日期和编号排序，两个年度视图复用一次请求', async () => {
    const entry = (id, day, summary) => ({
      id, occurred_on: '2026-03-' + day, summary, direction: 'EXPENSE', amount: '0.10'
    })
    installRoutes({
      '/ledger/accounts/summary': {
        as_of: '2026-03-19', total_balance: '579.00',
        accounts: [
          { ...accounts[0], month_income: '0.10', month_expense: '0.30',
            recent_entries: [entry(9, '17', '维护'), entry(5, '14', '清洁')] },
          { ...accounts[1], month_income: '0.20', month_expense: '0.00',
            recent_entries: [entry(3, '18', null), entry(8, '17', '绿化')] }
        ]
      },
      '/ledger/entries': { total_income: '1000.00', total_expense: '1250.00', expenses: [
        { type: 'ADVANCE', amount: '250.00' }, { type: '设施维修', amount: '1000.00' }
      ] }
    })
    const { wrapper, router: pageRouter } = await mountPage(Home)
    track(wrapper)
    const panel = wrapper.get('.home-accounts')
    expect(panel.text()).toContain('截至 2026-03-19')
    expect(panel.findAll('.cash b').map(b => b.text())).toEqual(['+0.30', '−0.30', '0.00'])
    expect(panel.findAll('.entry span').map(s => s.text())).toEqual(['维修资金', '维护', '绿化'])
    expect(panel.get('.entry').attributes('href')).toBe('/reports?account_id=8')
    expect(panel.findAll('.track a')).toHaveLength(2)
    await panel.get('.track a').trigger('mouseenter')
    expect(panel.get('.home-account-row.lit').text()).toContain('公共收益')
    expect(calls('/ledger/entries')).toHaveLength(0)
    await panel.get('.tabs button:last-child').trigger('click')
    await flushPromises()
    expect(panel.get('.category').text()).toContain('设施维修80%¥1,000.00')
    expect(panel.text()).toContain('备用金20%')
    expect(panel.get('.cash').text()).toContain('结余0.00')
    await panel.get('.period button:last-child').trigger('click')
    expect(panel.get('.cash').text()).toContain('结余−250.00')
    expect(calls('/ledger/entries')).toHaveLength(1)
    expect(calls('/ledger/entries')[0][1].params).toEqual({ dashboard: 1, year: 2026 })
    expect(pageRouter.currentRoute.value.path).toBe('/')
  })

  it('负余额不画占比，年度请求失败可单独重试，零支出不显示虚构分类', async () => {
    let attempts = 0
    installRoutes({
      '/ledger/accounts/summary': { as_of: '2026-01-02', total_balance: '455.00', accounts: [
        { ...accounts[0], balance: '-1.00', month_income: '0.00', month_expense: '0.00' },
        { ...accounts[1], month_income: '0.00', month_expense: '0.00' }
      ] },
      '/ledger/entries': () => {
        if (!attempts++) throw new Error('offline')
        return { total_income: '0.00', total_expense: '0.00', expenses: [] }
      }
    })
    const { wrapper } = await mountPage(Home)
    track(wrapper)
    const panel = wrapper.get('.home-accounts')
    expect(panel.find('.track').exists()).toBe(false)
    expect(panel.text()).toContain('暂无收支记录')
    await panel.get('.tabs button:last-child').trigger('click')
    await flushPromises()
    expect(panel.get('.total').text()).toBe('¥455.00')
    await panel.get('.activity .retry').trigger('click')
    await flushPromises()
    expect(panel.text()).toContain('本年暂无支出')
    expect(calls('/ledger/accounts/summary')).toHaveLength(1)
  })

  it('TC-INT-4200 / AC-376-01、AC-376-02、AC-377-01 首页账户以户名、账号及余额的顺序提供单行入口', async () => {
    const noNumber = { ...accounts[1], account_no: '' }
    installRoutes({ '/ledger/accounts/summary': { accounts: [accounts[0], noNumber], total_balance: '579.00' } })
    const { wrapper, router: pageRouter } = await mountPage(Home)
    track(wrapper)
    const [first, second] = wrapper.findAll('.home-account-row')
    expect(first.text()).toMatch(/公共收益.*000123.*123.00/)
    expect(second.text()).toMatch(/维修资金.*456.00/)
    expect(second.find('.home-account-number').exists()).toBe(false)
    expect(calls('/ledger/accounts/summary')[0][1].params).toEqual({ status: 'ENABLED', recent: 3, monthly: 1 })
    expect(first.get('.home-account-number').isVisible()).toBe(false)
    await wrapper.get('.home-accounts button[aria-expanded]').trigger('click')
    expect(first.get('.home-account-number').isVisible()).toBe(true)
    await second.get('.home-account-balance').trigger('click')
    await flushPromises()
    expect(pageRouter.currentRoute.value.fullPath).toBe('/reports?account_id=8')
  })

  it('TC-INT-4201 / AC-376-02、AC-378-02、AC-379-02 无产权视角不显示无权限的项目', async () => {
    installRoutes({ '/me': me([]), '/me/housing': housing([]) })
    const { wrapper } = await mountPage(Home)
    track(wrapper)
    expect(wrapper.find('.home-housing').exists()).toBe(false)
    expect(wrapper.find('.home-review').exists()).toBe(false)
    expect(wrapper.find('.home-account-row').exists()).toBe(false)
    expect(calls('/ledger/accounts/summary')[0][1].params).toEqual({ status: 'ENABLED', recent: 0 })
    expect(calls('/ledger/entries')).toHaveLength(0)
    expect(wrapper.text()).not.toContain('000123')
    expect(calls('/resident-applications/to-review')).toHaveLength(0)
  })

  it('TC-INT-4202 / AC-377-02 报表正常访问及非法、停用、重复参数时回到第一个有效默认账户', async () => {
    installRoutes({
      '/ledger/accounts/summary': {
        accounts: [...accounts, { id: 9, name: '停用账户', status: 'DISABLED' }], total_balance: '579.00'
      }
    })
    const { wrapper, router: pageRouter } = await mountPage(Reports, { path: '/reports' })
    track(wrapper)
    expect(wrapper.findAll('.account-card[aria-pressed="true"]')).toHaveLength(1)
    expect(wrapper.get('.account-card[aria-pressed="true"]').text()).toContain('公共收益')
    for (const query of ['9', '99', '7x', '8&account_id=7']) {
      await pageRouter.push('/reports?account_id=' + query)
      await flushPromises()
      expect(wrapper.get('.account-card[aria-pressed="true"]').text()).toContain('公共收益')
    }
    expect(calls('/ledger/reports').map(([, request]) => request.params.account_id)).toEqual([7])
  })

  it('TC-INT-4203 / AC-377-02 无可选账户只显示空态，不请求报表', async () => {
    installRoutes({ '/ledger/accounts/summary': { accounts: [], total_balance: '0.00' } })
    const { wrapper } = await mountPage(Reports, { path: '/reports?account_id=8' })
    track(wrapper)
    expect(wrapper.text()).toContain('暂无账户')
    expect(wrapper.text()).toContain('暂无已生成报表')
    expect(calls('/ledger/reports')).toHaveLength(0)
  })

  it('TC-INT-4204 / AC-377-01 快速更换账户后，迟到的上一账户报表不会覆盖当前列表', async () => {
    let completePrevious
    installRoutes({
      '/ledger/reports': ({ params }) => params.account_id === 7
        ? new Promise((resolve) => { completePrevious = resolve })
        : result(8)
    })
    const { wrapper, router: pageRouter } = await mountPage(Reports, { path: '/reports' })
    track(wrapper)
    await pageRouter.push('/reports?account_id=8')
    await flushPromises()
    expect(wrapper.text()).toContain('2008 年度')
    completePrevious(result(7))
    await flushPromises()
    expect(wrapper.text()).toContain('2008 年度')
    expect(wrapper.text()).not.toContain('2007 年度')
    expect(calls('/ledger/reports').map(([, request]) => request.params)).toEqual([
      { account_id: 7, page: 1, page_size: 20 }, { account_id: 8, page: 1, page_size: 20 }
    ])
  })
})

describe('e2e', () => {
  async function homeApp() {
    const pinia = createPinia()
    setActivePinia(pinia)
    await router.push('/')
    const wrapper = track(mount(App, { global: { plugins: [pinia, router, ElementPlus] }, attachTo: document.body }))
    await flushPromises()
    return wrapper
  }

  it('TC-E2E-4200 / AC-374-01、AC-375-01、AC-375-02、AC-376-01、AC-377-01 实际门户从首页账号及余额进入同一账户报表', async () => {
    installRoutes()
    const wrapper = await homeApp()
    expect(summary(wrapper)).toMatch(/成都市成华区.*19°C.*多云/)
    expect(wrapper.get('.home-calendar [aria-current="date"]').exists()).toBe(true)
    const style = readPortal('Home.vue')
    expect(style).toMatch(/\.home-action:is\(:hover,\s*:focus-visible\)[^{]*\{[^}]*background:\s*var\(--surface-tint/)
    for (const field of ['number', 'balance']) {
      await wrapper.get('.home-accounts button[aria-expanded]').trigger('click')
      const row = wrapper.findAll('a.home-account-row')[1]
      expect(row.text()).toMatch(/维修资金.*000456.*456.00/)
      row.element.focus()
      expect(document.activeElement).toBe(row.element)
      expect(row.attributes('href')).toBe('/reports?account_id=8')
      await row.get('.home-account-' + field).trigger('click')
      await vi.waitFor(() => expect(wrapper.get('.mobile-finance .account-pick').text()).toContain('维修资金'))
      expect(wrapper.get('.finance-banner').text()).toContain('456.00')
      expect(router.currentRoute.value.fullPath).toBe('/reports?account_id=8')
      expect(wrapper.text()).toContain('2008 年度')
      expect(wrapper.text()).not.toContain('2007 年度')
      await router.push('/')
      await flushPromises()
    }
    expect(calls('/ledger/reports').map(([, request]) => request.params.account_id)).toEqual([8, 8])
  })

  it('TC-E2E-4201 房屋显示前三套，点击顶部提醒后才加载同住人申请明细', async () => {
    installRoutes()
    const wrapper = await homeApp()
    const homes = wrapper.get('.home-housing')
    expect(wrapper.find('.home-review').exists()).toBe(false)
    expect(homes.get('h3').text()).toMatch(/共\s*4\s*套/)
    expect(homes.findAll('li')).toHaveLength(3)
    expect(homes.get('a').attributes('href')).toBe('/units')
    expect(wrapper.get('.home-property').text()).not.toContain('申请人')
    expect(calls('/resident-applications/to-review')).toHaveLength(0)
    expect(wrapper.get('.personal-links .side-badge').text()).toBe('4')
    const alert = wrapper.get('header .inbox-trigger')
    expect(alert.attributes('aria-label')).toContain('4 条')
    await alert.trigger('click')
    const group = wrapper.findAll('.inbox-group').find(b => b.text().includes('同住人确认'))
    await group.trigger('click')
    await vi.waitFor(() => expect(document.querySelector('.inbox-dialog a[href="/units?tab=review"]')).toBeTruthy())
    document.querySelector('.inbox-dialog a[href="/units?tab=review"]').click()
    await vi.waitFor(() => expect(wrapper.get('.mobile-units #review h2').text()).toContain('待我确认的同住人申请'), { timeout: 5000 })
    expect(router.currentRoute.value.fullPath).toBe('/units?tab=review')
    expect(calls('/resident-applications/to-review').length).toBeGreaterThan(0)
    expect(wrapper.text()).toContain('申请人4')
  })

  const resolutions = (scope, count = 110) => Array.from({ length: count }, (_, i) => ({
    id: i + 1, title: scope + '-' + (i + 1), status: 'PENDING', approval_mode: 'FIXED'
  }))
  function resolutionPage({ params: { scope, page, page_size: size } }, count) {
    const rows = resolutions(scope, count)
    return scope === 'todo' ? rows : { count: rows.length, results: rows.slice((page - 1) * size, page * size) }
  }
  const titles = (wrapper) => wrapper.findAll('.res-title').map((row) => row.text())
  const firstTitle = (wrapper) => titles(wrapper)[0]
  const sizeControl = (wrapper) => wrapper.get('.pager-size').findComponent(ElSelect)

  it.each([
    ['TC-E2E-4202', 'public', '/resolutions'],
    ['TC-E2E-4203', 'mine', '/resolutions/mine'],
    ['TC-E2E-4204', 'todo', '/resolutions/todo']
  ])('%s / AC-380-01、AC-381-01 %s 支持上一页、下一页、页码、50 和 100 条/页', async (_id, scope, path) => {
    // 桌面分页，手机端采用加载更多。
    vi.stubGlobal('matchMedia', query => ({ matches:query.includes('768px'), addEventListener() {}, removeEventListener() {} }))
    installRoutes({ '/resolutions': (arg) => resolutionPage(arg) })
    await router.push(path)
    const pinia = createPinia()
    setActivePinia(pinia)
    const wrapper = track(mount(App, { global: { plugins: [pinia, router, ElementPlus] }, attachTo: document.body }))
    await vi.waitFor(() => expect(firstTitle(wrapper)).toBe(scope + '-1'))
    expect(wrapper.get('.page > .pager-panel').text()).toContain('共 110 条')
    expect(titles(wrapper)).toEqual(resolutions(scope, 20).map(({ title }) => title))
    await wrapper.get('.btn-next').trigger('click')
    await flushPromises()
    expect(firstTitle(wrapper)).toBe(scope + '-21')
    expect(titles(wrapper)).toHaveLength(20)
    await wrapper.get('.btn-prev').trigger('click')
    await flushPromises()
    expect(firstTitle(wrapper)).toBe(scope + '-1')
    const pageThree = wrapper.findAll('.el-pager li').find((item) => item.text() === '3')
    await pageThree.trigger('click')
    await flushPromises()
    expect(firstTitle(wrapper)).toBe(scope + '-41')
    for (const size of [50, 100]) {
      sizeControl(wrapper).vm.$emit('change', size)
      await flushPromises()
      expect(titles(wrapper)).toEqual(resolutions(scope, size).map(({ title }) => title))
      expect(wrapper.get('.el-pager li.is-active').text()).toBe('1')
    }
    expect(calls('/resolutions').map(([, request]) => request.params)).toEqual(
      [[1, 20], [2, 20], [1, 20], [3, 20], [1, 50], [1, 100]]
        .map(([page, page_size]) => ({ scope, page, page_size }))
    )
  })

  it('TC-E2E-4205 / AC-380-02、AC-381-02 跨分区回第一页，空态保留分页面板和条数选择', async () => {
    installRoutes({
      '/resolutions': (arg) => resolutionPage(arg, { public: 110, mine: 2, todo: 0 }[arg.params.scope])
    })
    const { wrapper } = await mountPage(Resolutions, { path: '/resolutions' })
    track(wrapper)
    const last = wrapper.findAll('.el-pager li').find((item) => item.text() === '6')
    await last.trigger('click')
    await flushPromises()
    expect(firstTitle(wrapper)).toBe('public-101')
    await wrapper.setProps({ section: 'mine' })
    await flushPromises()
    expect(titles(wrapper)).toEqual(['mine-1', 'mine-2'])
    expect(wrapper.find('.btn-next').exists()).toBe(false)
    expect(wrapper.find('.btn-prev').exists()).toBe(false)
    await wrapper.setProps({ section: 'todo' })
    await flushPromises()
    expect(titles(wrapper)).toEqual([])
    const footer = wrapper.get('.page > .pager-panel')
    expect(footer.element.previousElementSibling.textContent).toContain('暂无议事记录')
    expect(footer.text()).toContain('共 0 条')
    expect(footer.get('.pager-size').exists()).toBe(true)
    expect(calls('/resolutions').slice(-2).map(([, request]) => request.params)).toEqual([
      { scope: 'mine', page: 1, page_size: 20 }, { scope: 'todo', page: 1, page_size: 20 }
    ])
  })
})
