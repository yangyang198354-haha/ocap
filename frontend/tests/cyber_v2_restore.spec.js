import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {mount,flushPromises} from '@vue/test-utils'
import Cyber from '../src/portal/Cyber.vue'
const api=vi.hoisted(()=>({capabilities:vi.fn(),meditation:vi.fn(),createMeditation:vi.fn()}))
vi.mock('../src/shared/api',()=>({cyberApi:api}))
let wrapper
beforeEach(()=>{localStorage.clear();vi.clearAllMocks();api.capabilities.mockResolvedValue({eligible:true,user_id:440});localStorage.setItem('ocap_cyber_current:440',JSON.stringify({session:'s440'}));api.meditation.mockResolvedValue({id:'s440',rounds:[{id:'q440',inquiry:'历史案件',text:'第一轮受保护文本',state:'COMPLETE',outcome:'ANSWERED',sources:[{source_id:'1:1',locator:'第1页'}],last_seq:3}]})})
afterEach(()=>{wrapper?.unmount();localStorage.clear();vi.unstubAllGlobals()})
it('TC-INT-454 US-424 AC-448-01 restores server text and sources after refresh',async()=>{wrapper=mount(Cyber);await flushPromises();expect(api.meditation).toHaveBeenCalledWith('s440');expect(wrapper.text()).toContain('第一轮受保护文本');expect(wrapper.text()).toContain('第1页');expect(wrapper.text()).toContain('连接完成')})
it('TC-INT-455 US-424 AC-448-02 clears another user cache and persists selected server session',async()=>{
localStorage.setItem('ocap_cyber_current:441',JSON.stringify({session:'other'}));api.createMeditation.mockResolvedValue({id:'new440'});wrapper=mount(Cyber);await flushPromises();expect(localStorage.getItem('ocap_cyber_current:441')).toBeNull();await wrapper.find('.new-chat').trigger('click');await flushPromises();expect(JSON.parse(localStorage.getItem('ocap_cyber_current:440')).session).toBe('new440');await wrapper.findAll('.session-item')[1].trigger('click');expect(JSON.parse(localStorage.getItem('ocap_cyber_current:440')).session).toBe('s440')
})

it('paginates older turns, keeps the visible anchor and ignores overlap', async () => {
  const turn = (id, inquiry) => ({ id, inquiry, text: '答复', state: 'COMPLETE', outcome: 'ANSWERED' })
  api.meditation.mockResolvedValueOnce({ id: 's440', rounds: [turn('new', '最新问题')], next_before: 'new' })
    .mockRejectedValueOnce(new Error('暂时无法加载'))
    .mockResolvedValueOnce({ id: 's440', rounds: [turn('new', '最新问题'), turn('old', '更早问题')], next_before: null })
  wrapper = mount(Cyber)
  await flushPromises()
  const area = wrapper.find('.chat-messages').element
  const anchor = wrapper.find('.chat-message').element
  const rect = vi.spyOn(anchor, 'getBoundingClientRect').mockReturnValueOnce({ top: 15 }).mockReturnValueOnce({ top: 65 })
  area.scrollTop = 10
  await wrapper.find('.older-turns').trigger('click')
  await flushPromises()
  expect(wrapper.text()).toContain('暂时无法加载')
  await wrapper.find('.older-turns').trigger('click')
  await flushPromises()
  expect(api.meditation).toHaveBeenLastCalledWith('s440', { before: 'new' })
  expect(wrapper.findAll('.message-user').map(row => row.text().replace(/^我你/, ''))).toEqual(['更早问题', '最新问题'])
  expect(area.scrollTop).toBe(60)
  expect(wrapper.find('.older-turns').exists()).toBe(false)
  rect.mockRestore()
})
