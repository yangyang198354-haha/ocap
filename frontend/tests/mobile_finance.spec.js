import { beforeEach, afterEach, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage } from './helpers'
import MobileReports from '@/portal/MobileReports.vue'
import { accountApi, ledgerApi } from '@/shared/api'

vi.mock('@/shared/api', () => ({
  accountApi:{ summary:vi.fn() },
  ledgerApi:{ entries:vi.fn(), reports:vi.fn(), reportDetail:vi.fn(), dashboard:vi.fn() }
}))

const row = { id:5, direction:'INCOME', occurred_on:'2026-03-10', summary:'停车费', amount:'12.54' }
const a = { id:7, name:'基本账户', account_no:'123456789', balance:'18.00', month_income:'0.10',
  month_expense:'1.00', recent_entries:[row], is_default:true }
const b = { ...a, id:8, name:'专项账户', balance:'12.00', month_income:'0.20', recent_entries:[], is_default:false }
const report = { id:2, year:2025, period_type:'YEAR', total_income:'100', total_expense:'20', closing_balance:'80' }
let wrapper, router
async function open(query='') {
  const page = await mountPage(MobileReports, { path:'/reports'+query })
  wrapper = page.wrapper
  router = page.router
}
async function click(selector) {
  await wrapper.get(selector).trigger('click')
  await flushPromises()
}
beforeEach(() => {
  vi.resetAllMocks()
  accountApi.summary.mockResolvedValue({ as_of:'2026-03-20', total_balance:'30.00', accounts:[a,b] })
  ledgerApi.reports.mockResolvedValue({ count:1, results:[report] })
  ledgerApi.entries.mockResolvedValue({ count:1, net:'12.54', results:[row] })
  ledgerApi.reportDetail.mockResolvedValue({ ...report, detail:[row] })
})
afterEach(() => wrapper?.unmount())

it('默认合并启用账户，跨账户按分合计，报表不指定账户', async () => {
  await open()
  expect(accountApi.summary).toHaveBeenCalledWith({ status:'ENABLED', recent:3, monthly:1 })
  expect(wrapper.get('.funds').text()).toContain('¥30.00')
  expect(wrapper.get('.current').text()).toContain('¥0.30')
  expect(wrapper.text()).toContain('含历史账户')
  expect(ledgerApi.reports).toHaveBeenCalledWith({ page:1, page_size:20 })
  expect(wrapper.findAll('.account-row')).toHaveLength(2)
})

it('本月支出带入账户、月份和方向，清空后只保留账户', async () => {
  await open('?account_id=8')
  expect(wrapper.get('.funds').text()).toContain('¥12.00')
  await click('.current button:last-child')
  expect(ledgerApi.entries).toHaveBeenLastCalledWith({ account_id:8, month:'2026-03', direction:'EXPENSE', page:1, page_size:20 })
  await click('.filters .pair:last-child button')
  expect(ledgerApi.entries).toHaveBeenLastCalledWith({ account_id:8, page:1, page_size:20 })
  expect(wrapper.text()).toContain('净额 ¥12.54')
})

it('隐藏金额后账号、占比、趋势和报表金额均不可见，返回时保留年报筛选', async () => {
  await open('?account_id=7')
  await click('.finance-banner button')
  expect(wrapper.text()).not.toContain('123456789')
  expect(wrapper.find('.track,details').exists()).toBe(false)
  await click('nav button:last-child')
  await click('.periods button:last-child')
  expect(ledgerApi.reports).toHaveBeenLastCalledWith({ account_id:7, period_type:'YEAR', page:1, page_size:20 })
  await click('.report-row')
  expect(ledgerApi.reportDetail).toHaveBeenCalledWith('2',7)
  expect(wrapper.text()).not.toMatch(/¥|赛博解读/)
  expect(wrapper.get('.movement').text()).toContain('停车费')
  router.back()
  await flushPromises()
  expect(router.currentRoute.value.query.period).toBe('YEAR')
  expect(wrapper.text()).not.toContain('¥')
})

it('原账户不可用时说明原因，用户选择全部后仍可查看历史报表', async () => {
  accountApi.summary.mockResolvedValue({ accounts:[], total_balance:'0.00' })
  await open('?account_id=9')
  expect(wrapper.text()).toContain('原账户不可用')
  expect(ledgerApi.reports).not.toHaveBeenCalled()
  await click('.card button')
  expect(wrapper.text()).toContain('暂无启用账户')
  expect(wrapper.get('.report-row').text()).toContain('2025 年度')
})

it('切换方向后旧响应不能覆盖新结果，追加失败可重试同一页', async () => {
  let finish
  ledgerApi.entries.mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    .mockResolvedValueOnce({ count:2, results:[row] })
    .mockRejectedValueOnce(new Error('网络异常'))
    .mockResolvedValueOnce({ count:2, results:[{ ...row,id:8 }] })
  await open('?view=ledger')
  await click('.filters .segments button:nth-child(2)')
  finish({ count:0, results:[] })
  await flushPromises()
  expect(wrapper.get('.movement').text()).toContain('停车费')
  await click('.end button')
  expect(wrapper.get('.end').text()).toContain('重试')
  await click('.end button')
  expect(ledgerApi.entries.mock.calls[2]).toEqual(ledgerApi.entries.mock.calls[3])
  expect(wrapper.findAll('.movement')).toHaveLength(2)
})
