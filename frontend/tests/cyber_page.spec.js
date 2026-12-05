import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { defineComponent } from 'vue'
import Cyber from '../src/portal/Cyber.vue'
const api = vi.hoisted(() => ({ capabilities: vi.fn(), ask: vi.fn(), cancel: vi.fn() }))
vi.mock('../src/shared/api', () => ({ cyberApi: api }))
const Input = defineComponent({ props: ['modelValue'], emits: ['update:modelValue'], template: '<textarea :value="modelValue" @input="$emit(\'update:modelValue\', $event.target.value)" />' })
let wrapper
beforeEach(() => {
  vi.clearAllMocks()
  api.capabilities.mockResolvedValue({ eligible: true, notice: '记录180天', notice_version: '2026-12-04' })
})
afterEach(() => { wrapper?.unmount(); vi.unstubAllGlobals() })
async function ready() {
  wrapper = mount(Cyber, { global: { components: { 'el-input': Input, 'el-button': defineComponent({ template: '<button><slot /></button>' }) } } })
  await flushPromises()
  await wrapper.find('input[type=checkbox]').setValue(true)
  await wrapper.find('textarea').setValue('公开历史')
}
it('TC-INT-020 AC-432-01 AC-434-01 actual page submits and renders incremental completed answer', async () => {
  api.ask.mockResolvedValue({ id: 'question-id' })
  const body = new TextEncoder().encode('data: {"seq":1,"type":"delta","data":{"text":"事实"}}\n\ndata: {"seq":2,"type":"done","data":{}}\n\n')
  let read = false
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, body: { getReader: () => ({ read: async () => read ? { done: true } : (read=true,{ done:false,value:body }), cancel: vi.fn(), releaseLock: vi.fn() }) } })))
  await ready()
  await wrapper.findAll('button')[0].trigger('click'); await flushPromises()
  expect(api.ask.mock.calls[0][0].question).toBe('公开历史')
  expect(wrapper.text()).toContain('事实')
  expect(wrapper.text()).toContain('已完成')
})
it('TC-INT-021 AC-432-02 cancel before ask returns must cancel the newly created backend question', async () => {
  let resolveAsk
  api.ask.mockImplementation(() => new Promise(resolve => { resolveAsk = resolve }))
  vi.stubGlobal('fetch', vi.fn(async (_url, options) => {
    if (options.signal.aborted) throw new DOMException('aborted', 'AbortError')
    throw new Error('unexpected stream')
  }))
  await ready()
  await wrapper.findAll('button')[0].trigger('click')
  await wrapper.findAll('button').find(button => button.text() === '停止回答').trigger('click')
  resolveAsk({ id: 'late-id' }); await flushPromises()
  expect(api.cancel).toHaveBeenCalledWith('late-id')
})
