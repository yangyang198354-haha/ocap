// GROUP_D：unit / integration / e2e 替代为真实Vue事件+实际API封装，HTTP是边界桩。
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ElementPlus, { ElMessageBox } from 'element-plus'
const clients = vi.hoisted(() => ({
  http: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn(), patch: vi.fn() },
  adminHttp: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn(), patch: vi.fn() }
}))
vi.mock('@/shared/http', () => clients)
import SignaturePad from '@/shared/SignaturePad.vue'
import ApprovalSignature from '@/portal/ApprovalSignature.vue'
import SignatureManager from '@/portal/SignatureManager.vue'
import ApprovalTimeline from '@/portal/ApprovalTimeline.vue'
import { downloadApprovalPdf } from '@/shared/approvalPdf'

const drawing = { version: 1, width: 600, height: 240, strokes: [[[30, 40], [80, 90]]] }
const saved = { version: 'version-one', drawing, preview: 'data:image/png;base64,c2ln' }
const timeline = { id: 8, revision: 1, subject_title: '本次测试单', current_step_order: 2, can_decide: true,
  status: 'PENDING', steps: [], actions: [], has_signatures: true }
const mountComponent = (component, props = {}) => mount(component, { props, global: { plugins: [ElementPlus] } })
const button = (w, text) => w.findAll('button').find(b => b.text().includes(text))
const confirm = async w => { await w.findAll('input[type="checkbox"]').at(-1).setValue(true) }
function pointer(canvas, type, x, y) {
  const event = new MouseEvent(type, { clientX: x, clientY: y, button: 0, bubbles: true, cancelable: true })
  Object.defineProperty(event, 'pointerId', { value: 1 }); canvas.element.dispatchEvent(event)
}
beforeEach(() => {
  vi.clearAllMocks()
  const context = Object.fromEntries(['clearRect', 'fillRect', 'beginPath', 'moveTo', 'lineTo', 'stroke'].map(k => [k, vi.fn()]))
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(context)
  clients.http.get.mockImplementation(async url => url === '/approval/signature-template' ? saved : structuredClone(timeline))
  clients.adminHttp.get.mockResolvedValue(new Blob(['%PDF-test'], { type: 'application/pdf' }))
  clients.http.post.mockResolvedValue({ ...timeline, status: 'APPROVED' })
})
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals() })

describe('unit 签字画布', () => {
  it('TC-UNIT-7301 / US382 / AC-382-04：真实指针事件归一化、清空重写与禁用', async () => {
    const w = mountComponent(SignaturePad), canvas = w.find('canvas')
    vi.spyOn(canvas.element, 'getBoundingClientRect').mockReturnValue({ left: 10, top: 20, width: 300, height: 120 })
    pointer(canvas, 'pointerdown', 25, 40); pointer(canvas, 'pointermove', 60, 65); pointer(canvas, 'pointerup', 60, 65)
    await flushPromises()
    expect(w.emitted('update:modelValue').at(-1)[0].strokes).toEqual([[[30, 40], [100, 90]]])
    await button(w, '清空重写').trigger('click')
    expect(w.emitted('update:modelValue').at(-1)[0]).toBeNull()
    await w.setProps({ disabled: true }); pointer(canvas, 'pointerdown', 25, 40); pointer(canvas, 'pointermove', 60, 65); pointer(canvas, 'pointerup', 60, 65)
    expect(w.emitted('update:modelValue').at(-1)[0]).toBeNull(); w.unmount()
  })
})

describe('e2e 两端确认的Web事件旅程', () => {
  it('TC-E2E-7302 / US382/384 / AC-382-01,03,05、384-02：空白或未确认不提交，取消无post', async () => {
    const w = mountComponent(ApprovalSignature, { instanceId: 8, action: 'APPROVE' }); await flushPromises()
    await button(w, '确认通过').trigger('click'); expect(clients.http.post).not.toHaveBeenCalled()
    await button(w, '使用本人保存').trigger('click'); expect(clients.http.post).not.toHaveBeenCalled()
    await button(w, '确认通过').trigger('click'); expect(clients.http.post).not.toHaveBeenCalled()
    await button(w, '取消').trigger('click'); expect(w.emitted('cancel')).toHaveLength(1)
    expect(clients.http.post).not.toHaveBeenCalled(); w.unmount()
  })
  it('TC-E2E-7303 / US384/385 / AC-384-02、385-03,05：复用明确确认携真实当前步及拒绝动作', async () => {
    const w = mountComponent(ApprovalSignature, { instanceId: 8, action: 'REJECT' }); await flushPromises()
    await button(w, '使用本人保存').trigger('click'); await confirm(w)
    await button(w, '确认拒绝').trigger('click'); await flushPromises()
    expect(clients.http.post).toHaveBeenCalledWith('/approval/instances/8/decision', {
      action: 'REJECT', comment: '', signature_confirmed: true, step_order: 2, template_version: 'version-one'
    }); expect(w.emitted('done')).toHaveLength(1); w.unmount()
  })
  it('TC-E2E-7304 / US382/384 / AC-382-06、384-01,03：手写默认不保存、失败保留字迹与意见', async () => {
    clients.http.post.mockRejectedValue(Object.assign(new Error('保存失败'), { status: 400 }))
    const w = mountComponent(ApprovalSignature, { instanceId: 8, action: 'APPROVE' }); await flushPromises()
    w.findComponent(SignaturePad).vm.$emit('update:modelValue', drawing)
    await w.find('textarea').setValue('保留审批意见'); await confirm(w)
    await button(w, '确认通过').trigger('click'); await flushPromises()
    expect(clients.http.post.mock.calls[0][1]).toMatchObject({ drawing, save_signature: false, comment: '保留审批意见' })
    expect(w.findComponent(SignaturePad).props('modelValue')).toEqual(drawing)
    expect(w.find('textarea').element.value).toBe('保留审批意见'); expect(w.emitted('done')).toBeUndefined()
    expect(w.text()).toContain('保存失败'); expect(clients.http.post).toHaveBeenCalledTimes(1); w.unmount()
  })
  it('TC-E2E-7305 / US382 / AC-382-06：结果不明刷新记录，不自动重试', async () => {
    clients.http.post.mockRejectedValue(new Error('网络断开'))
    const w = mountComponent(ApprovalSignature, { instanceId: 8, action: 'APPROVE' }); await flushPromises()
    await button(w, '使用本人保存').trigger('click'); await confirm(w)
    await button(w, '确认通过').trigger('click'); await flushPromises()
    expect(clients.http.post).toHaveBeenCalledTimes(1)
    expect(clients.http.get.mock.calls.filter(([url]) => url === '/approval/instances/8')).toHaveLength(2)
    expect(w.text()).toContain('不会自动重试'); expect(w.findAll('input[type="checkbox"]').at(-1).element.checked).toBe(false); w.unmount()
  })
})

