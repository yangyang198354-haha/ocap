// GROUP_D：真实组件/HTTP封装，uni原生边界为桩；不是微信真机验收。
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { respondWith, requests, byText } from './helpers'
import SignaturePad from '../components/SignaturePad.vue'
import ApprovalSignature from '../components/ApprovalSignature.vue'
import SignatureManager from '../components/SignatureManager.vue'
import { openApprovalPdf } from '../utils/approvalPdf'

const drawing = { version: 1, width: 600, height: 240, strokes: [[[30, 40], [80, 90]]] }
const saved = { version: 'version-one', drawing, preview: 'data:image/png;base64,c2ln' }
const timeline = { id: 8, revision: 1, subject_title: '小程序签字测试', current_step_order: 2, can_decide: true }
const button = (w, text) => byText(w, 'button', text)
const confirm = async w => w.findAll('checkbox-group').at(-1).trigger('change', { detail: { value: ['confirm'] } })
beforeEach(() => {
  uni.setStorageSync('ocap_token', 'test-member-token')
  respondWith({ 'GET /approval/signature-template': saved, 'POST /approval/instances/8/decision': { ...timeline, status: 'APPROVED' },
    'PUT /approval/signature-template': { ...saved, version: 'version-two' }, 'DELETE /approval/signature-template': null })
  const context = Object.fromEntries(['clearRect', 'setFillStyle', 'fillRect', 'setStrokeStyle', 'setLineWidth', 'setLineCap', 'setLineJoin', 'beginPath', 'moveTo', 'lineTo', 'stroke', 'draw'].map(k => [k, vi.fn()]))
  uni.createCanvasContext = vi.fn(() => context)
  const query = { in: vi.fn(() => query), select: vi.fn(() => query), boundingClientRect: vi.fn(cb => { cb({ left: 10, top: 20, width: 300, height: 120 }); return query }), exec: vi.fn() }
  uni.createSelectorQuery = vi.fn(() => query)
})
afterEach(() => { for (const key of ['createCanvasContext', 'createSelectorQuery', 'downloadFile', 'openDocument']) delete uni[key] })

describe('unit 原生画布边界', () => {
  it('TC-UNIT-7401 / US382 / AC-382-02,04：真实touch事件等比归一化且清空', async () => {
    const w = mount(SignaturePad); await flushPromises()
    const canvas = w.find('canvas')
    await canvas.trigger('touchstart', { touches: [{ x: 15, y: 20 }] })
    await canvas.trigger('touchmove', { touches: [{ x: 50, y: 45 }] })
    await canvas.trigger('touchend', { changedTouches: [{ x: 50, y: 45 }] })
    expect(w.emitted('update:modelValue').at(-1)[0].strokes).toEqual([[[30, 40], [100, 90]]])
    expect(uni.createSelectorQuery).toHaveBeenCalledOnce()
    await button(w, '清空重写').trigger('click'); expect(w.emitted('update:modelValue').at(-1)[0]).toBeNull()
    w.unmount()
  })
})

