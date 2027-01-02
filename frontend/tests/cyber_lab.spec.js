import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {flushPromises,mount} from '@vue/test-utils'
import ElementPlus,{ElMessageBox} from 'element-plus'
import Lab from '../src/admin/KnowledgeLab.vue'

const api=vi.hoisted(()=>({lab:vi.fn(),labAction:vi.fn(),labRun:vi.fn(),govern:vi.fn()}))
vi.mock('../src/shared/api',()=>({cyberApi:api}))
let page,data
const button=text=>page.findAll('button').find(b=>b.text()===text)
async function click(text){
  await button(text).trigger('click')
  await flushPromises()
}
beforeEach(async()=>{
  vi.resetAllMocks()
  vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm')
  const row={kind:'GENERAL',query:'如何申请？',title:'管理规约',target:71,id:1,version:2,
    result:{rank:0,hits:[],elapsed_ms:30},checked_at:'2027-01-02',reason:'未关联目标库'}
  data={cases:[row,{...row,id:2,query:'其他问题',checked_at:null,result:{}}],
    docs:[{id:71,title:'管理规约',locations:{CASE:12},version:4}],
    history:[],configured:true,counts:{GENERAL:0,CASE:1,LAW:0},
    suggestions:[{target:71,kind:'GENERAL',title:'管理规约',missed:1,title_terms:['管理规约'],body_terms:[],version:4}]}
  api.lab.mockImplementation(async()=>data)
  page=mount(Lab,{attachTo:document.body,global:{plugins:[ElementPlus]}})
  await flushPromises()
})
afterEach(()=>{page.unmount();vi.restoreAllMocks()})

it('only counts evaluated targets and keeps the previous library on explicit acceptance',async()=>{
  expect(page.get('.lab-ring').text()).toContain('0 / 1')
  await click('分析缺口')
  await click('查看分类推荐')
  expect(button('采纳推荐').element.disabled).toBe(true)
  await page.get('input[type=checkbox]').setValue(true)
  api.govern.mockImplementation(async()=>{data={...data,suggestions:[]}})
  await click('采纳推荐')
  expect(api.govern).toHaveBeenCalledWith(71,{action:'links',locations:{CASE:12,GENERAL:null},expected_version:4})
  api.labAction.mockImplementation(async()=>{
    const [r,untested]=data.cases
    data={...data,cases:[{...r,result:{rank:1,hits:[]},previous:0},untested]}
    return {rank:1}
  })
  await click('复测 1 题')
  expect(api.labAction).toHaveBeenCalledWith({action:'benchmark',id:1,version:2})
  await click('知识命中率')
  expect(page.get('.lab-ring').text()).toContain('100%')
})

it('uses the same question for the independent and complete paths without adding cases',async()=>{
  await page.get('.lab-case button').trigger('click')
  await flushPromises()
  api.labAction.mockResolvedValue({id:'task'})
  api.labRun.mockResolvedValue({id:'task',state:'COMPLETE',mode:'single',kind:'GENERAL',query:'如何申请？',
    answer:'已核验的回答',tasks:[],timings:{expert:1200},stages:{},review:[],retrieval:[],citations:[]})
  await click('开始独立测试')
  expect(page.text()).toContain('已核验的回答')
  await click('同题完整编排')
  await click('运行完整编排')
  expect(api.labAction.mock.calls.map(([a])=>[a.action,a.mode,a.query])).toEqual([
    ['run','single','如何申请？'],['run','full','如何申请？']])
})

it('shows retrieval failures without treating them as misses',async()=>{
  api.labAction.mockRejectedValue(new Error('向量服务异常'))
  await click('检索复测')
  expect(page.get('[role=alert]').text()).toContain('向量服务异常')
  expect(page.get('.lab-ring').text()).toContain('0 / 1')
})

it('does not silently link an ignored recommendation',async()=>{
  await click('分类推荐')
  await click('忽略推荐')
  expect(api.labAction).toHaveBeenCalledWith(expect.objectContaining({action:'ignore',kind:'GENERAL',target:71}))
  expect(api.govern).not.toHaveBeenCalled()
})

it('blocks model execution when the configured test member is unavailable',async()=>{
  data={...data,configured:false}
  await click('刷新数据')
  await click('专家独立测试')
  await page.get('textarea').setValue('公开资料')
  expect(button('开始独立测试').element.disabled).toBe(true)
  expect(page.text()).toContain('CYBER_LAB_USER_ID')
})
