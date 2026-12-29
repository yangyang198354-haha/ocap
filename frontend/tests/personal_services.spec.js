import { beforeEach, afterEach, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, routeTable } from './helpers'
import Units from '@/portal/Units.vue'
import UnitCascader from '@/portal/parts/UnitCascader.vue'
import UnitsAppeal from '@/portal/units/UnitsAppeal.vue'
import { useThemeStore } from '@/theme/store'
import MeProfile from '@/portal/me/MeProfile.vue'
import MeStyle from '@/portal/me/MeStyle.vue'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)
const { http } = mocked
const unit = {unit_id:21, specific_part:'三栋 101', role:'OWNER', role_label:'产权业主',
  unit_type_label:'住宅', area_display:'92 ㎡', residents:[], pending_application_count:1}
const parking = {...unit,unit_id:22,specific_part:'车位 16',unit_type_label:'车位',pending_application_count:0}
const summary = {code:'OWNER',label:'产权业主'}
const profile = {id:8,nickname:'小林',signature:'',phone:'138****0000',birthday:null,gender:0}
const review = {id:12,unit,applicant:{id:7,nickname:'小王'},applicant_name:'王甲'}
let wrapper
const click = async text => {
  const button = wrapper.findAll('button').find(b => b.text()===text)
  expect(button,text).toBeTruthy()
  await button.trigger('click')
  await flushPromises()
}
beforeEach(() => {
  vi.clearAllMocks()
  vi.stubGlobal('matchMedia',query => ({matches:query.includes('min-width'), addEventListener(){},removeEventListener(){}}))
  http.get.mockImplementation(routeTable({
    '/me':{profile,identities:{summary,units:[unit]}}, '/me/profile':profile,
    '/me/housing':{units:[unit,parking],summary}, '/me/registry-matches':{pending:false},
    '/resident-applications/to-review':[review], '/resident-applications/mine':[],
    '/resident-applications/approved':[], '/appeals/mine':[], '/units/options':{options:[]}
  }))
  http.post.mockResolvedValue({})
})
afterEach(() => {
  wrapper?.unmount()
  document.body.innerHTML=''
  vi.unstubAllGlobals()
})
it('切换专有部分只展示当前房屋的申请，确认前不提交',async () => {
  wrapper = (await mountPage(Units,{path:'/units'})).wrapper
  await flushPromises()
  const choices = wrapper.findAll('.property-choice')
  expect(choices).toHaveLength(2)
  expect(wrapper.get('.property-request').text()).toContain('小王')
  await choices[1].trigger('click')
  expect(wrapper.find('.property-request').exists()).toBe(false)
  expect(wrapper.get('.property-overview').text()).toContain('车位 16')
  await choices[0].trigger('click')
  await click('同意')
  expect(http.post).not.toHaveBeenCalled()
  const confirm = [...document.body.querySelectorAll('button')].find(b=>b.textContent.trim()==='确认同意')
  confirm.click()
  await flushPromises()
  expect(http.post).toHaveBeenCalledWith('/resident-applications/12/decision',{decision:'APPROVE'})
})
async function guide(role) {
  wrapper = (await mountPage(Units,{path:'/units/pick?guide='+role,props:{section:'pick'}})).wrapper
  const picker = wrapper.findComponent(UnitCascader)
  picker.vm.$emit('update:modelValue',21)
  picker.vm.$emit('change',unit)
  await click('下一步')
  await wrapper.get('input[placeholder="请输入真实姓名"]').setValue('王甲')
  await click('下一步')
  expect(wrapper.text()).toContain('三栋 101')
  expect(wrapper.get('.personal-controls .el-button--primary').attributes('disabled')).toBeDefined()
  expect(http.post).not.toHaveBeenCalled()
  await wrapper.get('input[type=checkbox]').setValue(true)
}
it('同住申请核对后只提交真实接口支持的字段',async () => {
  await guide('resident')
  await click('提交申请')
  expect(http.post).toHaveBeenCalledWith('/resident-applications',{unit_id:21,applicant_name:'王甲'})
  expect(wrapper.text()).toContain('申请已提交')
})
it('手机号未匹配时保留姓名和房屋，人工材料仅在最终确认时提交',async () => {
  await guide('owner')
  http.post.mockRejectedValueOnce({code:'OWNER_NOT_MATCHED'})
  await click('确认关联')
  expect(http.post).toHaveBeenCalledWith('/certifications',{unit_id:21,name:'王甲'})
  const appeal = wrapper.findComponent(UnitsAppeal)
  expect(appeal.exists()).toBe(true)
  appeal.vm.staged.push({id:1,file:new File(['test'],'proof.pdf',{type:'application/pdf'})})
  await click('下一步')
  expect(http.post).toHaveBeenCalledTimes(1)
  await wrapper.get('input[type=checkbox]').setValue(true)
  await click('提交申请')
  const [url,form] = http.post.mock.calls[1]
  expect(url).toBe('/appeals')
  expect(form.get('unit_id')).toBe('21')
  expect(form.get('owner_name')).toBe('王甲')
  expect(form.get('files').name).toBe('proof.pdf')
})
it('名片实时预览不含电话号码，保存时合并昵称与签名',async () => {
  wrapper = (await mountPage(MeProfile,{path:'/me/profile?edit=1'})).wrapper
  await wrapper.get('input[placeholder="昵称"]').setValue('新昵称')
  await wrapper.get('textarea').setValue('新签名')
  const preview = wrapper.get('.profile-preview .profile-id').text()
  expect(preview).toContain('新昵称')
  expect(preview).toContain('新签名')
  expect(preview).not.toContain(profile.phone)
  http.patch.mockResolvedValue({})
  await click('保存修改')
  expect(http.patch).toHaveBeenCalledWith('/me/profile',{nickname:'新昵称',signature:'新签名',gender:0,birthday:null})
})
it('设置分类保留真实验证与注销入口',async () => {
  wrapper = (await mountPage(MeStyle,{path:'/me/settings'})).wrapper
  await click('账号与安全')
  expect(wrapper.find('a[href="/me/phone"]').exists()).toBe(true)
  await click('账号注销')
  expect(wrapper.find('a[href="/me/cancel"]').exists()).toBe(true)
  expect(http.post).not.toHaveBeenCalled()
})

it.each([true, false])('我的家按当前主题显示住宅和车位背景，宽屏 %s', async wide => {
  vi.stubGlobal('matchMedia', () => ({ matches:wide, addEventListener(){}, removeEventListener(){} }))
  const page = await mountPage(Units, { path:'/units' })
  wrapper = page.wrapper
  await flushPromises()
  const theme = useThemeStore(page.pinia)
  for (const key of ['neon','bento','terminal']) {
    theme._apply(key)
    await flushPromises()
    for (const index of [0,1]) {
      if (wide) await wrapper.findAll('.property-choice')[index].trigger('click')
      const card = wide ? wrapper.get('.property-overview') : wrapper.findAll('.housing-property')[index]
      expect(card.get('.property-background').attributes('src')).toContain('/me/' + key + '.jpg')
      expect(card.find('svg.personal-icon').exists()).toBe(index === 1)
      if (!index) expect(card.get('.personal-icon').attributes('src')).toContain(key + '-home.svg')
      expect(card.text()).toContain([unit, parking][index].specific_part)
    }
  }
})
