import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import Cyber from '../src/portal/Cyber.vue'
const api = vi.hoisted(() => ({ capabilities: vi.fn(), connect: vi.fn(), disconnect: vi.fn(), transcribe: vi.fn() }))
vi.mock('../src/shared/api', () => ({ cyberApi: api }))
beforeEach(() => setActivePinia(createPinia()))
let wrapper
const frame = (seq, type, data = {}) => `data: ${JSON.stringify({ seq, type, data })}\n\n`
function mockStream(text) {
  const bytes = new TextEncoder().encode(text)
  let read = false
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, body: { getReader: () => ({ read: async () => read ? { done: true } : (read = true, { done: false, value: bytes }), cancel: vi.fn(), releaseLock: vi.fn() }) } })))
}
beforeEach(() => {
  vi.useFakeTimers(); vi.clearAllMocks()
  api.capabilities.mockResolvedValue({ eligible: true, notice: '赛博记录您的问题、实际发送的答复及疑似风险分析，仅管理员可查，保留180天', notice_version: '2026-12-04' })
  api.connect.mockResolvedValue({ id: 'question-id' })
})
afterEach(() => { wrapper?.unmount(); vi.useRealTimers(); vi.unstubAllGlobals() })
async function ready() { wrapper = mount(Cyber); await flushPromises(); await wrapper.find('textarea').setValue('公开历史') }
async function send() { await wrapper.find('form').trigger('submit'); await flushPromises() }
async function finishTyping() { await vi.runAllTimersAsync(); await flushPromises() }
it('opens the Cyber Universe with a community question instead of an assistant introduction', async () => {
  await ready()
  expect(wrapper.get('.chat-header h1').text()).toBe('赛博宇宙')
  expect(wrapper.get('.sidebar-heading').text()).toContain('历史冥想')
  expect(wrapper.get('.new-chat').text()).toBe('＋ 新的冥想')
  expect(wrapper.get('.cyber-greeting').text()).toBe('在赛博宇宙，洞悉身边事')
  expect(wrapper.get('.chat-welcome p').text()).toContain('小区档案')
  expect(wrapper.get('textarea').attributes('placeholder')).toBe('此刻，你想探寻什么？')
  expect(wrapper.get('[data-testid=send]').text()).toContain('发送')
  expect(wrapper.get('.composer-note').text()).toContain('AI 回答不代表任何组织的意见，请核对原始资料')
  expect(wrapper.text()).not.toMatch(/助手|你好，我是/)
})
it('tells unverified residents how to unlock meditation', async () => {
  api.capabilities.mockResolvedValue({ enabled: true, eligible: false })
  wrapper = mount(Cyber); await flushPromises()
  expect(wrapper.get('.access-hint').text()).toBe('绑定手机号并以业主或同住人身份关联房屋后，即可在赛博宇宙冥想。')
})
it('shows only the charging universe when the feature is disabled', async () => {
  api.capabilities.mockResolvedValue({ enabled:false, eligible:false, gate:'DISABLED' })
  wrapper = mount(Cyber); await flushPromises()
  expect(wrapper.text()).toBe('赛博宇宙充能中')
  expect(wrapper.find('.charging-orb canvas').exists()).toBe(true)
  expect(wrapper.find('.chat-sidebar, .composer, .chat-messages').exists()).toBe(false)
  await wrapper.get('.charging-orb').trigger('click')
  expect(api.connect).not.toHaveBeenCalled()
})
it('submits without a notice checkbox and types protected Unicode text incrementally', async () => {
  mockStream(': progress RUNNING\n\n' + frame(1, 'sources', { sources: [{ source_id: '2:1', locator: '第3页' }] }) + frame(2, 'delta', { text: '事实😀逐字显示' }) + frame(3, 'done'))
  await ready()
  expect(wrapper.text()).not.toContain('疑似风险分析')
  expect(wrapper.get('.welcome-core').attributes('data-state')).toBe('idle')
  expect(wrapper.find('input[type=checkbox]').exists()).toBe(false)
  await send()
  expect(api.connect.mock.calls[0][0]).toMatchObject({ inquiry: '公开历史', notice_version: '2026-12-04' })
  expect(wrapper.find('.answer-text').text()).not.toContain('事实😀逐字显示')
  await vi.advanceTimersByTimeAsync(40)
  expect(wrapper.find('.answer-text').text()).toContain('事实')
  expect(wrapper.get('.message-assistant canvas').attributes('data-state')).toBe('speaking')
  expect(wrapper.get('.message-user').text()).toBe('公开历史')
  expect(wrapper.find('.message-label, .message-avatar').exists()).toBe(false)
  expect(wrapper.find('.answer-text').text()).not.toContain('逐字显示')
  await finishTyping()
  expect(wrapper.find('.answer-text').text()).toBe('事实😀逐字显示')
  expect(wrapper.get('.message-assistant canvas').attributes('data-state')).toBe('idle')
  expect(wrapper.text()).not.toContain('处理过程')
  expect(wrapper.text()).toContain('第3页')
  expect(wrapper.find('.process-details').exists()).toBe(false)
  expect(wrapper.find('.message-actions').text()).toContain('连接完成')
})
it('finishes a long answer without a draft within 400ms of done', async () => {
  const text = '道路维护期间请从西门通行。'.repeat(50)
  mockStream(frame(1, 'sources', { sources: [] }) + frame(2, 'delta', { text }) + frame(3, 'done'))
  await ready(); await send()
  await vi.advanceTimersByTimeAsync(400)
  await flushPromises()
  expect(wrapper.find('.answer-text').text()).toBe(text)
  expect(wrapper.get('.message-assistant > .assistant-avatar canvas').attributes('data-state')).toBe('idle')
  expect(wrapper.find('.stop-button').exists()).toBe(false)
})
it('cancels a backend question whose create response arrives after the user stops', async () => {
  let resolveAsk
  api.connect.mockImplementation(() => new Promise(resolve => { resolveAsk = resolve }))
  await ready(); await send()
  await wrapper.find('.stop-button').trigger('click')
  resolveAsk({ id: 'late-id' }); await flushPromises()
  expect(api.disconnect).toHaveBeenCalledWith('late-id')
  expect(wrapper.text()).toContain('连接已断开，回应未接收完整')
})
it('stopping during the typewriter drains no further text and keeps the partial answer', async () => {
  mockStream(frame(1, 'delta', { text: '这是一段尚未完整显示的回答' }) + frame(2, 'done'))
  await ready(); await send(); await vi.advanceTimersByTimeAsync(40)
  const partial = wrapper.find('.answer-text > span').text()
  await wrapper.find('.stop-button').trigger('click'); await finishTyping()
  expect(wrapper.find('.answer-text').text()).toBe(partial)
  expect(wrapper.text()).toContain('连接已断开，回应未接收完整')
  expect(api.disconnect).not.toHaveBeenCalled() // done was already received
})
it('keeps prior messages and switches between page sessions without mixing answers', async () => {
  mockStream(frame(1, 'delta', { text: '历史回答' }) + frame(2, 'done'))
  await ready(); await send(); await finishTyping()
  await wrapper.find('.new-chat').trigger('click')
  expect(wrapper.findAll('.chat-message')).toHaveLength(0)
  expect(wrapper.findAll('.session-item')).toHaveLength(2)
  await wrapper.findAll('.session-item')[1].trigger('click')
  expect(wrapper.find('.answer-text').text()).toBe('历史回答')
})
it('marks an interrupted stream as incomplete and lets the user edit the question', async () => {
  mockStream(frame(1, 'delta', { text: '局部回答' }))
  await ready(); await send(); await finishTyping()
  expect(wrapper.find('.message-actions').text()).toContain('连接中断，请稍后重连')
  expect(wrapper.find('[role=alert]').text()).toContain('连接已中断')
  await wrapper.findAll('.message-actions button').find(b => b.text() === '重新编辑').trigger('click')
  expect(wrapper.find('textarea').element.value).toBe('公开历史')
})
it('blocks ineligible users and avoids Enter submission while composing Chinese text', async () => {
  api.capabilities.mockResolvedValue({ eligible: false })
  await ready()
  expect(wrapper.find('[data-testid=send]').attributes('disabled')).toBeDefined()
  expect(wrapper.text()).toContain('绑定手机号')
  await wrapper.find('form').trigger('submit'); expect(api.connect).not.toHaveBeenCalled()
  wrapper.unmount(); api.capabilities.mockResolvedValue({ eligible: true }); await ready()
  await wrapper.find('textarea').trigger('keydown', { key: 'Enter', isComposing: true })
  expect(api.connect).not.toHaveBeenCalled()
  await wrapper.find('textarea').trigger('keydown', { key: 'Enter', shiftKey: true })
  expect(api.connect).not.toHaveBeenCalled()
})

