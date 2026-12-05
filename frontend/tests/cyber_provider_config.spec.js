import { beforeEach, afterEach, it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { defineComponent } from 'vue'
import ProviderConfig from '../src/admin/CyberProviderConfig.vue'
const api = vi.hoisted(() => ({ providerConfig:vi.fn(), saveProviderConfig:vi.fn(), servicesStatus:vi.fn(), checkProviderConfig:vi.fn(), restartCyber:vi.fn() }))
vi.mock('../src/shared/api',()=>({cyberApi:api}))
const Input=defineComponent({props:['modelValue'],emits:['update:modelValue'],template:`<input :value="modelValue" @input="$emit('update:modelValue',$event.target.value)" />`})
const Button=defineComponent({template:'<button><slot /></button>'})
let wrapper
const config={configured:false, mode:'ark_local',api_key_masked:'',llm:{model:'chat-preset'},embed:{model:'embed-preset'},capacity:{max_file_bytes:10485760,max_chunks:5000,max_queued:20}}
beforeEach(()=>{vi.clearAllMocks();api.providerConfig.mockResolvedValue(config);api.servicesStatus.mockResolvedValue({worker:{active:true},backend:{active:true},local:{asr:{ready:true},ocr:{ready:false,state:'SERVICE_UNAVAILABLE'}}})})
afterEach(()=>wrapper?.unmount())
async function ready(){wrapper=mount(ProviderConfig,{global:{components:{'el-input':Input,'el-button':Button}}});await flushPromises()}
it('shows one key input and independent local service state without calling models on load',async()=>{
 await ready()
 expect(wrapper.findAll('input[type=password]')).toHaveLength(1)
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
 expect(api.saveProviderConfig).toHaveBeenCalledWith({api_key:'ark-secret-1234',capacity:{max_file_bytes:10485760,max_chunks:5000,max_queued:20}})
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
