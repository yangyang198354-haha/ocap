import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, routeTable } from './helpers'
import MobileResolutions from '@/portal/parts/MobileResolutions.vue'
import MobilePolls from '@/portal/parts/MobilePolls.vue'
import { useAuthStore } from '@/stores/auth'

const mocked = await vi.hoisted(async () => (await import('./http.mock.js')).createHttpMock())
vi.mock('@/shared/http', () => mocked)
const { http } = mocked
beforeEach(() => {
  vi.clearAllMocks()
  if (!global.ResizeObserver) global.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} }
})
describe('手机议事记录、意见收集与代表表决', () => {
  it('同编号的两种来源独立展示，已截止的集体表决不可再投', async () => {
    http.get.mockImplementation(routeTable({
      '/resolutions': { count:2, running_count:1, results:[
        { id:5,source:'COMMITTEE',title:'旧议题',approval_mode:'HALF_MAJORITY',status:'PENDING',vote_deadline:'2020-01-01',can_handle:true },
        { id:5,source:'REPRESENTATIVE',title:'代表议题',status:'CLOSED',response_count:10 }
      ] }
    }))
    const {wrapper} = await mountPage(MobileResolutions,{path:'/resolutions',props:{scope:'public'}})
    expect(wrapper.findAll('.decision-title').map(a=>a.attributes('href'))).toEqual(['/resolutions/5','/polls/5?kind=REP_VOTE'])
    expect(wrapper.text()).toContain('结果统计中')
    expect(wrapper.text()).not.toContain('去表决')
    expect(wrapper.text()).not.toContain('待我处理')
    wrapper.unmount()
  })
  it('来源、年份、状态和关键词一起传给发现接口，失败支持重试', async () => {
    http.get.mockRejectedValueOnce(Error('离线')).mockResolvedValue({count:0,results:[]})
    const {wrapper} = await mountPage(MobileResolutions,{path:'/resolutions?q=采购&year=2026&status=CLOSED&source=REPRESENTATIVE',props:{scope:'public'}})
    await wrapper.findAll('button').find(b=>b.text().includes('重试')).trigger('click')
    await flushPromises()
    expect(http.get.mock.calls.at(-1)[1].params).toMatchObject({scope:'public',discovery:1,q:'采购',year:'2026',status:'CLOSED',source:'REPRESENTATIVE'})
    expect(wrapper.text()).toContain('没有符合条件')
    wrapper.unmount()
  })
  it('活动类型切换重置历史筛选，发起动作继承代表表决，普通用户隐藏发起', async () => {
    http.get.mockResolvedValue({count:0,results:[],pending_count:3})
    const {wrapper,pinia} = await mountPage(MobilePolls,{path:'/polls?status=CLOSED'})
    expect(wrapper.text()).not.toContain('发起征集')
    useAuthStore(pinia).me={identities:{committee:{position:'CHAIR'}}}
    await wrapper.findAll('nav button')[1].trigger('click')
    await flushPromises()
    expect(http.get.mock.calls.at(-1)[1].params).toMatchObject({mobile:1,status:'OPEN',kind:'REP_VOTE'})
    expect(wrapper.text()).toContain('3 待表决')
    await wrapper.findAll('button').find(b=>b.text()==='发起表决').trigger('click')
    expect(wrapper.emitted('create')[0]).toEqual(['REP_VOTE'])
    wrapper.unmount()
  })
})