it('TC-INT-457 US-426 AC-450-02 failed next answer replaces prior partial-failure live status',async()=>{
  mockStream(frame(1,'delta',{text:'上一轮安全部分回答'})+frame(2,'done',{outcome:'PARTIAL_FAILURE'}))
  await ready();await send();await finishTyping()
  expect(wrapper.find('[role=status]').text()).toContain('部分失败')
  mockStream(frame(1,'error',{code:'PRIVACY_REJECTED',message:'回答未完成，请重新提问',state:'FAILED'}))
  await wrapper.find('textarea').setValue('下一轮问题');await send();await finishTyping()
  expect(wrapper.findAll('.message-actions').at(-1).text()).toContain('回应未完成')
  expect(wrapper.find('[role=status]').text()).not.toContain('部分失败')
  expect(wrapper.find('[role=status]').text()).toContain('未完成')
})

it('hides internal task steps and keeps the diagnostic id after review error',async()=>{
 const fact={version:1,request_id:'question-id',attempt:1,kind:'task',stage:'expert',task_id:'t1',expert:'case',skill:'case_knowledge',status:'COMPLETE',elapsed_ms:23}
 mockStream(frame(1,'process',fact)+frame(2,'error',{code:'PRIVACY_UNKNOWN_ENTITY',message:'回答未完成',diagnostic_id:'question-id'}))
 await ready();await send();await finishTyping()
 expect(wrapper.text()).not.toContain('案件专家');expect(wrapper.text()).not.toContain('处理过程')
 expect(wrapper.text()).toContain('回应未完成');expect(wrapper.text()).toContain('复制诊断编号')
})

