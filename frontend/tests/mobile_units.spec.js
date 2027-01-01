import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, routeTable } from './helpers'
import UnitsPage from '@/portal/UnitsPage.vue'
import { useAuthStore } from '@/stores/auth'

const mocked = await vi.hoisted(async () => (await import('./http.mock.js')).createHttpMock())
vi.mock('@/shared/http', () => mocked)
const { http } = mocked
const owner = { unit_id:1, specific_part:'一栋101室', role:'OWNER', role_label:'产权业主',
  residents:[{ user_id:5, nickname:'同住甲' }], pending_application_count:1 }
const resident = { unit_id:2, specific_part:'二栋202室', role:'RESIDENT', role_label:'同住人' }
function page(path, section='identity', overrides={}) {
  http.get.mockImplementation(routeTable({
    '/me/housing': { units:[owner,resident], pending_review_count:1 },
    '/me/registry-matches': { pending:false },
    '/resident-applications/mine': [], '/appeals/mine': [],
    '/resident-applications/to-review': [], '/resident-applications/approved': [],
    '/units/options': { options:[] }, ...overrides
  }))
  return mountPage(UnitsPage,{ path,props:{ section } })
}
beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  if (!global.ResizeObserver) global.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} }
})
describe('手机房屋与房屋关联申请', () => {
  it('房屋列表隐藏成员，详情仅为业主开放邀请，失效房屋不回退到第一套', async () => {
    const {wrapper,router,pinia} = await page('/units')
    useAuthStore(pinia).me = { identities:{units:[owner,resident]} }
    expect(wrapper.findAll('.house')).toHaveLength(2)
    expect(wrapper.text()).not.toContain('同住甲')
    await router.push('/units?unit=1')
    await flushPromises()
    expect(wrapper.get('.invite-trigger').text()).toContain('邀请同住人')
    await router.push('/units?unit=2')
    await flushPromises()
    expect(wrapper.find('.invite-trigger').exists()).toBe(false)
    expect(wrapper.text()).toContain('退出该房屋')
    await router.push('/units?unit=99')
    await flushPromises()
    expect(wrapper.text()).toContain('已不在')
    expect(wrapper.text()).not.toContain('一栋101室')
    wrapper.unmount()
  })
  it('未关联直接选择身份，支持进入两种认证和查看记录', async () => {
    const {wrapper} = await page('/units','identity',{'/me/housing':{units:[]}})
    expect(wrapper.findAll('.choice').map(a=>a.attributes('href'))).toEqual(['/units/pick?guide=owner','/units/pick?guide=resident'])
    expect(wrapper.text()).toContain('申请记录')
    wrapper.unmount()
  })
  it('默认优先待处理，明确选择房屋时只显示该房成员', async () => {
    const {wrapper,router} = await page('/units/applications','applications')
    await flushPromises()
    expect(wrapper.find('#review').exists()).toBe(true)
    await router.push('/units/applications?tab=linked&unit=1')
    await flushPromises()
    expect(wrapper.text()).toContain('同住甲')
    await wrapper.get('select').setValue('2')
    await flushPromises()
    expect(wrapper.text()).not.toContain('同住甲')
    expect(wrapper.text()).toContain('我的同住关系')
    wrapper.unmount()
  })
  it('申请记录合并申请，不请求业主审批列表，失败可重试', async () => {
    let count=0
    const {wrapper} = await page('/units/applications?tab=records','applications',{
      '/appeals/mine':()=>{ if (!count++) throw Error('offline'); return [{id:8,status:'PENDING',unit:owner}] },
      '/resident-applications/mine':[{id:7,status:'PENDING',applicant_name:'测试姓名',unit:resident}]
    })
    await wrapper.get('[role=alert] button').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('当前有效关系')
    expect(wrapper.text()).toContain('测试姓名')
    expect(wrapper.text().match(/申请进度/g)).toHaveLength(2)
    expect(http.get.mock.calls.some(([path])=>path==='/resident-applications/to-review')).toBe(false)
    wrapper.unmount()
  })
})
