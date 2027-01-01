import { afterEach, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { ElMessageBox } from 'element-plus'
import { mountPage } from './helpers'
import GuidedPhone from '@/portal/me/GuidedPhone.vue'
import Login from '@/portal/Login.vue'
import { meApi } from '@/shared/api'

const mocked = await vi.hoisted(async () => (await import('./http.mock.js')).createHttpMock())
vi.mock('@/shared/http', () => mocked)
const {http}=mocked
let wrapper
afterEach(()=>{
  wrapper?.unmount()
  vi.restoreAllMocks()
  vi.clearAllMocks()
  sessionStorage.clear()
  localStorage.clear()
})

async function bind(destination='/') {
  wrapper=(await mountPage(GuidedPhone,{props:{destination,label:'继续'}})).wrapper
  await wrapper.get('input[type=tel]').setValue('13900000001')
  await wrapper.get('input[inputmode=numeric]').setValue('123456')
  await wrapper.get('form').trigger('submit')
  await flushPromises()
}

it('已注册手机必须确认合并，取消后不再提交',async()=>{
  const confirm=vi.spyOn(ElMessageBox,'confirm').mockRejectedValueOnce('cancel')
  const api=vi.spyOn(meApi,'bindPhoneGuided').mockResolvedValue({requires_merge_confirmation:true})
  await bind()
  expect(confirm).toHaveBeenCalledOnce()
  expect(api).toHaveBeenCalledOnce()
  expect(api).toHaveBeenCalledWith('13900000001','123456',false)
  expect(wrapper.emitted('done')).toBeUndefined()
})

it('邀请优先，手机号匹配不拦截返回邀请',async()=>{
  vi.spyOn(meApi,'bindPhoneGuided').mockResolvedValue({registry_match:{pending:true}})
  const matches=vi.spyOn(meApi,'registryMatches')
  await bind('/join#'+'a'.repeat(32))
  expect(matches).not.toHaveBeenCalled()
  expect(wrapper.emitted('done')).toHaveLength(1)
})

it('多套房屋逐套勾选，二次确认后只提交选中项',async()=>{
  vi.spyOn(meApi,'bindPhoneGuided').mockResolvedValue({registry_match:{pending:true}})
  vi.spyOn(meApi,'registryMatches').mockResolvedValue({pending:true,units:[1,2].map(unit_id=>({unit_id,specific_part:unit_id+'号楼'}))})
  const submit=vi.spyOn(meApi,'confirmRegistryMatches').mockResolvedValue({succeeded:1})
  vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm')
  await bind()
  expect(wrapper.findAll('input:checked')).toHaveLength(0)
  await wrapper.findAll('input[type=checkbox]')[1].setValue(true)
  await wrapper.get('button.el-button--primary').trigger('click')
  await flushPromises()
  expect(submit).toHaveBeenCalledWith([2])
  expect(wrapper.text()).toContain('房屋关联成功')
})

it('手机注册传递登录偏好，成功后保留邀请而非跳转清册',async()=>{
  const invite='/join#'+'a'.repeat(32)
  const mounted=await mountPage(Login,{path:'/login?redirect='+encodeURIComponent(invite)})
  wrapper=mounted.wrapper
  const sheet=wrapper.get('dialog.login-fields').element
  sheet.showModal=()=>{ sheet.open=true }
  await wrapper.get('.login-alternatives a').trigger('click')
  await wrapper.get('#portal-sms-phone').setValue('13900000001')
  await wrapper.get('#portal-sms-code').setValue('123456')
  for (const check of wrapper.findAll('.login-fields .login-options input')) await check.setValue(true)
  http.post.mockResolvedValueOnce({token:'test',user:{identities:{}},registry_match:{pending:true}})
  http.get.mockResolvedValueOnce({theme:'neon'})
  const navigate=vi.spyOn(mounted.router,'replace')
  await wrapper.get('#portal-sms-login').trigger('submit')
  await flushPromises()
  expect(http.post).toHaveBeenCalledWith('/auth/register',expect.objectContaining({remember_me:true}))
  expect(navigate).toHaveBeenCalledWith({path:'/profile-setup',state:{source:'register',next:invite}})
})