it('shows a single thinking status line instead of the submitted notice', async () => {
  let resolveAsk
  api.connect.mockImplementation(() => new Promise(resolve => { resolveAsk = resolve }))
  mockStream(frame(1,'done'))
  await ready()
  await wrapper.find('form').trigger('submit')
  expect(wrapper.text()).not.toContain('问题已提交')
  expect(wrapper.findAll('.processing-status')).toHaveLength(1)
  expect(wrapper.find('.processing-status').text()).toContain('正在连接主脑')
  resolveAsk({ id: 'question-id' }); await finishTyping()
})

it('streams thinking and draft, then replaces the draft with the reviewed answer', async () => {
  mockStream(frame(1,'thinking',{text:'先核对材料'})+frame(2,'draft',{text:'未审查草稿'})+frame(3,'sources',{sources:[{source_id:'2:1',locator:'第3页'}]})+frame(4,'delta',{text:'正式答案'})+frame(5,'done'))
  await ready();await send();await finishTyping()
  expect(wrapper.find('.thinking-details').text()).toContain('已深度思考')
  expect(wrapper.find('.thinking-details').text()).toContain('先核对材料')
  expect(wrapper.find('.answer-text').text()).toBe('正式答案')
  expect(wrapper.text()).not.toContain('未审查草稿')
})

it('overwrites the delivered answer when the privacy review revises it', async () => {
  mockStream(frame(1,'sources',{sources:[]})+frame(2,'delta',{text:'张伟尚未判决'})+frame(3,'revision',{text:'张某尚未判决'})+frame(4,'done'))
  await ready();await send();await finishTyping()
  expect(wrapper.find('.answer-text').text()).toBe('张某尚未判决')
})

