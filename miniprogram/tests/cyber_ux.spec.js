import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import Cyber from '../pages/cyber/index.vue'
import { runLifecycle, triggerPageHook } from './stubs/uni-app'
import { answerBlocks, sourcePath, sessionGroups } from '../utils/cyberPresentation'

const service = vi.hoisted(() => ({
  cyberCapabilities:vi.fn(), cyberSession:vi.fn(), cyberAsk:vi.fn(), cyberCancel:vi.fn(),
  cyberSessions:vi.fn(), cyberRename:vi.fn(), cyberRemove:vi.fn(), transcribe:vi.fn(), report:vi.fn()
}))
vi.mock('../utils/api', () => ({ api:service, cyberTranscribe:service.transcribe }))
let wrapper
const button = label => wrapper.findAll('button').find(b => b.text() === label)
const tap = async label => { await button(label).trigger('click'); await flushPromises() }
const icon = async label => { await wrapper.find('[aria-label="'+label+'"]').trigger('click'); await flushPromises() }
async function open(turn) {
  if (turn) {
    uni.setStorageSync('ocap_cyber_current:7', { session:'s' })
    service.cyberSession.mockResolvedValue({ id:'s', messages:[{id:'q',state:'COMPLETE',question:'原问题',...turn}] })
  }
  wrapper = mount(Cyber, { global:{stubs:{ThemeRoot:{template:'<div><slot /></div>'}}} })
  await runLifecycle()
  await flushPromises()
}
beforeEach(() => {
  setActivePinia(createPinia())
  vi.clearAllMocks()
  service.cyberCapabilities.mockResolvedValue({ eligible:true, user_id:7, notice_version:'v1' })
})
afterEach(() => { wrapper?.unmount(); delete uni.getRecorderManager })

it.each(['bento','neon','terminal'])('%s shows the black hole and leaves the title plain', async theme => {
  uni.setStorageSync('ocap_theme',theme)
  await open()
  expect(wrapper.get('.nav-title').text()).toBe('赛博宇宙')
  expect(wrapper.get('.cyber-greeting').text()).toBe('在赛博宇宙，洞悉身边事')
  expect(wrapper.get('.intro .desc').text()).toBe('一笔支出，流向何处？一项决议，因何而起？线索就藏在小区档案里。')
  expect(wrapper.get('textarea').attributes('placeholder')).toBe('此刻，你想探寻什么？')
  expect(wrapper.get('button[aria-label="连接"]').text()).toBe('连接')
  expect(wrapper.get('.disclaimer').text()).toBe('请结合原始资料核实主脑回应')
  expect(wrapper.find('.nav image').exists()).toBe(false)
  expect(wrapper.get('.skin-'+theme+' canvas.cyber-orb').attributes('data-state')).toBe('idle')
  expect(wrapper.find('image[src*="maple"]').exists()).toBe(false)
  const first = wrapper.get('.queries').text()
  await wrapper.get('.queries .link').trigger('click')
  expect(wrapper.get('.queries').text()).not.toBe(first)
  await wrapper.findAll('.pill')[1].trigger('click')
  expect(wrapper.text()).toContain('本月有哪些支出')
})

it('routes pending residents to their applications and hides the composer',async () => {
  service.cyberCapabilities.mockResolvedValue({ eligible:false, gate:'RESIDENT_PENDING' })
  await open()
  expect(wrapper.find('textarea').exists()).toBe(false)
  expect(wrapper.get('.gate .desc').text()).toBe('申请通过后即可在赛博宇宙冥想。')
  expect(wrapper.find('.intro canvas.cyber-orb').exists()).toBe(true)
  await tap('查看申请')
  expect(uni.navigateTo).toHaveBeenCalledWith({ url:'/pages/units/index?view=mine' })
  expect(service.cyberSession).not.toHaveBeenCalled()
})

it('switches the visible page between stored dialogue and the charging universe', async () => {
  vi.useFakeTimers()
  try {
    await open({text:'历史回答'})
    expect(wrapper.text()).toContain('历史回答')
    service.cyberCapabilities.mockResolvedValue({enabled:false,eligible:false,gate:'DISABLED',user_id:7})
    await vi.advanceTimersByTimeAsync(10000); await flushPromises()
    expect(wrapper.text()).toBe('赛博宇宙充能中')
    expect(wrapper.find('.nav, .conversation, .dock, .mask').exists()).toBe(false)
    expect(wrapper.find('.charging-orb canvas').exists()).toBe(true)
    await wrapper.get('.charging-orb canvas').trigger('click')
    for (let i=0;i<4;i++) await wrapper.get('.charging-orb').trigger('click')
    expect(service.cyberAsk).not.toHaveBeenCalled()
    service.cyberCapabilities.mockResolvedValue({enabled:true,eligible:true,user_id:7})
    await vi.advanceTimersByTimeAsync(10000); await flushPromises()
    expect(wrapper.text()).toContain('历史回答')
    expect(wrapper.find('textarea').exists()).toBe(true)
  } finally { wrapper?.unmount(); wrapper = null; vi.useRealTimers() }
})

