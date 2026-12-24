import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import Cyber from '../pages/cyber/index.vue'
import { runLifecycle } from './stubs/uni-app'
const boundary = vi.hoisted(() => ({ cyberCapabilities: vi.fn(), cyberConnect: vi.fn(), cyberDisconnect: vi.fn(), transcribe: vi.fn() }))
vi.mock('../utils/api', () => ({ api: boundary, cyberTranscribe: boundary.transcribe }))
let wrapper
beforeEach(() => { setActivePinia(createPinia()); vi.clearAllMocks(); boundary.cyberCapabilities.mockResolvedValue({ eligible: true, notice_version: '2026-12-04' }) })
afterEach(() => { wrapper?.unmount() })
async function ready() {
  wrapper=mount(Cyber,{global:{stubs:{ThemeRoot:{template:'<div><slot /></div>'}}}})
  await runLifecycle(); await flushPromises()
  expect(wrapper.find('checkbox-group').exists()).toBe(false)
  await wrapper.find('textarea').setValue('公开信息')
}
it('shows live draft, replaces it with deltas and applies the review revision', async () => {
  let emit, finish
  boundary.cyberConnect.mockResolvedValue({ id: 'preview' })
  uni.request.mockImplementation(options => ({ abort: vi.fn(), onChunkReceived(callback) {
    let seq = 0
    emit = (type, data) => callback({ data: new TextEncoder().encode(
      'data: ' + JSON.stringify({ seq: ++seq, type, data }) + '\n\n').buffer })
    finish = () => options.success({ statusCode: 200 })
  } }))
  await ready()
  await wrapper.findAll('button').find(b => b.text() === '连接').trigger('click')
  await flushPromises()
  expect(wrapper.get('.mind canvas').attributes('data-state')).toBe('thinking')
  emit('draft', { text: '正在查证' })
  await flushPromises()
  expect(wrapper.text()).toContain('正在查证')
  expect(wrapper.get('.mind canvas').attributes('data-state')).toBe('speaking')
  emit('sources', { sources: [] })
  emit('delta', { text: '原始' })
  emit('delta', { text: '内容' })
  await flushPromises()
  expect(wrapper.text()).not.toContain('正在查证')
  expect(wrapper.text()).toContain('原始内容')
  emit('revision', { text: '已复核内容' })
  emit('done', { outcome: 'ANSWERED' })
  finish()
  await flushPromises()
  expect(wrapper.text()).toContain('已复核内容')
  expect(wrapper.get('.mind canvas').attributes('data-state')).toBe('idle')
  expect(wrapper.text()).not.toContain('原始内容')
})
it('TC-INT-022 AC-433-02 stopping before ask returns cancels server and does not start stream',async()=>{
  let resolveAsk
  boundary.cyberConnect.mockImplementation(()=>new Promise(resolve=>{resolveAsk=resolve}))
  uni.request.mockImplementation(()=>({abort:vi.fn(),onChunkReceived:vi.fn()}))
  await ready(); await wrapper.findAll('button').find(button => button.text() === '连接').trigger('click')
  await wrapper.findAll('button').find(b=>b.text()==='断开连接').trigger('click')
  resolveAsk({id:'late-mini'}); await flushPromises()
  expect(boundary.cyberDisconnect).toHaveBeenCalledWith('late-mini')
  expect(uni.request).not.toHaveBeenCalled()
})
it('TC-INT-023 AC-433-02 unmount before ask returns cancels late server question',async()=>{
  let resolveAsk
  boundary.cyberConnect.mockImplementation(()=>new Promise(resolve=>{resolveAsk=resolve}))
  uni.request.mockImplementation(()=>({abort:vi.fn(),onChunkReceived:vi.fn()}))
  await ready(); await wrapper.findAll('button').find(button => button.text() === '连接').trigger('click')
  wrapper.unmount(); wrapper=null
  resolveAsk({id:'late-unmounted'}); await flushPromises()
  expect(boundary.cyberDisconnect).toHaveBeenCalledWith('late-unmounted')
  expect(uni.request).not.toHaveBeenCalled()
})
it('TC-INT-024 AC-435-01/02 executes native recorder MP3 boundary and recognition failure leaves text available',async()=>{
  let stop,error
  const start=vi.fn()
  uni.getRecorderManager=()=>({start,stop:vi.fn(),onStop:fn=>{stop=fn},onError:fn=>{error=fn}})
  boundary.transcribe.mockRejectedValue(new Error('ASR unavailable'))
  await ready(); await wrapper.findAll('button').find(button => button.text() === '语音输入').trigger('click')
  expect(start).toHaveBeenCalledWith({duration:59000,format:'mp3'})
  await stop({tempFilePath:'offline.mp3'}); await flushPromises()
  expect(boundary.transcribe).toHaveBeenCalledWith('offline.mp3','2026-12-04')
  expect(wrapper.text()).toContain('ASR unavailable')
  await wrapper.find('textarea').setValue('仍可文字输入')
  expect(wrapper.find('textarea').element.value).toBe('仍可文字输入')
})

