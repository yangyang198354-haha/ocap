// 财务报表 / 主页账户卡片 / 管理端账户管理界面测试（GROUP_D，PHASE_08/09 客户端侧）
// 溯源：US-322（AC-401-01/04/05）、US-323（AC-402-01/02）、US-329（AC-408-01）、US-330（AC-409-01/03）、US-325（AC-404-04）
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)

import { mountPage, routeTable } from './helpers.js'
import Reports from '@/portal/Reports.vue'
import Home from '@/portal/Home.vue'
import AdminAccounts from '@/admin/AdminAccounts.vue'
import { writeAccountCount } from '@/shared/accountCountCache'

const { http, adminHttp } = mocked

const ME = {
  profile: { id: 1, nickname: '张三', phone: '138****0000' },
  identities: {
    is_guest: false, units: [], committee: { position: 'MEMBER', term_end: '2027-01-01' },
    labels: ['业委会委员'], summary: { code: 'COMMITTEE', label: '业委会委员' }
  }
}

const ACCOUNT = {
  id: 1, name: '第四届业主委员会基本账户', account_no: '', status: 'ENABLED', is_default: true,
  balance: '100.00',
  recent_entries: [{ id: 9, occurred_on: '2025-02-01', direction: 'INCOME', amount: '100.00', entry_type: 'INCOME', summary: '小区公共收益' },
    { id: 10, occurred_on: '2025-02-02', direction: 'EXPENSE', amount: '20.00', entry_type: '维修', summary: '电梯维修' }]
}
const SUMMARY = { total_balance: '100.00', accounts: [ACCOUNT] }
const REPORTS = {
  count: 2,
  results: [
    { id: 1, period_type: 'QUARTER', year: 2025, quarter: 1, total_income: '100.00', total_expense: '0.00', balance: '100.00', opening_balance: '0.00', closing_balance: '100.00', legacy: false, stale: false },
    { id: 2, period_type: 'YEAR', year: 2025, quarter: null, total_income: '100.00', total_expense: '0.00', balance: '100.00', opening_balance: '0.00', closing_balance: '100.00', legacy: false, stale: false }
  ]
}
const DETAIL = {
  id: 1, period_type: 'QUARTER', year: 2025, quarter: 1, total_income: '100.00', total_expense: '0.00',
  balance: '100.00', opening_balance: '0.00', closing_balance: '100.00', legacy: false, stale: false,
  detail: [{ occurred_on: '2025-02-01', direction: 'INCOME', entry_type: '停车费', amount: '100.00', summary: '小区公共收益' },
    { occurred_on: '2025-02-02', direction: 'EXPENSE', entry_type: '维修', amount: '20.00', summary: '电梯维修' }]
}

const buttonByText = (root, text) => [...root.querySelectorAll('button')].find((b) => b.textContent.includes(text))

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  localStorage.setItem('ocap_token', 'tok')
  localStorage.setItem('ocap_admin_token', 'atok')
  document.body.innerHTML = ''
})

function reportsRoutes(extra = {}) {
  return routeTable({
    '/me': ME,
    '/ledger/accounts/summary': SUMMARY,
    '/ledger/reports': REPORTS,
    '/ledger/reports/1': DETAIL,
    ...extra
  })
}

