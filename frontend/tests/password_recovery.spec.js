import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)
import { mountPage } from './helpers'
import ForgotPassword from '@/portal/ForgotPassword.vue'
import Login from '@/portal/Login.vue'

beforeEach(() => {
  vi.clearAllMocks()
  mocked.http.post.mockReset()
  mocked.http.get.mockRejectedValue(new Error('unconfigured'))
})
describe('邮箱仅用于找回密码', () => {
  it('登录页仅保留验证码和密码 Tab，并提供忘记密码入口', async () => {
    const { wrapper } = await mountPage(Login)
    expect(wrapper.findAll('[role="tab"]').map(t => t.text())).toEqual(['验证码', '密码'])
    expect(wrapper.find('a[href="/forgot-password"]').text()).toBe('忘记密码')
    wrapper.unmount()
  })
  it('使用 PASSWORD_RESET 验证码重置密码，成功后返回登录，不直接登录', async () => {
    mocked.http.post.mockResolvedValue({ resend_after: 60 })
    const { wrapper } = await mountPage(ForgotPassword)
    await wrapper.find('#recovery-email').setValue('owner@example.com')
    await wrapper.findAll('button').find(b => b.text() === '获取验证码').trigger('click')
    await flushPromises()
    expect(mocked.http.post).toHaveBeenCalledWith('/auth/codes', {
      target: 'owner@example.com', purpose: 'PASSWORD_RESET', target_type: 'EMAIL'
    })
    await wrapper.find('#recovery-code').setValue('123456')
    await wrapper.find('#recovery-password').setValue('Recovered12345')
    await wrapper.find('#recovery-confirm').setValue('Recovered12345')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(mocked.http.post).toHaveBeenCalledWith('/auth/password/reset', {
      email: 'owner@example.com', code: '123456', password: 'Recovered12345', confirm_password: 'Recovered12345'
    })
    expect(wrapper.text()).toContain('密码已重置')
    expect(wrapper.find('a[href="/login"]').exists()).toBe(true)
    wrapper.unmount()
  })
})
