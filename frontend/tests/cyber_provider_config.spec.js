import { beforeEach, afterEach, it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { ElMessageBox } from 'element-plus'
import { defineComponent } from 'vue'
import ProviderConfig from '../src/admin/CyberProviderConfig.vue'
const api = vi.hoisted(() => ({ providerConfig:vi.fn(), saveProviderConfig:vi.fn(), featureConfig:vi.fn(), saveFeatureConfig:vi.fn(), servicesStatus:vi.fn(), checkProviderConfig:vi.fn(), restartCyber:vi.fn() }))
vi.mock('../src/shared/api',()=>({cyberApi:api}))
const Input=defineComponent({props:['modelValue'],emits:['update:modelValue'],template:`<input :value="modelValue" @input="$emit('update:modelValue',$event.target.value)" />`})
const Button=defineComponent({template:'<button><slot /></button>'})
const Switch=defineComponent({props:['modelValue','disabled'],emits:['change'],template:'<button role="switch" :aria-checked="modelValue" :disabled="disabled" @click="$emit(\'change\',!modelValue)" />'})
let wrapper
const config={configured:false, mode:'ark_local',api_key_masked:'',llm:{model:'chat-preset'},embed:{model:'embed-preset'},capacity:{max_file_bytes:10485760,max_chunks:5000,max_queued:20}}
beforeEach(()=>{vi.clearAllMocks();api.providerConfig.mockResolvedValue(config);api.featureConfig.mockResolvedValue({enabled:true});api.servicesStatus.mockResolvedValue({worker:{active:true},backend:{active:true},local:{asr:{ready:true},ocr:{ready:false,state:'SERVICE_UNAVAILABLE'}}})})
afterEach(()=>{ wrapper?.unmount(); vi.restoreAllMocks() })
async function ready(){wrapper=mount(ProviderConfig,{global:{components:{'el-input':Input,'el-button':Button,'el-switch':Switch}}});await flushPromises()}
it('saves the feature switch independently and keeps the previous state on failure',async()=>{
 vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
 api.saveFeatureConfig.mockResolvedValueOnce({enabled:false}).mockRejectedValueOnce(new Error('保存失败'))
 await ready()
 const toggle=wrapper.get('[role=switch]')
 expect(toggle.attributes('aria-checked')).toBe('true')
 await toggle.trigger('click');await flushPromises()
 expect(api.saveFeatureConfig).toHaveBeenCalledWith(false)
 expect(toggle.attributes('aria-checked')).toBe('false')
 expect(api.saveProviderConfig).not.toHaveBeenCalled()
 await toggle.trigger('click');await flushPromises()
 expect(toggle.attributes('aria-checked')).toBe('false')
 expect(wrapper.text()).toContain('保存失败')
})
it('shows independent key inputs and independent local service state without calling models on load',async()=>{
 await ready()
 expect(wrapper.findAll('input[type=password]')).toHaveLength(2)
 expect(wrapper.text()).toContain('服务及模型文件就绪')
 expect(wrapper.text()).toContain('本地服务未就绪')
 expect(wrapper.text()).not.toContain('base_url')
 expect(api.checkProviderConfig).not.toHaveBeenCalled()
})
it('saves a unified key and then checks only on explicit action',async()=>{
 api.saveProviderConfig.mockResolvedValue({...config,configured:true,api_key_masked:'******1234'})
 api.checkProviderConfig.mockResolvedValue({capabilities:{llm:{ready:true},embed:{ready:false,state:'PROVIDER_CHECK_FAILED'}}})
 await ready();await wrapper.find('input[type=password]').setValue('ark-secret-1234')
 await wrapper.findAll('button').find(b=>b.text()==='保存配置').trigger('click');await flushPromises()
 expect(api.saveProviderConfig).toHaveBeenCalledWith({chat_provider:'doubao',api_key:'ark-secret-1234',deepseek_api_key:'',capacity:{max_file_bytes:10485760,max_chunks:5000,max_queued:20}})
 expect(wrapper.find('input[type=password]').element.value).toBe('')
 expect(wrapper.text()).not.toContain('ark-secret-1234')
 await wrapper.findAll('button').find(b=>b.text()==='检测连接').trigger('click');await flushPromises()
 expect(api.checkProviderConfig).toHaveBeenCalledTimes(1)
 expect(wrapper.text()).toContain('连接验证通过')
 expect(wrapper.text()).toContain('连接失败')
})
it('surfaces a historical key conflict and preserves an empty key on capacity-only save',async()=>{
 api.providerConfig.mockResolvedValue({...config,key_conflict:true})
 api.saveProviderConfig.mockResolvedValue(config)
 await ready();expect(wrapper.text()).toContain('历史对话与向量密钥不同')
 await wrapper.findAll('button').find(b=>b.text()==='保存配置').trigger('click');await flushPromises()
 expect(api.saveProviderConfig.mock.calls[0][0].api_key).toBe('')
})

it('saves DeepSeek selection and independent key, clears plaintext and restores masked selection on reload',async()=>{
 const saved={...config,configured:true,chat_provider:'deepseek',api_key_masked:'***1234',deepseek:{model:'deepseek-flash',api_key_masked:'***5678'},doubao:{model:'doubao-preset'}}
 api.saveProviderConfig.mockResolvedValue(saved)
 await ready();await wrapper.find('select').setValue('deepseek');await wrapper.findAll('input[type=password]')[1].setValue('ds-secret-5678')
 await wrapper.findAll('button').find(b=>b.text()==='保存配置').trigger('click');await flushPromises()
 expect(api.saveProviderConfig.mock.calls[0][0]).toMatchObject({chat_provider:'deepseek',deepseek_api_key:'ds-secret-5678',api_key:''})
 expect(wrapper.findAll('input[type=password]')[1].element.value).toBe('');expect(wrapper.text()).not.toContain('ds-secret-5678');expect(wrapper.text()).toContain('***5678')
 wrapper.unmount();api.providerConfig.mockResolvedValue(saved);await ready();expect(wrapper.find('select').element.value).toBe('deepseek');expect(wrapper.text()).toContain('当前生效：DeepSeek')
})
it('does not probe a draft provider and preserves fields after save failure',async()=>{
 api.providerConfig.mockResolvedValue({...config,configured:true});api.saveProviderConfig.mockRejectedValue(new Error('保存失败'))
 await ready();await wrapper.find('select').setValue('deepseek');await wrapper.findAll('input[type=password]')[1].setValue('ds-draft')
 await wrapper.findAll('button').find(b=>b.text()==='检测连接').trigger('click');await flushPromises();expect(api.checkProviderConfig).not.toHaveBeenCalled()
 await wrapper.findAll('button').find(b=>b.text()==='保存配置').trigger('click');await flushPromises();expect(wrapper.text()).toContain('保存失败');expect(wrapper.find('select').element.value).toBe('deepseek');expect(wrapper.findAll('input[type=password]')[1].element.value).toBe('ds-draft')
})

it('取消关闭或重启均不提交；确认重启后进入冷却', async () => {
  await ready()
  vi.spyOn(ElMessageBox, 'confirm').mockRejectedValueOnce('cancel').mockRejectedValueOnce('cancel').mockResolvedValue('confirm')
  await wrapper.get('[role=switch]').trigger('click')
  await flushPromises()
  expect(api.saveFeatureConfig).not.toHaveBeenCalled()
  const restart = wrapper.findAll('button').find(b => b.text() === '重启 Worker')
  await restart.trigger('click')
  await flushPromises()
  expect(api.restartCyber).not.toHaveBeenCalled()
  await restart.trigger('click')
  await flushPromises()
  expect(api.restartCyber).toHaveBeenCalledWith('worker')
  expect(restart.attributes('disabled')).toBeDefined()
})

it('容量变化后必须先保存再检测', async () => {
  api.providerConfig.mockResolvedValue({ ...config, configured: true })
  await ready()
  await wrapper.get('.capacity input').setValue('15')
  const check = wrapper.findAll('button').find(b => b.text() === '检测连接')
  expect(check.attributes('disabled')).toBeDefined()
  expect(api.checkProviderConfig).not.toHaveBeenCalled()
})