describe('财务报表页', () => {
  it('账户概览排在年度指标与图表之间，展开流水不改变账户，筛选年份与账户联动', async () => {
    const year = new Date().getFullYear() - 1
    const other = { ...ACCOUNT, id: 2, name: '专项账户', balance: '300.00', is_default: false,
      recent_entries: Array.from({ length: 10 }, (_, id) => ({ ...ACCOUNT.recent_entries[0], id })) }
    http.get.mockImplementation(reportsRoutes({
      '/ledger/accounts/summary': { total_balance: '400.00', accounts: [ACCOUNT, other] },
      '/ledger/entries': { ...DETAIL, expenses: [], months: [{ month: 1, income: '100.00', expense: '0.00', closing_balance: '100.00' }] }
    }))
    const { wrapper, router } = await mountPage(Reports, { path: '/reports' })
    await flushPromises()
    expect(wrapper.find('.fund-numbers + .reports-accounts + .fund-charts').exists()).toBe(true)
    expect(wrapper.find('.reports-total').exists()).toBe(false)
    const panel = wrapper.findAll('.account-panel')[1]
    expect(panel.get('.share').text()).toContain('75%')
    expect(panel.findAll('.account-entry')).toHaveLength(3)
    await panel.get('.toggle-entries').trigger('click')
    expect(panel.findAll('.account-entry')).toHaveLength(10)
    expect(router.currentRoute.value.fullPath).toBe('/reports')
    await panel.get('.toggle-entries').trigger('click')
    expect(panel.findAll('.account-entry')).toHaveLength(3)
    await wrapper.get('select[aria-label="看板年份"]').setValue(String(year))
    await panel.get('.account-card').trigger('click')
    await flushPromises()
    expect(wrapper.get('.fund-numbers').text()).toContain('年末余额')
    expect(wrapper.get('.fund-numbers').text()).toContain('专项账户')
    expect(wrapper.get('.reports-accounts-head').text()).toContain('当前总余额 ¥400.00')
    expect(http.get).toHaveBeenCalledWith('/ledger/entries', { params: { dashboard: 1, account_id: 2, year } })
    await buttonByText(wrapper.get('.reports-accounts-head').element, '全部账户').click()
    await flushPromises()
    expect(router.currentRoute.value.query.account_id).toBe('all')
    expect(wrapper.find('.book-tools').exists()).toBe(true)
    await wrapper.get('select[aria-label="看板年份"]').setValue(String(year + 1))
    expect(wrapper.get('.reports-accounts-head').text()).not.toContain('当前总余额')
    wrapper.unmount()
  })

  it.each([['0.00', '0.00'], ['50.00', '-50.00']])('总余额 %s 或存在负数时不显示误导性占比', async (total, balance) => {
    http.get.mockImplementation(reportsRoutes({
      '/ledger/accounts/summary': { total_balance: total, accounts: [
        { ...ACCOUNT, balance }, { ...ACCOUNT, id: 2, balance: total === '0.00' ? '0.00' : '100.00' }
      ] }
    }))
    const { wrapper } = await mountPage(Reports, { path: '/reports' })
    expect(wrapper.find('.account-card .meter').exists()).toBe(false)
    expect(wrapper.get('.account-balance').text()).toContain(balance)
    wrapper.unmount()
  })

  it('全部启用账户按季度汇总，切换后不会显示单个账户的正式报表', async () => {
    const summary = { accounts:[ACCOUNT, {...ACCOUNT, id:2, is_default:false, name:'其他账户'}] }
    http.get.mockImplementation(reportsRoutes({
      '/ledger/accounts/summary': summary,
      '/ledger/entries': { ...DETAIL, expenses:[], months:[
        {month:1, income:'32.01', expense:'0.00', closing_balance:'32.01'},
        {month:2, income:'20.02', expense:'1.00', closing_balance:'51.03'}
      ] }
    }))
    const { wrapper } = await mountPage(Reports, { path:'/reports' })
    await flushPromises()
    await wrapper.get('select[aria-label="选择账户"]').setValue('all')
    await flushPromises()
    expect(wrapper.find('.reports-item-link').exists()).toBe(false)
    expect(wrapper.get('.book-tools').text()).toContain('52.03')
    expect(wrapper.get('.book-tools').text()).toContain('51.03')
    wrapper.unmount()
  })

  it('点击月份直接打开所选账户的季度明细，可以筛选并隐藏所有金额', async () => {
    const year = new Date().getFullYear()
    const dashboard = { ...DETAIL, year, expenses: [], months: [
      { month: 2, income: '100.00', expense: '20.00', closing_balance: '80.00' }
    ] }
    http.get.mockImplementation(reportsRoutes({ '/ledger/entries': dashboard }))
    const { wrapper } = await mountPage(Reports, { path: '/reports' })
    await flushPromises()
    await wrapper.get('.fund-plot button').trigger('click')
    await flushPromises()
    expect(http.get).toHaveBeenCalledWith('/ledger/entries', {params:{year, account_id:1, dashboard:1, quarter:1, detail:1}})
    const dialog = document.querySelector('.report-dialog')
    expect(dialog.querySelectorAll('.book-entry')).toHaveLength(2)
    expect(dialog.querySelector('.book-entry').textContent).toContain('电梯维修')
    expect(dialog.textContent).toContain('净额 80.00')
    buttonByText(dialog, '支出').click()
    await flushPromises()
    expect(dialog.querySelectorAll('.book-entry')).toHaveLength(1)
    buttonByText(dialog, '隐藏金额').click()
    await flushPromises()
    expect(dialog.textContent).not.toMatch(/20\.00|100\.00/)
    expect(dialog.textContent).toContain('••••••')
    wrapper.unmount()
  })

  it('按缓存数量显示骨架，接口返回后填入账户，刷新期间重新显示骨架', async () => {
    writeAccountCount(3)
    let resolveSummary
    http.get.mockImplementation(reportsRoutes({
      '/ledger/accounts/summary': () => new Promise(resolve => { resolveSummary = resolve })
    }))
    const { wrapper } = await mountPage(Reports, { path: '/reports' })
    expect(wrapper.findAll('.account-skeleton')).toHaveLength(3)
    expect(wrapper.find('.reports-accounts').attributes('aria-busy')).toBe('true')
    expect(wrapper.text()).not.toContain('暂无账户')
    expect(wrapper.find('.reports-total').exists()).toBe(false)
    resolveSummary(SUMMARY)
    await flushPromises()
    expect(wrapper.findAll('.account-skeleton')).toHaveLength(0)
    expect(wrapper.findAll('.account-card')).toHaveLength(1)
    await wrapper.find('.reports-refresh').trigger('click')
    expect(wrapper.findAll('.account-skeleton')).toHaveLength(1)
    resolveSummary({ accounts: [], total_balance: '0.00' })
    await flushPromises()
    expect(wrapper.find('.reports-accounts').attributes('aria-busy')).toBe('false')
    expect(wrapper.find('.reports-accounts').text()).toContain('暂无账户')
    wrapper.unmount()
  })

  it('账户接口失败后结束骨架并允许重试', async () => {
    http.get.mockImplementation(reportsRoutes({
      '/ledger/accounts/summary': () => Promise.reject(new Error('offline'))
    }))
    const { wrapper } = await mountPage(Reports, { path: '/reports' })
    expect(wrapper.find('.account-skeleton').exists()).toBe(false)
    expect(wrapper.find('.account-error').text()).toContain('重试')
    http.get.mockImplementation(reportsRoutes())
    await wrapper.find('.account-error button').trigger('click')
    await flushPromises()
    expect(wrapper.find('.account-error').exists()).toBe(false)
    expect(wrapper.findAll('.account-card')).toHaveLength(1)
    wrapper.unmount()
  })

  it('TC-WEB-1401 / AC-409-01、AC-409-03：展示账户余额合计、账户卡片与最近流水', async () => {
    http.get.mockImplementation(reportsRoutes())
    const { wrapper } = await mountPage(Reports, { path: '/reports' })
    await flushPromises()
    const text = wrapper.text()
    expect(text).toContain('财务报表')
    expect(text).toContain('第四届业主委员会基本账户')
    expect(text).toContain('¥100.00')
    expect(text).toContain('2025 年第 1 季度')
    expect(text).toContain('期末结余 ¥100.00')
    expect(wrapper.findAll('.account-entry-summary').map(row => row.text())).toEqual([
      expect.stringContaining('小区公共收益'), expect.stringContaining('电梯维修')
    ])
  })

  it('TC-WEB-1402 / AC-401-01、AC-401-04：切换“仅年报”后按 period_type 重新请求', async () => {
    http.get.mockImplementation(reportsRoutes())
    const { wrapper } = await mountPage(Reports, { path: '/reports' })
    await flushPromises()
    const yearBtn = wrapper.findAll('button').find((b) => b.text() === '仅年报')
    await yearBtn.trigger('click')
    await flushPromises()
    const calls = http.get.mock.calls.filter(([url]) => url === '/ledger/reports')
    expect(calls[calls.length - 1][1]).toEqual({ params: expect.objectContaining({ period_type: 'YEAR' }) })
  })

  it('TC-WEB-1403 / AC-402-01、AC-402-02：点击报表后浮层展示期初期末，关闭不离开列表', async () => {
    http.get.mockImplementation(reportsRoutes())
    const { wrapper } = await mountPage(Reports, { path: '/reports' })
    await flushPromises()
    const link = wrapper.findAll('button').find((b) => b.text().includes('2025 年第 1 季度'))
    await link.trigger('click')
    await flushPromises()
    expect(http.get).toHaveBeenCalledWith('/ledger/reports/1', { params: { account_id: 1 } })
    expect(document.body.textContent).toContain('期初结余')
    expect(document.body.textContent).toContain('期末结余')
    expect(document.body.textContent).toContain('2025 年第 1 季度报表')
    expect(document.body.querySelector('.report-detail-table').textContent).toContain('小区公共收益')
    expect(document.body.querySelector('.report-detail-table').textContent).toContain('电梯维修')
    expect(document.body.querySelector('.report-detail-mobile').textContent).toContain('电梯维修')
    const closeBtn = buttonByText(document.body, '关闭')
    closeBtn.click()
    await flushPromises()
    expect(wrapper.text()).toContain('2025 年第 1 季度')
  })
})