describe('e2e 小程序签字确认事件旅程', () => {
  it('确认后追加笔画或清空签字，必须重新核对才能提交', async () => {
    const w = mount(ApprovalSignature, { props: { timeline, action: 'APPROVE' } })
    await flushPromises()
    const pad = w.getComponent(SignaturePad)
    pad.vm.$emit('update:modelValue', drawing)
    await confirm(w)
    const changed = { ...drawing, strokes: [...drawing.strokes, [[10, 20], [50, 20]]] }
    pad.vm.$emit('update:modelValue', changed)
    await button(w, '签字并确认通过').trigger('click')
    expect(requests().filter(r => r.method === 'POST')).toHaveLength(0)
    await confirm(w)
    await button(pad, '清空重写').trigger('click')
    expect(w.vm.confirmed).toBe(false)
    pad.vm.$emit('update:modelValue', changed)
    await confirm(w)
    await button(w, '签字并确认通过').trigger('click')
    await flushPromises()
    expect(requests().find(r => r.method === 'POST').data.drawing).toEqual(changed)
    w.unmount()
  })

  it('TC-E2E-7402 / US382/384 / AC-382-02,03,05、384-02：复用仍需本人确认，取消不post', async () => {
    const w = mount(ApprovalSignature, { props: { timeline, action: 'APPROVE' } }); await flushPromises()
    await button(w, '签字并确认通过').trigger('click')
    expect(requests().filter(r => r.method === 'POST')).toHaveLength(0)
    await button(w, '复用本人保存').trigger('click')
    await button(w, '签字并确认通过').trigger('click')
    expect(requests().filter(r => r.method === 'POST')).toHaveLength(0)
    await confirm(w); await button(w, '签字并确认通过').trigger('click'); await flushPromises()
    expect(requests().find(r => r.method === 'POST').data).toEqual({ action: 'APPROVE', comment: '',
      signature_confirmed: true, step_order: 2, template_version: 'version-one' })
    expect(w.emitted('done')).toHaveLength(1); w.unmount()
    const cancel = mount(ApprovalSignature, { props: { timeline, action: 'REJECT' } }); await flushPromises()
    const posts = requests().filter(r => r.method === 'POST').length
    await button(cancel, '取消').trigger('click'); expect(cancel.emitted('cancel')).toHaveLength(1)
    expect(requests().filter(r => r.method === 'POST')).toHaveLength(posts); cancel.unmount()
  })
  it('TC-E2E-7403 / US384 / AC-384-01,03：手写默认不保存；切换后保存勾选可见状态一致', async () => {
    const w = mount(ApprovalSignature, { props: { timeline, action: 'REJECT' } }); await flushPromises()
    w.findComponent(SignaturePad).vm.$emit('update:modelValue', drawing); await flushPromises(); await confirm(w)
    await button(w, '签字并确认拒绝').trigger('click'); await flushPromises()
    expect(requests().some(r => r.method === 'POST')).toBe(false)
    expect(w.text()).toContain('请填写拒绝原因')
    await w.find('textarea').setValue('凭证不全')
    await button(w, '签字并确认拒绝').trigger('click'); await flushPromises()
    expect(requests().find(r => r.method === 'POST').data).toMatchObject({ drawing, save_signature: false, action: 'REJECT', comment: '凭证不全' })
    await w.findAll('checkbox-group')[0].trigger('change', { detail: { value: ['save'] } })
    await button(w, '复用本人保存').trigger('click'); await button(w, '本次手写').trigger('click')
    expect(w.findAll('checkbox')[0].attributes('checked')).toBe('true'); w.unmount()
  })
  it('TC-E2E-7404 / US382 / AC-382-06：网络结果不明保留字迹与意见并刷新不重发', async () => {
    uni.request.mockImplementation(({ method, success, fail }) => {
      if (method === 'GET') success({ statusCode: 200, data: saved })
      else fail({ errMsg: 'network offline' })
    })
    const w = mount(ApprovalSignature, { props: { timeline, action: 'APPROVE' } }); await flushPromises()
    w.findComponent(SignaturePad).vm.$emit('update:modelValue', drawing)
    await w.find('textarea').setValue('保留意见'); await confirm(w)
    await button(w, '签字并确认通过').trigger('click'); await flushPromises()
    expect(requests().filter(r => r.method === 'POST')).toHaveLength(1)
    expect(w.findComponent(SignaturePad).props('modelValue')).toEqual(drawing)
    expect(w.find('textarea').element.value).toBe('保留意见')
    expect(w.emitted('refresh')).toHaveLength(1); expect(w.emitted('done')).toBeUndefined(); w.unmount()
  })
})

describe('integration 模板及认证文件', () => {
  it('TC-INT-7410 / US384 / AC-384-04,05：管理替换与删除携真实版本', async () => {
    uni.showModal.mockImplementation(({ success }) => success({ confirm: true }))
    const w = mount(SignatureManager); await flushPromises()
    await button(w, '重新手写并替换').trigger('click')
    w.findComponent(SignaturePad).vm.$emit('update:modelValue', drawing); await flushPromises()
    await button(w, '保存本人签字').trigger('click'); await flushPromises()
    expect(requests().find(r => r.method === 'PUT').data).toEqual({ drawing, expected_version: 'version-one' })
    await button(w, '删除保存的签字').trigger('click'); await flushPromises()
    expect(requests().find(r => r.method === 'DELETE').data).toEqual({ expected_version: 'version-two' })
    expect(w.text()).toContain('尚未保存'); w.unmount()
  })
  it('TC-INT-7411 / US386/387 / AC-386-01、387-03：认证200后打开PDF并提供文件菜单', async () => {
    uni.downloadFile = vi.fn(({ success }) => success({ statusCode: 200, tempFilePath: 'local-test.pdf' }))
    uni.openDocument = vi.fn(({ success }) => success({}))
    await openApprovalPdf(8)
    expect(uni.downloadFile.mock.calls[0][0]).toMatchObject({ url: '/api/v1/approval/instances/8/pdf', header: { Authorization: 'Bearer test-member-token' } })
    expect(uni.openDocument.mock.calls[0][0]).toMatchObject({ filePath: 'local-test.pdf', fileType: 'pdf', showMenu: true })
    expect(uni.showToast).not.toHaveBeenCalled()
  })
  it('TC-INT-7412 / US386 / AC-386-04,05：403下载拒绝与打开失败不可显示成功', async () => {
    uni.downloadFile = vi.fn(({ success }) => success({ statusCode: 403, tempFilePath: 'error.json' }))
    uni.openDocument = vi.fn()
    await expect(openApprovalPdf(8)).rejects.toThrow('无权下载'); expect(uni.openDocument).not.toHaveBeenCalled()
    uni.downloadFile.mockImplementation(({ success }) => success({ statusCode: 200, tempFilePath: 'test.pdf' }))
    uni.openDocument.mockImplementation(({ fail }) => fail({}))
    await expect(openApprovalPdf(8)).rejects.toThrow('PDF打开失败')
  })
})
