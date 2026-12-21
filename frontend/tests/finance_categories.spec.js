import { beforeEach, it, expect, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, routeTable } from './helpers'
import AdminCategories from '@/admin/AdminCategories.vue'
import Income from '@/portal/Income.vue'
import Claims from '@/portal/Claims.vue'
import ImportReview from '@/portal/parts/ImportReview.vue'

const mock = await vi.hoisted(async () => (await import('./http.mock')).createHttpMock())
vi.mock('@/shared/http', () => mock)
const {http,adminHttp} = mock
const types=[
  {id:1,direction:'EXPENSE',name:'宣传物料',enabled:true},
  {id:2,direction:'INCOME',name:'利息收入',enabled:true}
]
beforeEach(()=>{
  vi.clearAllMocks()
  document.body.innerHTML=''
  http.get.mockImplementation(routeTable({
    '/ledger/categories':types,
    '/ledger/accounts/summary':{accounts:[{id:1,name:'基本账户',is_default:true}]},
    '/me':{profile:{id:5},identities:{committee:{position:'CHAIR'}}},
    '/claims':{results:[],count:0},
    '/admin/income/sheets':{results:[],count:0},
    '/approval/flows':[], '/system/limits':{}
  }))
})

it('支出只能选择启用的支出类型，收入类型不能提交',async()=>{
  const {wrapper}=await mountPage(Claims,{path:'/claims?action=create'})
  expect(wrapper.vm.categories).toEqual(['宣传物料'])
  Object.assign(wrapper.vm.form,{account_id:1,category:'利息收入'})
  await wrapper.vm.create()
  expect(http.post).not.toHaveBeenCalled()
  wrapper.unmount()
})

it('粘贴收入逐行判断重复、错误类型，按分汇总并阻止未修正行',async()=>{
  const {wrapper}=await mountPage(Income,{path:'/income?action=create'})
  await flushPromises()
  const text='2026-01-01\t利息收入\t结息\t10.12\n2026-01-01\t利息收入\t结息\t10.12\n2026-01-02\t宣传物料\t结息\t9.88'
  wrapper.vm.paste({target:wrapper.get('tr[data-index]').element,clipboardData:{getData:()=>text},preventDefault(){}})
  expect(wrapper.vm.stats).toMatchObject({total:1012,count:1,errors:['','重复','类型未匹配']})
  await wrapper.vm.create()
  expect(http.post).not.toHaveBeenCalled()
  wrapper.unmount()
})

it('未知类型重新匹配后携带新的预检标识和原账户',async()=>{
  const {wrapper}=await mountPage(ImportReview)
  const file=new File(['a'],'in.csv')
  const preview={preview_id:'one',errors:[],records:[],unmatched:['结息'],valid_count:0}
  http.post.mockResolvedValueOnce(preview).mockResolvedValueOnce({...preview,preview_id:'two',valid_count:1,unmatched:[]})
  await wrapper.vm.open(file,3)
  wrapper.vm.choices=['利息收入']
  await wrapper.vm.rematch()
  expect(http.post.mock.calls[1][1].get('category_map')).toBe('{"结息":"利息收入"}')
  wrapper.vm.confirm()
  expect(wrapper.emitted('confirm')[0][1]).toMatchObject({accountId:3,previewId:'two',mapping:{结息:'利息收入'}})
  wrapper.unmount()
})

it('管理端独立使用管理员身份新增和排序，不修改历史名称',async()=>{
  adminHttp.get.mockResolvedValue(types)
  adminHttp.post.mockResolvedValue([...types,{id:3,name:'新类型',enabled:true,direction:'EXPENSE'}])
  adminHttp.patch.mockResolvedValue(types)
  const {wrapper}=await mountPage(AdminCategories)
  wrapper.vm.name='新类型'
  await wrapper.vm.create()
  expect(adminHttp.post).toHaveBeenCalledWith('/admin/ledger/categories',{name:'新类型',direction:'EXPENSE'})
  await wrapper.vm.update({id:3},{move:'up'})
  expect(adminHttp.patch).toHaveBeenCalledWith('/admin/ledger/categories/3',{move:'up'})
  expect(http.post).not.toHaveBeenCalled()
  wrapper.unmount()
})
