import { beforeEach, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, routeTable } from './helpers'
import MobileTasks from '@/portal/parts/MobileTasks.vue'

const mocked = await vi.hoisted(async () => (await import('./http.mock.js')).createHttpMock())
vi.mock('@/shared/http', () => mocked)
const { http } = mocked
const record = {
  status:'PENDING', can_decide:true, revision:1, current_step_order:1, steps:[],
  document:{title:'照明维修',fields:[['金额','200']],details:[],attachments:[]}
}
beforeEach(() => {
  vi.clearAllMocks()
  http.get.mockImplementation(routeTable({
    '/approval/tasks':{count:1, results:[{instance_id:7, title:'照明维修'}]},
    '/approval/instances/7':record
  }))
})
it('审批列表仅显示摘要，按单据类型筛选后保留详情返回条件',async()=>{
  const {wrapper}=await mountPage(MobileTasks,{path:'/tasks'})
  expect(wrapper.get('.mobile-task').find('button').exists()).toBe(false)
  await wrapper.findAll('.work-chips button')[2].trigger('click')
  await flushPromises()
  expect(http.get).toHaveBeenCalledWith('/approval/tasks',expect.objectContaining({
    params:expect.objectContaining({kind:'ADVANCE',summary:1,page:1})
  }))
  expect(wrapper.get('.mobile-task').attributes('href')).toContain('kind=ADVANCE')
  wrapper.unmount()
})
it.each(['view=handled','readonly=1'])('只读入口 %s 即使返回可审批也不提供签字', async query=>{
  const {wrapper}=await mountPage(MobileTasks,{path:'/tasks?id=7&'+query})
  expect(wrapper.text()).toContain('照明维修')
  expect(wrapper.find('.work-dock').exists()).toBe(false)
  wrapper.unmount()
})
it('单据不完整不能审批，重试成功才显示签字入口',async()=>{
  let complete=false
  http.get.mockImplementation(routeTable({
    '/approval/tasks':{count:0,results:[]},
    '/approval/instances/7':()=>complete?record:{...record,document:null}
  }))
  const {wrapper}=await mountPage(MobileTasks,{path:'/tasks?id=7'})
  expect(wrapper.find('.work-dock').exists()).toBe(false)
  complete=true
  await wrapper.get('[role=alert] button').trigger('click')
  await flushPromises()
  expect(wrapper.get('.work-dock').text()).toContain('同意并签字')
  wrapper.unmount()
})
