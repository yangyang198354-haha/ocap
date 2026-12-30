import { afterEach, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage } from './helpers'
import MapleId from '@/portal/me/MapleId.vue'
import { meApi } from '@/shared/api'

vi.mock('@/shared/api', () => ({ meApi:{ checkMapleId:vi.fn(), updateMapleId:vi.fn(), sendCode:vi.fn() } }))
let wrapper
const profile = { maple_id:'resident_1', phone:'138****0000' }

async function open(overrides = {}) {
  wrapper = (await mountPage(MapleId, { props:{ profile:{ ...profile,...overrides } } })).wrapper
}
afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
  vi.clearAllMocks()
})

it('红枫号修改需要可用性检查、手机验证和二次确认', async ({ onTestFinished }) => {
  const proto = HTMLDialogElement.prototype
  const { showModal, close } = proto
  onTestFinished(() => { Object.assign(proto, { showModal, close }) })
  proto.showModal = vi.fn()
  proto.close = vi.fn()
  await open()
  await wrapper.get('.id-row button:last-child').trigger('click')
  vi.useFakeTimers()
  meApi.checkMapleId.mockResolvedValue({ available:true })
  meApi.updateMapleId.mockResolvedValue({ maple_id:'new_id' })
  await wrapper.get('dialog input').setValue('New_ID')
  await vi.advanceTimersByTimeAsync(400)
  expect(meApi.checkMapleId).toHaveBeenCalledWith('new_id')
  await wrapper.get('form .id-row button').trigger('click')
  expect(meApi.sendCode).toHaveBeenCalledWith('MAPLE_CHANGE')
  await wrapper.findAll('dialog input')[1].setValue('123456')
  await wrapper.get('form').trigger('submit')
  expect(wrapper.text()).toContain('原红枫号将失效')
  expect(meApi.updateMapleId).not.toHaveBeenCalled()
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(meApi.updateMapleId).toHaveBeenCalledWith('new_id','123456')
  expect(wrapper.emitted('saved')[0]).toEqual([{ maple_id:'new_id' }])
})

it('锁定期内显示可修改日期并保留复制入口', async () => {
  await open({ maple_edit_after:'2099-01-01T00:00:00+08:00' })
  expect(wrapper.text()).toContain('2099-01-01 起可再次修改')
  expect(wrapper.findAll('button').map(b => b.text())).toEqual(['复制'])
})