it('renders the first live draft before the response completes and does not replay reviewed text', async () => {
  let release, ended = false
  const reader = { read: vi.fn(() => ended ? Promise.resolve({done:true}) : new Promise(resolve => { release = resolve })), cancel: vi.fn(), releaseLock: vi.fn() }
  vi.stubGlobal('fetch', vi.fn(async () => ({ok:true,body:{getReader:()=>reader}})))
  await ready(); await send()
  release({done:false,value:new TextEncoder().encode(frame(1,'draft',{text:'正在生成中的回答'}))})
  await flushPromises()
  expect(wrapper.find('.answer-text').text()).toContain('正在')
  expect(wrapper.find('.stop-button').exists()).toBe(true)
  await vi.advanceTimersByTimeAsync(200)
  expect(wrapper.find('.answer-text').text()).toContain('生成中的回答')
  ended = true
  release({done:false,value:new TextEncoder().encode(frame(2,'sources',{sources:[]})+frame(3,'delta',{text:'正在生成中的回答'})+frame(4,'done'))})
  await flushPromises()
  expect(wrapper.find('.answer-text').text()).toBe('正在生成中的回答')
  expect(wrapper.find('.stop-button').exists()).toBe(false)
})

it('withdraws draft and thinking when generation fails', async () => {
  mockStream(frame(1,'thinking',{text:'思考内容'})+frame(2,'draft',{text:'未审查草稿'})+frame(3,'error',{code:'DEADLINE_EXCEEDED',message:'本次查询已超时'}))
  await ready();await send();await finishTyping()
  expect(wrapper.find('[role=alert]').text()).toContain('本次查询已超时')
  expect(wrapper.text()).not.toContain('未审查草稿')
  expect(wrapper.text()).not.toContain('思考内容')
})

it('keeps processing feedback after failure without model thinking', async () => {
  mockStream(frame(1,'process',{version:1,request_id:'question-id',attempt:1,kind:'stage',stage:'review',status:'RUNNING'})+frame(2,'error',{code:'OUTPUT_REJECTED_PRIVACY',message:'回答未完成'}))
  await ready(); await send(); await finishTyping()
  expect(wrapper.find('.processing-status').text()).toContain('复核回应')
  expect(wrapper.find('.thinking-details').exists()).toBe(false)
  expect(wrapper.text()).toContain('回应未完成')
})

it.each([
  ['OUTPUT_REJECTED_PRIVACY', '未通过核验'],
  ['OUTPUT_REVIEW_FAILED', '核验服务异常'],
  ['OUTPUT_REVIEW_SIZE', '请缩小提问范围']
])('explains %s and clears the draft indicator', async (code, explanation) => {
  mockStream(frame(1,'draft',{text:'旧版草稿'})+frame(2,'error',{code}))
  await ready(); await send(); await finishTyping()
  expect(wrapper.find('.message-actions').text()).toContain(explanation)
  expect(wrapper.find('.draft-note').exists()).toBe(false)
  expect(wrapper.text()).not.toContain('旧版草稿')
})

it('cycles the three batches and sends the selected question through the normal stream', async () => {
  mockStream(frame(1, 'delta', { text: '已查询' }) + frame(2, 'done'))
  await ready()
  const questions = new Set()
  for (let batch = 0; batch < 3; batch++) {
    const cards = wrapper.findAll('.query-grid button')
    expect(cards).toHaveLength(3)
    cards.forEach(card => questions.add(card.text()))
    await wrapper.get('.query-head button').trigger('click')
  }
  expect(questions.size).toBe(9)
  await wrapper.get('.query-grid button').trigger('click')
  await flushPromises()
  expect(api.connect).toHaveBeenCalledWith(expect.objectContaining({ inquiry: '最近业委会做了哪些事？' }))
  expect(wrapper.find('.topic-bar').exists()).toBe(false)
  await finishTyping()
  await wrapper.get('.new-chat').trigger('click')
  expect(wrapper.get('.query-grid').text()).toContain('最近业委会做了哪些事？')
})

it('offers topics only to eligible residents and submits the selected topic question', async () => {
  mockStream(frame(1, 'done'))
  await ready()
  await wrapper.findAll('.topic-bar button')[1].trigger('click')
  await wrapper.get('.topic-question').trigger('click')
  expect(api.connect).toHaveBeenCalledWith(expect.objectContaining({ inquiry: '上个月的公共收益有多少？' }))
  await finishTyping()
  wrapper.unmount()
  api.capabilities.mockResolvedValueOnce({ eligible: false })
  await ready()
  expect(wrapper.find('.topic-bar').exists()).toBe(false)
  expect(wrapper.find('.query-grid').exists()).toBe(false)
})