describe('integration 模板管理、时间线、认证文件', () => {
  it('TC-INT-7310 / US384 / AC-384-04,05：个人管理替换与删除携版本，UI说明历史不变', async () => {
    clients.http.put.mockResolvedValue({ ...saved, version: 'version-two' }); clients.http.delete.mockResolvedValue(null)
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm')
    const w = mountComponent(SignatureManager); await flushPromises()
    await button(w, '重新手写并替换').trigger('click'); w.findComponent(SignaturePad).vm.$emit('update:modelValue', drawing)
    await flushPromises(); await button(w, '保存本人的签字').trigger('click'); await flushPromises()
    expect(clients.http.put).toHaveBeenCalledWith('/approval/signature-template', { drawing, expected_version: 'version-one' })
    await button(w, '删除保存的签字').trigger('click'); await flushPromises()
    expect(clients.http.delete).toHaveBeenCalledWith('/approval/signature-template', { data: { expected_version: 'version-two' } })
    expect(w.text()).toContain('尚未保存'); expect(w.text()).toContain('不会修改已签单据'); w.unmount()
  })
  it('TC-INT-7311 / US383/388 / AC-383-01、388-01：显示旧未采集与新签字', async () => {
    clients.http.get.mockResolvedValue({ ...timeline, steps: [{ order: 1, name: '初审', approvers: [], actions: [
      { actor_label: '旧审批人', action: 'APPROVE', signature_status: 'LEGACY_UNSIGNED' },
      { actor_label: '新审批人', action: 'REJECT', signature_preview: saved.preview, signature_status: 'SIGNED' }
    ] }] })
    const w = mountComponent(ApprovalTimeline, { instanceId: 8 }); await flushPromises()
    expect(w.text()).toContain('历史记录未采集签字'); expect(w.find('.handwritten-signature').attributes('src')).toBe(saved.preview)
    expect(button(w, '下载签字审批单 PDF')).toBeDefined(); w.unmount()
  })
  it('TC-INT-7312 / US386/387 / AC-386-01、387-01：管理员Blob下载不使用普通客户端', async () => {
    const create = vi.fn(() => 'blob:signature-qa'); const revoke = vi.fn()
    vi.stubGlobal('URL', Object.assign(class {}, { createObjectURL: create, revokeObjectURL: revoke }))
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    await downloadApprovalPdf(8, { admin: true })
    expect(clients.adminHttp.get).toHaveBeenCalledWith('/approval/instances/8/pdf', { responseType: 'blob', timeout: 120000 })
    expect(clients.http.get).not.toHaveBeenCalled(); expect(create).toHaveBeenCalledOnce()
  })
  it('TC-INT-7313 / US386 / AC-386-05：错误Blob不得标下载成功', async () => {
    clients.http.get.mockResolvedValue(new Blob(['{"message":"无权下载"}'], { type: 'application/json' }))
    vi.stubGlobal('URL', Object.assign(class {}, { createObjectURL: vi.fn() }))
    await expect(downloadApprovalPdf(8)).rejects.toThrow()
    expect(URL.createObjectURL).not.toHaveBeenCalled()
  })
  it('TC-INT-7314 / US387 / AC-387-01：打印窗口真实调用但不宣称已打印', async () => {
    const popup = { location: {}, addEventListener: vi.fn(), print: vi.fn(), close: vi.fn(), closed: false }
    vi.spyOn(window, 'open').mockReturnValue(popup)
    vi.spyOn(window, 'setInterval').mockReturnValue(1)
    vi.stubGlobal('URL', Object.assign(class {}, { createObjectURL: vi.fn(() => 'blob:signature-print'), revokeObjectURL: vi.fn() }))
    clients.http.get.mockResolvedValue(new Blob(['%PDF-test'], { type: 'application/pdf' }))
    await downloadApprovalPdf(8, { print: true })
    expect(popup.location.href).toBe('blob:signature-print'); popup.addEventListener.mock.calls[0][1]()
    expect(popup.print).toHaveBeenCalledOnce()
  })
})
