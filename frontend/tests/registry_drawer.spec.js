import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { DOMWrapper, flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import RegistryDrawer from '@/admin/RegistryDrawer.vue'

const mocked = await vi.hoisted(async () => (await import('./http.mock.js')).createHttpMock())
vi.mock('@/shared/http', () => mocked)
const confirm = vi.hoisted(() => vi.fn())
vi.mock('@/shared/confirm', () => ({ confirmDanger: confirm }))

const unit = {
  id: 7, specific_part: '1栋101号', building: '1', unit_no: '', floor: '', room: '101',
  unit_type: null, area: null, owners: [{ id: 1, name: '甲', phones: ['13800000001', '13800000002'] }]
}
const url = '/admin/registry/units/7'
const { adminHttp } = mocked
let wrapper
const body = new DOMWrapper(document.body)
const button = label => body.findAll('button').find(b => b.text() === label)
const click = async label => {
  await button(label).trigger('click')
  await flushPromises()
}

beforeEach(() => {
  vi.clearAllMocks()
  wrapper = mount(RegistryDrawer, { global: { plugins: [ElementPlus] }, attachTo: document.body })
})
afterEach(() => {
  wrapper.unmount()
  document.body.innerHTML = ''
})

describe('清册详情与保存', () => {
  it('详情显示每个完整号码，取消删除不发送请求', async () => {
    wrapper.vm.show(unit, true)
    await flushPromises()
    expect(body.findAll('.numbers span').map(n => n.text())).toEqual(unit.owners[0].phones)
    confirm.mockResolvedValueOnce(false)
    await click('删除专有部分')
    expect(confirm).toHaveBeenCalledWith('deleteUnit', { name: unit.specific_part })
    expect(adminHttp.delete).not.toHaveBeenCalled()
    expect(wrapper.emitted('changed')).toBeUndefined()
  })

  it('历史记录允许仅维护业主，保存失败保留草稿，重试单次提交完整名单', async () => {
    wrapper.vm.show(unit)
    await flushPromises()
    await click('＋ 添加业主')
    const second = body.findAll('.owner')[1]
    await second.find('input').setValue('乙')
    await second.find('textarea').setValue('13900000001；13900000002,13900000003')
    adminHttp.patch.mockRejectedValueOnce(new Error('保存失败')).mockResolvedValueOnce({})
    await click('保存')
    expect(body.find('[role="alert"]').text()).toBe('保存失败')
    expect(wrapper.emitted('changed')).toBeUndefined()
    await click('保存')
    expect(adminHttp.patch).toHaveBeenLastCalledWith(url, {
      building: '1', unit_no: '', floor: '', room: '101',
      owners: [unit.owners[0], { name: '乙', phones: ['13900000001', '13900000002', '13900000003'] }]
    })
    expect(adminHttp.put).not.toHaveBeenCalled()
    expect(wrapper.emitted('changed')).toHaveLength(1)
  })

  it('车位缺少面积时阻止保存，修改面积不重写业主', async () => {
    wrapper.vm.show({ ...unit, unit_type: 'PARKING' })
    await flushPromises()
    await click('保存')
    expect(adminHttp.patch).not.toHaveBeenCalled()
    await body.find('input[aria-label="面积（㎡）"]').setValue('12.50')
    await click('保存')
    expect(adminHttp.patch).toHaveBeenCalledWith(url, {
      building: '1', unit_no: '', floor: '', room: '101', unit_type: 'PARKING', area: '12.50'
    })
  })
})
