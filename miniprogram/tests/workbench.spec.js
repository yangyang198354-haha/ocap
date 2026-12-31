import { describe, expect, it } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { byText, mountPage, requests, respondWith } from './helpers.js'
import Claims from '../pages/claims/index.vue'
import Finance from '../pages/finance/index.vue'
import Reports from '../pages/reports/index.vue'
import { useThemeStore } from '../store/theme'

const routes = {
  'GET /ledger/categories': [{ direction:'EXPENSE', name:'公共设施维修' }, { direction:'INCOME', name:'公共收益' }],
  'GET /me': { profile: { id: 1 }, identities: { committee: { position: 'MEMBER' }, labels: [] } },
  'GET /approval/flows': { results: [{ id: 7, name: '委员审批' }] },
  'GET /ledger/accounts/summary': { accounts: [
    { id: 1, name: '基本账户', is_default: true }, { id: 2, name: '公共收益' }
  ] },
  'GET /system/limits': {}
}
const advance = { category:'公共设施维修', id: 10, account_id: 2, type: 'ADVANCE', status: 'APPROVED', amount: '1000.00', reason: '照明维修' }
const receipts = ['860.05', '139.95', '0.01'].map((amount, i) => ({
  id: 21 + i, account_id: 2, type: 'REIMBURSEMENT', status: 'APPROVED', amount, reason: '材料' + i
}))
async function claims() {
  respondWith({
    ...routes,
    'GET /claims': ({ type }) => ({ results: type === 'REIMBURSEMENT' ? [
      ...receipts, { ...receipts[0], id: 24, account_id: 1, reason: '跨账户票据' }
    ] : [advance] }),
    'POST /claims/settlements': { id: 99 }
  })
  return (await mountPage(Claims)).wrapper
}

describe('委员协作工作台', () => {
  it.each([
    ['wallet', Claims, {}],
    ['upload', Finance, {kind:'history'}],
    ['income', Finance, {}],
    ['bank', Reports, {}]
  ])('%s 卡片随主题切换，复用个人中心横幅', async (key, component, query) => {
    respondWith({
      ...routes,
      'GET /admin/income/sheets': {results:[]},
      'GET /admin/ledger/historical-expenses/batches': {results:[]},
      'GET /ledger/reports': {results:[]}
    })
    const page = key === 'wallet' ? await claims() : (await mountPage(component, {query})).wrapper
    const theme = useThemeStore()
    for (const name of ['neon', 'bento', 'terminal']) {
      theme.current = name
      await flushPromises()
      expect(page.get('.finance-scene').attributes('src')).toBe('/static/me/' + name + '.jpg')
      expect(page.get('.finance-art').attributes('src')).toBe('/static/dashboard/' + name + '-' + key + '.svg')
    }
  })

  it('首次打开显示列表，空白核销可直接取消，放弃填写后再次进入不保留勾选', async () => {
    const page = await claims()
    const enter = () => page.get('.wb-hero .wb-link').trigger('click')
    const cancel = () => byText(page, 'button', '取消').trigger('click')
    expect(page.find('textarea').exists()).toBe(false)
    expect(page.text()).toContain('我要报销')
    await enter()
    await cancel()
    expect(uni.showModal).not.toHaveBeenCalled()
    await enter()
    await page.get('checkbox-group').trigger('change', { detail: { value: ['21'] } })
    uni.showModal.mockImplementationOnce(({ success }) => success({ confirm: true }))
    await cancel()
    expect(page.find('checkbox-group').exists()).toBe(false)
    await enter()
    expect(page.text()).toContain('已选 0 笔')
    expect(requests().some(r => r.method === 'POST')).toBe(false)
  })

  it('只选同账户报销单，逐分计算退回、平账和补付，提交原预借账户', async () => {
    const page = await claims()
    await page.get('.wb-hero .wb-link').trigger('click')
    expect(page.text()).not.toContain('跨账户票据')
    const select = value => page.get('checkbox-group').trigger('change', { detail: { value } })
    await select(['21'])
    expect(page.text()).toContain('应退回 ¥139.95')
    await select(['21', '22'])
    expect(page.text()).toContain('已平账')
    await select(['21', '22', '23'])
    expect(page.text()).toContain('应补付 ¥0.01')
    await page.get('textarea').setValue('实际支出')
    await byText(page, 'button', '提交核销审批').trigger('click')
    await flushPromises()
    expect(requests().filter(r => r.method === 'POST')).toMatchObject([{
      path: '/claims/settlements', data: { category:'公共设施维修', account_id: 2, advance_id: 10, reimbursement_ids: [21, 22, 23] }
    }])
  })

  it('生成收入草稿后提交失败，重试只提交已有草稿', async () => {
    const base = '/admin/income/sheets'
    const table = {
      ...routes, ['GET ' + base]: { results: [] },
      ['POST ' + base]: { id: 27, title: '停车费', status: 'DRAFT', submitted_by: 1, records: [] }
    }
    respondWith(table)
    const { wrapper } = await mountPage(Finance)
    await byText(wrapper, 'button', '新增收入').trigger('click')
    await wrapper.get('.wb-money').setValue('15.00')
    await wrapper.get('.category-field .wb-field').trigger('click')
    await wrapper.get('.category-option').trigger('click')
    const submit = async () => {
      await byText(wrapper, 'button', '提交审批').trigger('click')
      await flushPromises()
    }
    await submit()
    expect(wrapper.vm.screen).toBe('detail')
    expect(wrapper.text()).toContain('草稿')
    respondWith({ ...table, ['POST ' + base + '/27/submit']: { id: 27, status: 'PENDING' } })
    await submit()
    expect(wrapper.vm.screen).toBe('list')
    expect(requests().filter(r => r.method === 'POST').map(r => r.path)).toEqual([
      base, base + '/27/submit', base + '/27/submit'
    ])
  })

  it('收入预检没有有效记录时禁用保存，能退回选择文件', async () => {
    respondWith({ ...routes, 'GET /admin/income/sheets': { results: [] } })
    const { wrapper } = await mountPage(Finance)
    await byText(wrapper, 'button', '批量导入').trigger('click')
    wrapper.vm.file = { path: '/tmp/a', name: '收入.csv' }
    uni.uploadFile.mockImplementationOnce(({ success }) => success({
      statusCode: 200, data: { preview_id: 'key', valid_count: 0, duplicate_count: 1, error_count: 0,
        errors: [{ row: 2, detail: '重复记录' }], records: [] }
    }))
    await byText(wrapper, 'button', '开始预检').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('第 2 行 · 重复记录')
    expect(byText(wrapper, 'button', '保存为草稿').element.disabled).toBe(true)
    await byText(wrapper, 'button', '上一步').trigger('click')
    expect(wrapper.text()).toContain('收入.csv')
    expect(uni.uploadFile).toHaveBeenCalledTimes(1)
  })

  it.each([true, false])('已入账收入作废权限随列表传入详情，can_void=%s', async allowed => {
    const row = { id: 8, title: '车位租金', status: 'EFFECTIVE', total_amount: '210.00' }
    respondWith({
      ...routes,
      'GET /admin/income/sheets': { results: [{ ...row, can_void: allowed }] },
      'GET /admin/income/sheets/8': { ...row, records: [] }
    })
    const { wrapper } = await mountPage(Finance)
    await byText(wrapper, '.wb-card', row.title).trigger('click')
    await flushPromises()
    expect(wrapper.vm.screen).toBe('detail')
    expect(wrapper.vm.operation).toBe(allowed ? '作废' : '')
    expect(Boolean(byText(wrapper, 'button', '更多'))).toBe(allowed)
  })
})
