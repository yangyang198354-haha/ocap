import {afterEach, beforeEach, expect, it, vi} from 'vitest'
import {flushPromises, mount} from '@vue/test-utils'
import ElementPlus, {ElMessageBox} from 'element-plus'
import Governance from '../src/admin/KnowledgeGovernance.vue'

const api=vi.hoisted(()=>({
  govern:vi.fn(),document:vi.fn(),sections:vi.fn(),versions:vi.fn(),
  rollback:vi.fn(),inspect:vi.fn(),retrieve:vi.fn(),update:vi.fn(),
}))
vi.mock('../src/shared/api',()=>({cyberApi:api}))
const doc={id:7,version:4,revision:2,title:'规约',format:'DOCX',kind:'CASE',
  state:'READY',active:true,locations:{CASE:null,GENERAL:9}}
let page
const button=name=>page.findAll('button').find(b=>b.text().includes(name))
async function click(name){
  await button(name).trigger('click')
  await flushPromises()
}
const article={id:'a',chapter:'第一章',label:'第一条',text:'第一条 登记'}
beforeEach(()=>{
  vi.resetAllMocks()
  vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm')
  api.document.mockResolvedValue(doc)
  page=mount(Governance,{attachTo:document.body,global:{plugins:[ElementPlus]},
    props:{initial:doc,choices:[],options:()=>[],stats:{},path:()=>''}})
})
afterEach(()=>{page.unmount();vi.restoreAllMocks()})

it('解除主库并保留关联目录，不能清空最后一个库',async()=>{
  const change=kind=>page.get('input[aria-label="关联'+kind+'"]').setValue(false)
  await change('案件材料')
  await click('保存关联')
  expect(api.govern).toHaveBeenCalledWith(7,{action:'links',expected_version:4,locations:{GENERAL:9}})
  await change('案件材料')
  await change('小区资料')
  expect(button('保存关联').element.disabled).toBe(true)
})

it('预览过期时锁定发布，按款拆分后使用最新凭据',async()=>{
  const preview={sections:[article],chunks:[{ids:['a'],text:article.text}]}
  let finish
  api.govern.mockResolvedValueOnce({...preview,token:'old'})
    .mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve}))
  await click('智能切片')
  await click('按款拆分')
  expect(button('发布切片').element.disabled).toBe(true)
  finish({...preview,token:'new'})
  await flushPromises()
  await click('发布切片')
  expect(api.govern).toHaveBeenLastCalledWith(7,{action:'slicing',expected_version:4,
    mode:'article',cut:['a'],skip:[],token:'new'})
})

it('对比条文后交换左右栏，回退仍指向历史修订',async()=>{
  api.versions.mockResolvedValue({results:[{revision:1}]})
  api.sections.mockImplementation((id,{revision})=>({sections:[{...article,text:revision===1?'旧条款':'新条款'}]}))
  await click('版本对比')
  expect(page.get('del').text()).toBe('旧')
  expect(page.get('ins').text()).toBe('新')
  await click('交换版本')
  expect(page.get('ins').text()).toBe('旧')
  await click('回退至修订 1')
  expect(api.rollback).toHaveBeenCalledWith(7,{revision:1,expected_version:4})
})

it('跨页识别同文件，仅复核当前原件',async()=>{
  const row={document:doc,checksum:'hash',issues:[]}
  api.inspect.mockResolvedValueOnce({results:[row],after:7})
    .mockResolvedValueOnce({results:[{...row,document:{...doc,id:8}}]})
  await click('质量巡检')
  expect(api.inspect).toHaveBeenLastCalledWith(7)
  expect(page.text()).toContain('重复原件 · 1 份')
  await click('保留副本并标记已复核')
  expect(api.govern).toHaveBeenCalledWith(7,{action:'reviewed',expected_version:4,checksum:'hash'})
})

it('联合检索保持文档范围，副库命中可定位',async()=>{
  api.retrieve.mockResolvedValue({results:[{id:7,revision:2,kind:'GENERAL',chunk_no:0}]})
  await click('检索测试')
  await page.get('select[aria-label="检索专家"]').setValue('ALL')
  await page.get('form').trigger('submit')
  await flushPromises()
  expect(api.retrieve).toHaveBeenCalledWith({kind:'ALL',document_id:7,q:'规约'})
  await click('定位切片')
  expect(page.emitted('locate')[0]).toEqual([doc,2,0])
})

it('拒绝倒置日期，允许同日生效和截止',async()=>{
  await click('有效期')
  const [start,end]=page.findAll('input[type=date]')
  await start.setValue('2027-02-01')
  await end.setValue('2027-01-31')
  expect(button('保存日期').element.disabled).toBe(true)
  await end.setValue('2027-02-01')
  await click('保存日期')
  expect(api.update).toHaveBeenCalledWith(7,{expected_version:4,expected_revision:2,
    valid_from:'2027-02-01',valid_until:'2027-02-01'})
})
