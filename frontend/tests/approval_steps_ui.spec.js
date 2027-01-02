// GROUP_D：多步审批前端界面（ocap_approval_flow）。只 mock '@/shared/api'，其余真实组件。
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

const mocked = vi.hoisted(() => ({
  admin: {
    flows: vi.fn(),
    createFlow: vi.fn(),
    updateFlow: vi.fn(),
    deleteFlow: vi.fn(),
    users: vi.fn()
  },
  approvalApi: {
    tasks: vi.fn(),
    decide: vi.fn(),
    instance: vi.fn(),
    signatureTemplate: vi.fn()
  }
}))
vi.mock('@/shared/api', () => mocked)

import { mountPage } from './helpers.js'
import AdminFlows from '@/admin/AdminFlows.vue'
import StepsEditor from '@/admin/parts/StepsEditor.vue'
import ApprovalTimeline from '@/portal/ApprovalTimeline.vue'
import Tasks from '@/portal/Tasks.vue'

const { admin, approvalApi } = mocked
const flush = async () => {
  await flushPromises()
  await new Promise((r) => setTimeout(r, 0))
  await flushPromises()
}

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.removeItem('admin.flows.audit')
  document.body.innerHTML = ''
})

describe('StepsEditor（US-311 / AC-316-01、AC-325-01）', () => {
  it('TC-UNIT-1301 / AC-316-01：按顺序展示步骤名称与策略', async () => {
    const { wrapper } = await mountPage(StepsEditor, {
      props: {
        steps: [
          { name: '财务初审', strategy: 'ANY', approvers: [] },
          { name: '主任终审', strategy: 'ALL', approvers: [] }
        ]
      }
    })
    const text = wrapper.text()
    expect(text).toContain('第 1 步')
    expect(text).toContain('第 2 步')
    const values = wrapper.findAll('input').map((i) => i.element.value)
    expect(values).toContain('财务初审')
    expect(values).toContain('主任终审')
  })

  it('TC-UNIT-1302 / AC-325-01：下移发出 move 事件', async () => {
    const { wrapper } = await mountPage(StepsEditor, {
      props: { steps: [{ name: 'A', strategy: 'ANY', approvers: [] }, { name: 'B', strategy: 'ANY', approvers: [] }] }
    })
    const down = wrapper.findAll('button').find((b) => b.text().includes('下移'))
    await down.trigger('click')
    expect(wrapper.emitted('move')[0]).toEqual([0, 1])
  })
})

describe('AdminFlows 步骤配置（US-311 / AC-316-01、AC-318-01）', () => {
  it('TC-UNIT-1303 / AC-316-01：展示步骤数并提交嵌套 steps', async () => {
    admin.flows.mockResolvedValue({
      count: 1, members:[{id:2, display_name:'业主乙',phone:'13800000002',eligible:true}],
      results: [{
        id: 9, name: '两步流程', scope: 'RESOLUTION', mode: 'DESIGNATED', is_active: true, step_count: 2,
        steps: [
          { order: 1, name: '初审', strategy: 'ANY', approvers: [{ id: 2, display_name: '业主乙' }] },
          { order: 2, name: '终审', strategy: 'ALL', approvers: [{ id: 3, display_name: '业主丙' }] }
        ]
      }]
    })
    admin.createFlow.mockResolvedValue({ id: 10 })
    const { wrapper } = await mountPage(AdminFlows)
    await flush()
    expect(wrapper.text()).toContain('两步流程')

    const createButton = wrapper.findAll('button').find((b) => b.text().includes('新建流程'))
    await createButton.trigger('click')
    await flush()
    const addButton = [...document.querySelectorAll('button')].find((b) => b.textContent.includes('添加步骤'))
    expect(addButton).toBeTruthy()
    addButton.click()
    await flush()

    const setValue = async (el, value) => {
      el.value = value
      el.dispatchEvent(new Event('input', { bubbles: true }))
    }
    const nameInput = document.querySelector('.flow-drawer input[placeholder="流程名称"]')
    const stepInputs = [...document.querySelectorAll('.flow-drawer input[placeholder^="步骤名称"]')]
    await setValue(nameInput, '新流程')
    await setValue(stepInputs[0], '初审')
    await setValue(stepInputs[1], '终审')
    const drawer = document.querySelector('.flow-drawer')
    const primary = () => drawer.querySelector('.buttons .el-button--primary').click()
    primary()
    await flush()
    expect(admin.createFlow).not.toHaveBeenCalled()
    drawer.querySelector('.candidates button').click()
    await flush()
    drawer.querySelectorAll('.step .summary')[1].click()
    await flush()
    drawer.querySelector('.candidates button').click()
    await flush()
    primary()
    await flush()
    expect(drawer.textContent).toContain('保存前核对')
    primary()
    await flush()
    expect(admin.createFlow).toHaveBeenCalledTimes(1)
    const payload = admin.createFlow.mock.calls[0][0]
    expect(payload.name).toBe('新流程')
    expect(payload.steps).toHaveLength(2)
    expect(payload.steps.map((s) => s.name)).toEqual(['初审', '终审'])
    expect(payload.steps.map(s => s.approver_ids)).toEqual([[2],[2]])
  })

  it('详情弹窗展示步骤序号（回归：不能丢 order）', async () => {
    admin.flows.mockResolvedValue({
      count: 1,
      results: [{
        id: 9, name: '两步流程', scope: 'RESOLUTION', mode: 'DESIGNATED', is_active: true, step_count: 2,
        steps: [
          { order: 1, name: '初审', strategy: 'ANY', approvers: [{ id: 2, display_name: '业主乙' }] },
          { order: 2, name: '终审', strategy: 'ALL', approvers: [{ id: 3, display_name: '业主丙' }] }
        ]
      }]
    })
    const { wrapper } = await mountPage(AdminFlows)
    await flush()
    const detailButton = wrapper.findAll('button').find((b) => b.text().includes('管理'))
    await detailButton.trigger('click')
    await flush()
    const text = document.body.textContent
    expect(text).toContain('第 1 步')
    expect(text).toContain('第 2 步')
  })
})

