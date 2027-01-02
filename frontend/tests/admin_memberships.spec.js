import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, routeTable } from './helpers'
import AdminMemberships from '@/admin/AdminMemberships.vue'

const mocked = await vi.hoisted(async () => (await import('./http.mock.js')).createHttpMock())
vi.mock('@/shared/http', () => mocked)
const { adminHttp } = mocked
const base = '/admin/memberships'
const head = {
  id: 1, unit_id: 7, specific_part: '2栋1单元801号', role: 'HEAD', source: 'REGISTRY',
  user: { id: 4, nickname: '小周', phone: '13800006001' }, real_name: '周明', certified_at: '2026-11-13T01:02:03Z'
}
const resident = { ...head, id: 2, user: { id: 5, nickname: '青禾', phone: '13800006002' },
  real_name: null, role: 'RESIDENT', source: 'APPLICATION' }
const role_counts = { all: 2, HEAD: 1, OWNER: 0, RESIDENT: 1 }
const list = { count: 2, results: [head, resident], role_counts, totals: { users: 2, units: 1, relations: 2 } }
const group = { ...list, count: 1, results: [{ unit_id: 7, members: [head, resident], total: 2 }] }
let wrapper
const requests = () => adminHttp.get.mock.calls.filter(([url]) => url === base).map(([, config]) => config.params)
const settle = async () => { await flushPromises(); await flushPromises() }
async function mount(handler, preview) {
  adminHttp.get.mockImplementation(routeTable({
    '/admin/registry/unit-options': { options: [] },
    [base]: ({ params }) => handler(params),
    [base + '/revoke']: preview
  }))
  wrapper = (await mountPage(AdminMemberships)).wrapper
  await settle()
}
beforeAll(() => {
  if (!global.ResizeObserver) global.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} }
})
beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
})
afterEach(() => {
  wrapper?.unmount()
  document.body.innerHTML = ''
})

describe('房屋关系管理', () => {
  it('按房屋分页保留筛选，查看全户时独立查询，并可从成员继续查关联房屋', async () => {
    await mount(params => {
      if (params.group_by !== 'unit') return list
      return { ...group, results: [{ unit_id: 7, members: [{ ...resident, same_unit_match: true }], total: 2 }] }
    })
    expect(wrapper.text()).toContain('清册认证')
    await wrapper.find('.quick input').setValue('周明')
    await wrapper.findAll('.quality button')[3].trigger('click')
    await wrapper.findAll('.modes button')[1].trigger('click')
    await settle()
    expect(requests().at(-1)).toEqual({ page: 1, page_size: 20, q: '周明', role: 'RESIDENT', group_by: 'unit' })
    expect(wrapper.text()).toContain('匹配 1 / 2 人')
    expect(wrapper.text()).toContain('同房匹配')
    expect(wrapper.text()).toContain('13800006002')
    await wrapper.find('.house-title').trigger('click')
    await settle()
    expect(requests().at(-1)).toEqual({ unit_id: 7, page: 1, page_size: 20 })
    expect(document.querySelectorAll('.related')).toHaveLength(2)
    document.querySelector('.related').click()
    await settle()
    document.querySelector('.field button').click()
    await settle()
    expect(requests().at(-1)).toEqual({ user_id: 4, page: 1, page_size: 20 })
    document.querySelector('.membership-drawer .footer button').click()
    await settle()
    expect(wrapper.find('.quick input').element.value).toBe('周明')
    expect(wrapper.find('.quality button[aria-pressed=true]').text()).toContain('同住人')
    wrapper.unmount()
    await mount(() => group)
    expect(requests().at(-1)).toEqual({ group_by: 'unit', page: 1, page_size: 20 })
  })

  it('预览时发现身份变更，不允许提交旧关系', async () => {
    await mount(() => list, { expected: { membership_id: 1, role: 'OWNER' } })
    await wrapper.find('.edit').trigger('click')
    await settle()
    document.querySelector('.revoke').click()
    await settle()
    expect(adminHttp.get).toHaveBeenCalledWith(base + '/revoke', { params: { membership_id: 1 } })
    expect(adminHttp.post).not.toHaveBeenCalled()
    expect(requests().at(-1)).toEqual({ page: 1, page_size: 20 })
  })

  it('重试及空结果可恢复，旧请求不能覆盖后续查询', async () => {
    let fail = true
    let finish
    await mount(params => {
      if (fail) throw new Error('连接失败')
      if (params.q) return new Promise(resolve => { finish = resolve })
      return list
    })
    expect(wrapper.text()).toContain('连接失败')
    fail = false
    await wrapper.find('.feedback button').trigger('click')
    await settle()
    await wrapper.find('.quick input').setValue('未登记用户')
    await wrapper.find('.submit').trigger('click')
    await wrapper.find('.reset').trigger('click')
    finish({ count: 0, results: [] })
    await settle()
    expect(wrapper.text()).toContain('周明')
    await wrapper.find('.quick input').setValue('查无此人')
    await wrapper.find('.submit').trigger('click')
    finish({ count: 0, results: [] })
    await settle()
    expect(wrapper.text()).toContain('没有符合条件')
    await wrapper.find('.feedback button').trigger('click')
    await settle()
    expect(wrapper.text()).toContain('青禾')
  })
})