describe('主页账户卡片', () => {
  it('TC-WEB-1404 / AC-408-01、AC-408-03：展示启用账户合计与各账户余额，点击进入财务报表', async () => {
    http.get.mockImplementation(routeTable({
      '/me': ME,
      '/resolutions': { results: [] },
      '/approval/tasks': { count: 0, results: [] },
      '/polls': { results: [] },
      '/ledger/accounts/summary': SUMMARY
    }))
    const { wrapper, router } = await mountPage(Home, { path: '/' })
    await flushPromises()
    expect(wrapper.text()).toContain('财务公开')
    expect(wrapper.text()).toContain('¥100.00')
    expect(wrapper.text()).toContain('第四届业主委员会基本账户')
    const card = wrapper.find('.home-accounts')
    await card.trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/reports')
  })
})

describe('管理端账户管理', () => {
  it('TC-WEB-1405 / AC-404-04：新建账户表单必填校验，不发起请求', async () => {
    adminHttp.get.mockImplementation(routeTable({
      '/admin/ledger/accounts': {
        count: 1, page: 1, page_size: 20,
        results: [{ id: 1, name: '第四届业主委员会基本账户', account_no: '', status: 'ENABLED', is_default: true, balance: '0.00' }]
      }
    }))
    const { wrapper } = await mountPage(AdminAccounts, { path: '/admin/finance/accounts' })
    await flushPromises()
    expect(wrapper.text()).toContain('第四届业主委员会基本账户')
    await buttonByText(wrapper.element, '新建账户').click()
    await flushPromises()
    expect(document.body.textContent).toContain('账户名称')
    await buttonByText(document.body, '保存').click()
    await flushPromises()
    expect(document.body.textContent).toContain('请填写账户名称')
    expect(adminHttp.post).not.toHaveBeenCalled()
  })
})