describe('审批流程管理', () => {
  const user = { id: 7, phone: '13800000007', account_no: 'A007', display_name: '委员甲', eligible: true }
  const flow = {
    id: 20, name: '报销流程', version: 'v1', is_active: false, scope: 'EXPENSE', mode: 'DESIGNATED',
    usage_count: 3, pending_count: 1, steps: [{ name: '核对', strategy: 'ANY', approvers: [user] }]
  }
  const data = { count: 1, members: [user], results: [flow] }
  const drawer = () => document.querySelector('.flow-drawer')
  async function click(text) {
    const button = [...drawer().querySelectorAll('button')].find(b => b.textContent.includes(text))
    button.click()
    await flush()
  }
  async function open() {
    admin.flows.mockResolvedValue(data)
    const { wrapper } = await mountPage(AdminFlows)
    await flush()
    await wrapper.get('.name').trigger('click')
    await flush()
    return wrapper
  }
  it('按电话跨页查找，切换待核对后忽略旧请求，重置筛选时保留核对视图', async () => {
    admin.flows.mockResolvedValue({ ...data, count: 22 })
    const { wrapper } = await mountPage(AdminFlows)
    await flush()
    await wrapper.get('.btn-next').trigger('click')
    await flush()
    expect(admin.flows).toHaveBeenLastCalledWith({ bucket: 'all', page: 2, page_size: 20 })
    let resolve
    admin.flows.mockReturnValueOnce(new Promise(done => { resolve = done }))
    const input = wrapper.get('.quick input')
    await input.setValue(' 13800000007 ')
    await input.trigger('keyup.enter')
    admin.flows.mockResolvedValueOnce({ count: 0, results: [] })
    await wrapper.findAll('.quality button')[3].trigger('click')
    await flush()
    expect(admin.flows).toHaveBeenLastCalledWith({ bucket: 'review', q: user.phone, page: 1, page_size: 20 })
    resolve(data)
    await flush()
    expect(wrapper.text()).toContain('没有符合条件')
    await wrapper.findAll('.modes button')[1].trigger('click')
    await wrapper.get('.reset').trigger('click')
    await flush()
    expect(admin.flows).toHaveBeenLastCalledWith({ bucket: 'all', page: 1, page_size: 20 })
    expect(wrapper.get('.timeline').text()).toContain('委员甲')
    expect(localStorage.getItem('admin.flows.audit')).toBe('true')
  })
  it('详情展示完整电话、财务回避和引用保护，复制仅提交新配置', async () => {
    await open()
    expect(drawer().textContent).toContain(user.phone)
    expect(drawer().textContent).toContain('该成员本人发起时将无法提交')
    expect(drawer().querySelector('.delete').disabled).toBe(true)
    await click('复制')
    await click('预览并核对')
    expect(drawer().textContent).toContain('不继承原流程')
    await click('确认保存')
    expect(admin.createFlow).toHaveBeenCalledWith({
      name: '报销流程（副本）', scope: 'EXPENSE', mode: 'DESIGNATED',
      steps: [{ name: '核对', strategy: 'ANY', approver_ids: [7] }]
    })
    expect(admin.updateFlow).not.toHaveBeenCalled()
  })
  it('取消恢复原人员，保存带版本，冲突时保留对比且禁止覆盖', async () => {
    await open()
    await click('编辑')
    await click('移除')
    await click('预览并核对')
    expect(drawer().querySelector('.step.open [role=alert]').textContent).toContain('请至少选择一名')
    await click('取消编辑')
    expect(drawer().textContent).toContain(user.phone)
    await click('编辑')
    const input = drawer().querySelector('input[placeholder="流程名称"]')
    input.value = '新报销'
    input.dispatchEvent(new Event('input', { bubbles: true }))
    await flush()
    await click('预览并核对')
    expect(drawer().textContent).toContain('原 · 报销流程')
    admin.updateFlow.mockRejectedValueOnce({ code: 'FLOW_CHANGED', message: '请重新载入' })
    await click('确认保存')
    expect(admin.updateFlow).toHaveBeenCalledWith(20, expect.objectContaining({ expected_version: 'v1', name: '新报销' }))
    expect(drawer().textContent).toContain('请重新载入')
    expect(drawer().querySelector('.buttons .el-button--primary').disabled).toBe(true)
    await click('返回列表并刷新')
    expect(admin.flows).toHaveBeenCalledTimes(2)
  })
})