function microphone() {
  const native = { onStop:fn=>{native.stopped=fn},onError:vi.fn(),start:vi.fn(),stop:vi.fn() }
  uni.getRecorderManager=()=>native
  return native
}
it('appends speech for confirmation, allowing edits before sending',async () => {
  const mic = microphone()
  await open()
  await wrapper.get('textarea').setValue('已有草稿')
  await icon('语音输入')
  await tap('完成')
  service.transcribe.mockResolvedValue({text:'公共收益'})
  await mic.stopped({tempFilePath:'test.mp3'})
  await flushPromises()
  expect(wrapper.get('textarea').element.value).toBe('已有草稿 公共收益')
  expect(service.cyberAsk).not.toHaveBeenCalled()
  service.cyberAsk.mockRejectedValue(new Error('服务繁忙'))
  await wrapper.get('textarea').setValue('改过的问题')
  await tap('连接')
  expect(service.cyberAsk).toHaveBeenCalledWith(expect.objectContaining({question:'改过的问题'}))
  expect(wrapper.text()).toContain('服务繁忙')
  await tap('调整问题')
  expect(wrapper.get('textarea').element.value).toBe('改过的问题')
})
it('discards cancelled recordings and late transcripts after leaving', async () => {
  const mic = microphone()
  await open()
  await icon('语音输入')
  await tap('取消')
  await mic.stopped({tempFilePath:'discard.mp3'})
  expect(service.transcribe).not.toHaveBeenCalled()
  let finish
  service.transcribe.mockImplementation(()=>new Promise(resolve=>{finish=resolve}))
  await icon('语音输入')
  const pending = mic.stopped({tempFilePath:'late.mp3'})
  await triggerPageHook('hide')
  finish({text:'已离开'})
  await pending
  expect(service.cyberAsk).not.toHaveBeenCalled()
  expect(wrapper.text()).not.toContain('已离开')
})
it('opens only allowed local source routes, shows OCR cautions and preserves the answer',async () => {
  await open({text:'**已核对** [1]',outcome:'ANSWERED',sources:[{title:'费用公示',url:'/info/42',images:[{}]}]})
  await wrapper.get('.cite').trigger('click')
  expect(wrapper.text()).toContain('OCR')
  await tap('查看原文')
  expect(uni.navigateTo).toHaveBeenCalledWith({url:'/pages/info/detail?id=42'})
  expect(sourcePath({url:'/resolutions/22'})).toBe('/pages/resolutions/detail?id=22')
  expect(sourcePath({url:'/info/42?redirect=elsewhere'})).toBe('')
  expect(wrapper.text()).toContain('已核对')
})
it('keeps a clarification attached to its original question and session', async () => {
  await open({question:'公共收益是多少？',text:'请补充时间范围',outcome:'CLARIFY'})
  service.cyberAsk.mockRejectedValue(new Error('请稍后重试'))
  await wrapper.findAll('.suggestions button')[1].trigger('click')
  expect(service.cyberAsk).toHaveBeenCalledWith(expect.objectContaining({session_id:'s',question:'公共收益是多少？（时间范围为上个月）'}))
})
it('uses the complete cited report period and opens real ledger details',async () => {
  service.report.mockResolvedValue({year:2025,period_type:'QUARTER',quarter:3,total_income:'80.00',total_expense:'90.00',balance:'-10.00'})
  await open({text:'本期支出情况',outcome:'ANSWERED',sources:[{kind:'finance_summary',source_id:'biz:finance_summary:27:v1'}]})
  expect(service.report).toHaveBeenCalledWith('27')
  expect(wrapper.get('.report').text()).toContain('第 3 季度')
  expect(wrapper.get('.metrics').text()).toContain('-10.00')
  await wrapper.get('.report').trigger('click')
  await flushPromises()
  expect(wrapper.get('.report-detail').text()).toContain('收支明细')
})
it('does not combine overlapping periods or expose revoked sources',async () => {
  const source = {kind:'finance_summary',source_id:'biz:finance_summary:27:v1'}
  await open({text:'两份报表',outcome:'ANSWERED',sources:[source,{...source,source_id:'biz:finance_summary:28:v1'}]})
  expect(service.report).not.toHaveBeenCalled()
  expect(wrapper.find('.metrics').exists()).toBe(false)
})
it('manages history through the server and clears the current thread after removal', async () => {
  const row = {id:'s',title:'原标题',updated_at:new Date().toISOString()}
  service.cyberSessions.mockResolvedValue({items:[row],has_more:false})
  await open({text:'之前的回答',outcome:'ANSWERED'})
  await icon('历史冥想')
  await icon('管理冥想')
  await tap('重命名')
  await wrapper.get('input').setValue('新的冥想名称')
  await tap('保存')
  expect(service.cyberRename).toHaveBeenCalledWith('s','新的冥想名称')
  await icon('管理冥想')
  await tap('删除冥想')
  expect(service.cyberRemove).not.toHaveBeenCalled()
  await tap('确认删除')
  expect(service.cyberRemove).toHaveBeenCalledWith('s')
  expect(uni.getStorageSync('ocap_cyber_current:7')).toBe('')
  expect(wrapper.text()).not.toContain('之前的回答')
})
it('formats tabular evidence, preserves unknown citations and groups by calendar days', () => {
  const rows = answerBlocks('|收入|支出|\n|---|---|\n|20|10|\n[2]',[])
  expect(rows[0].rows[1]).toEqual(['20','10'])
  expect(rows[1].parts).toEqual([{value:'[2]'}])
  const list = [{title:'历史',updated_at:'2025-01-31T23:59:00'}]
  expect(sessionGroups(list,'历',new Date(2025,1,1))[0].name).toBe('昨天')
})