it('TC-INT-440 US-424 AC-448-01 keeps both local turns visible before refresh',async()=>{
  let number=0
  boundary.cyberConnect.mockImplementation(async()=>({id:`q${++number}`,meditation_id:'s440'}))
  uni.request.mockImplementation(options=>({abort:vi.fn(),onChunkReceived(callback){
    queueMicrotask(()=>{
      const frames=[{seq:1,type:'delta',data:{text:`回答${number}`}},{seq:2,type:'done',data:{outcome:'ANSWERED'}}].map(e=>`data: ${JSON.stringify(e)}\n\n`).join('')
      callback({data:new TextEncoder().encode(frames).buffer}); options.success({statusCode:200})
    })
  }}))
  await ready(); await wrapper.findAll('button').find(button => button.text() === '连接').trigger('click'); await flushPromises()
  expect(wrapper.text()).toContain('回答1')
  await wrapper.find('textarea').setValue('那后来呢')
  await wrapper.findAll('button').find(button => button.text() === '连接').trigger('click'); await flushPromises()
  expect(wrapper.text()).toContain('回答2')
  expect(wrapper.text()).toContain('回答1')
})

it('TC-INT-456 US-424 AC-448-01 restores complete server history without duplicating current turn',async()=>{
  boundary.cyberMeditation=vi.fn().mockResolvedValue({id:'srestore',rounds:[{id:'qold',inquiry:'历史问题',text:'历史答案恢复',sources:[],state:'COMPLETE',outcome:'ANSWERED'}]})
  boundary.cyberCapabilities.mockResolvedValue({eligible:true,user_id:440})
  uni.setStorageSync('ocap_cyber_meditation_current:440',{meditation:'srestore'})
  await ready()
  expect(boundary.cyberMeditation).toHaveBeenCalledWith('srestore')
  expect(wrapper.text().split('历史答案恢复')).toHaveLength(2)
  expect(wrapper.text()).toContain('历史问题')
})

it('loads preceding turns in order and keeps the current page anchor', async () => {
  const round = (id, text) => ({ id, inquiry: id, text, state: 'COMPLETE', outcome: 'ANSWERED' })
  boundary.cyberCapabilities.mockResolvedValue({ eligible: true, user_id: 440 })
  boundary.cyberMeditation = vi.fn()
    .mockResolvedValueOnce({ id: 'paged', rounds: [round('new', '最新答复')], next_before: 'new' })
    .mockResolvedValueOnce({ id: 'paged', rounds: [round('new', '最新答复'), round('old', '较早答复')], next_before: null })
  uni.setStorageSync('ocap_cyber_meditation_current:440', { meditation: 'paged' })
  let measurements = 0
  const originalSelector = uni.createSelectorQuery
  const originalScroll = uni.pageScrollTo
  uni.createSelectorQuery = () => {
    let anchor = false
    return {
      in: () => ({ select: () => ({ fields: () => ({ exec: () => {} }) }) }),
      select: id => ({ boundingClientRect() { anchor = id.startsWith('#cyber-round-') }, scrollOffset() {} }),
      exec(callback) { callback(anchor ? [{ top: measurements++ ? 65 : 15 }, { scrollTop: 10 }] : [{height:400}]) },
    }
  }
  uni.pageScrollTo = vi.fn()
  try {
    await ready()
    await wrapper.findAll('button').find(button => button.text() === '加载更早消息').trigger('click')
    await flushPromises()
    expect(boundary.cyberMeditation).toHaveBeenLastCalledWith('paged', { before: 'new' })
    expect(wrapper.text().indexOf('较早答复')).toBeLessThan(wrapper.text().indexOf('最新答复'))
    expect(wrapper.text().match(/最新答复/g)).toHaveLength(1)
    expect(wrapper.text()).not.toContain('加载更早消息')
    expect(wrapper.find('#meditation-scroll').attributes('scroll-top')).toBe('60')
    expect(uni.pageScrollTo).not.toHaveBeenCalled()
  } finally {
    uni.createSelectorQuery = originalSelector
    uni.pageScrollTo = originalScroll
    uni.removeStorageSync('ocap_cyber_meditation_current:440')
  }
})

it('US447-451 AC473-475 renders delegated task and retains it after review error',async()=>{
 boundary.cyberConnect.mockResolvedValue({id:'process-mini',meditation_id:'s-process'})
 uni.request.mockImplementation(options=>({abort:vi.fn(),onChunkReceived(callback){queueMicrotask(()=>{
 const fact={version:1,request_id:'process-mini',attempt:1,kind:'task',stage:'expert',task_id:'t1',expert:'case',skill:'case_knowledge',status:'COMPLETE',elapsed_ms:23}
 const frames=[{seq:1,type:'process',data:fact},{seq:2,type:'error',data:{code:'PRIVACY_UNKNOWN_ENTITY',message:'回答未完成'}}].map(e=>`data: ${JSON.stringify(e)}\n\n`).join('')
 callback({data:new TextEncoder().encode(frames).buffer});options.success({statusCode:200})
 })}}))
 await ready();await wrapper.findAll('button').find(button => button.text() === '连接').trigger('click');await flushPromises()
 expect(wrapper.text()).toContain('案件专家');expect(wrapper.text()).toContain('已完成');expect(wrapper.text()).toContain('process-mini')
})