describe('ApprovalTimeline（US-317 / AC-328-01、AC-328-03）', () => {
  it('TC-INT-1304 / AC-328-01：展示步骤、审批人与备注', async () => {
    approvalApi.instance.mockResolvedValue({
      id: 5, subject_title: '加装电梯', status: 'PENDING', current_step_order: 2,
      submitted_at: '2026-11-22T10:00:00+08:00',
      submitter: { id: 1, display_name: '业主甲', avatar_url: null },
      steps: [
        {
          order: 1, name: '财务初审', strategy: 'ANY', status: 'APPROVED',
          reached_at: '2026-11-22T10:00:00+08:00',
          approvers: [{ id: 2, display_name: '业主乙', avatar_url: null }],
          actions: [{ actor_id: 2, actor_label: '业主乙', action: 'APPROVE', comment: '同意', acted_at: '2026-11-22T10:05:00+08:00' }]
        },
        { order: 2, name: '主任终审', strategy: 'ALL', status: 'ACTIVE', reached_at: null, approvers: [{ id: 3, display_name: '业主丙', avatar_url: null }], actions: [] }
      ]
    })
    const { wrapper } = await mountPage(ApprovalTimeline, { props: { instanceId: 5 } })
    await flush()
    await flush()
    const text = wrapper.text()
    expect(text).toContain('提交人：业主甲')
    expect(text).toContain('业主乙')
    expect(text).toContain('业主丙')
    expect(text).toContain('财务初审')
    expect(text).toContain('第 1 步')
    expect(text).toContain('已通过')
    expect(text).toContain('备注：同意')
    expect(text).toContain('主任终审')
    expect(text).toContain('未开始')
  })
})

describe('Tasks（US-313 / AC-322-01、AC-332-02）', () => {
  it('TC-INT-1305 / AC-322-01：待办显示当前步骤并可带备注提交', async () => {
    approvalApi.tasks.mockResolvedValue({
      count: 1, page: 1, page_size: 20,
      results: [{
        instance_id: 7, scope: 'EXPENSE', subject_title: '报销单',
        submitter: { id: 9, display_name: '业主丁', avatar_url: null }, submitter_label: '业主丁',
        submitted_at: '2026-11-22T10:00:00+08:00',
        step_order: 1, step_name: '财务初审', step_strategy: 'ANY'
      }]
    })
    approvalApi.decide.mockResolvedValue({})
    approvalApi.instance.mockResolvedValue({ id: 7, subject_title: '报销单', revision: 1, current_step_order: 1, can_decide: true })
    approvalApi.signatureTemplate.mockResolvedValue({ version: 'test-template', preview: 'data:image/png;base64,', drawing: null })
    const { wrapper } = await mountPage(Tasks)
    await flush()
    expect(wrapper.text()).toContain('财务初审')
    expect(wrapper.text()).toContain('或签')
    expect(wrapper.text()).toContain('提交人：业主丁')

    const approve = wrapper.findAll('button').find((b) => b.text().includes('同意'))
    await approve.trigger('click')
    await flush()
    const textarea = document.querySelector('.el-dialog textarea')
    textarea.value = '票据齐全'
    textarea.dispatchEvent(new Event('input', { bubbles: true }))
    const reuse = [...document.querySelectorAll('.el-dialog button')].find((b) => b.textContent.includes('使用本人保存的签字'))
    reuse.click()
    await flush()
    const confirmed = [...document.querySelectorAll('.el-dialog input[type=checkbox]')].at(-1)
    confirmed.click()
    const confirm = [...document.querySelectorAll('.el-dialog button')].find((b) => b.textContent.trim() === '确认通过')
    confirm.click()
    await flush()
    expect(approvalApi.decide).toHaveBeenCalledWith(7, 'APPROVE', '票据齐全', {
      signature_confirmed: true, step_order: 1, template_version: 'test-template'
    })
  })
})
