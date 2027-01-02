import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage } from './helpers'
import Login from '@/portal/Login.vue'
import Register from '@/portal/Register.vue'
import ForgotPassword from '@/portal/ForgotPassword.vue'
import AdminLogin from '@/admin/AdminLogin.vue'
import { PRIVACY_SECTIONS, PRIVACY_VERSION } from '@/portal/me/privacyContent'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)

beforeEach(() => {
  vi.clearAllMocks()
  mocked.http.get.mockResolvedValue({})
  HTMLDialogElement.prototype.showModal = function () { this.open = true }
  HTMLDialogElement.prototype.close = function () { this.open = false; this.dispatchEvent(new Event('close')) }
})
afterEach(() => {
  delete HTMLDialogElement.prototype.showModal
  delete HTMLDialogElement.prototype.close
  vi.unstubAllGlobals()
})

it.each([
  ['电脑登录', Login, true, '.desktop-privacy'],
  ['手机登录', Login, false, '.login-gate'],
  ['手机登录表单', Login, false, '#portal-sms-login'],
  ['电脑注册', Register, true, '.auth-form-card'],
  ['手机找回密码', ForgotPassword, false, '.auth-form-card'],
  ['电脑找回密码', ForgotPassword, true, '.auth-form-card'],
  ['管理员登录', AdminLogin, true, '.admin-privacy']
])('%s 可匿名阅读和关闭同一份《隐私保护》，不提交表单', async (_, component, wide, selector) => {
  vi.stubGlobal('matchMedia', () => ({ matches: wide }))
  const { wrapper } = await mountPage(component)
  try {
    if (selector === '#portal-sms-login') await wrapper.get('.login-gate .el-button').trigger('click')
    const trigger = wrapper.get(selector + ' .privacy-link')
    expect(trigger.text()).toContain('《隐私保护》')
    expect(trigger.attributes('type')).toBe('button')
    await trigger.trigger('click')
    await flushPromises()
    const dialog = wrapper.get('dialog.privacy-reader')
    expect(dialog.element.open).toBe(true)
    expect(dialog.get('h2').text()).toBe('隐私保护')
    expect(dialog.get('small').text()).toContain(PRIVACY_VERSION)
    expect(dialog.findAll('h3').map(x => x.text())).toEqual(PRIVACY_SECTIONS.map(s => s.title))
    expect(dialog.findAll('p').map(x => x.text())).toEqual(PRIVACY_SECTIONS.map(s => s.text))
    await dialog.get('.reader-close').trigger('click')
    expect(wrapper.find('dialog.privacy-reader').exists()).toBe(false)
    if (component === Login) expect(wrapper.vm.agreed).toBe(false)
    expect(mocked.http.post).not.toHaveBeenCalled()
    expect(mocked.adminHttp.post).not.toHaveBeenCalled()
  } finally { wrapper.unmount() }
})
