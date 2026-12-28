// TC-WEB-031~033：Web 登录页（US-006）挂载与提交（真实 Login.vue + 真实 api.js + 真实 store，仅 mock HTTP 层）
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)

import { ElMessage } from 'element-plus'
import { mountPage } from './helpers.js'
import Login from '@/portal/Login.vue'
import { useAuthStore } from '@/stores/auth'

const { http } = mocked

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  sessionStorage.clear()
  document.body.innerHTML = ''
  // 未配置微信开放平台：登录页挂载时取参数失败，入口隐藏
  http.get.mockRejectedValue(new Error('WECHAT_UNAVAILABLE'))
})

describe('Web 手机号登录（US-006）', () => {
  it('TC-WEB-031 验证码登录：发码 POST /auth/codes {purpose:LOGIN}；POST /auth/login/code {phone,code,remember_me}；保存令牌（AC-006-01）', async () => {
    http.post.mockImplementation(async (url) => {
      if (url === '/auth/codes') return {}
      if (url === '/auth/login/code') return { token: 'WEB-TOKEN', user: { id: 9 }, is_new: false }
      throw new Error(`未预期的请求 ${url}`)
    })
    const { wrapper } = await mountPage(Login)
    const smsForm = wrapper.get('#portal-sms-login')
    expect(smsForm.text()).toContain('15 天内自动登录')
    expect(smsForm.get('input[name="phone"]').attributes('autocomplete')).toBe('tel')
    expect(smsForm.get('input[name="sms_code"]').attributes('autocomplete')).toBe('one-time-code')
    expect(smsForm.get('input[name="sms_code"]').element.value).toBe('')
    expect(wrapper.find('input[type="password"]').exists()).toBe(false)
    wrapper.vm.form.phone = '13800000001'
    await wrapper.vm.sendCode()
    expect(http.post).toHaveBeenCalledWith('/auth/codes', {
      target: '13800000001', purpose: 'LOGIN', target_type: 'PHONE'
    })
    wrapper.vm.form.code = '123456'
    wrapper.vm.form.remember = true
    await smsForm.get('.login-options input').setValue(true)
    await wrapper.vm.loginCode()
    await flushPromises()
    expect(http.post).toHaveBeenCalledWith('/auth/login/code', {
      phone: '13800000001', code: '123456', remember_me: true
    })
    expect(useAuthStore().token).toBe('WEB-TOKEN')
    expect(localStorage.getItem('ocap_token')).toBe('WEB-TOKEN')
  })

  it('TC-WEB-032 密码登录：POST /auth/login/password {identifier,password,remember_me}；成功保存令牌（AC-006-02）', async () => {
    http.post.mockResolvedValue({ token: 'PWD-TOKEN', user: { id: 3 }, is_new: false })
    const { wrapper } = await mountPage(Login)
    await wrapper.get('#tab-password').trigger('click')
    expect(wrapper.find('#portal-sms-code').exists()).toBe(false)
    const passwordForm = wrapper.get('#portal-password-login')
    expect(passwordForm.text()).toContain('15 天内自动登录')
    const identifier = passwordForm.get('input[autocomplete="username"]')
    const password = passwordForm.get('input[autocomplete="current-password"]')
    expect(passwordForm.get('button[type="submit"]').text()).toBe('登录')
    // 模拟只更新原生控件、未触发 Vue 输入事件的浏览器填充。
    identifier.element.value = '13800000002'
    password.element.value = 'Ocap2026pass'
    await passwordForm.get('.login-options input').setValue(true)
    await passwordForm.trigger('submit')
    await flushPromises()
    expect(http.post).toHaveBeenCalledWith('/auth/login/password', {
      identifier: '13800000002', password: 'Ocap2026pass', remember_me: false
    })
    expect(useAuthStore().token).toBe('PWD-TOKEN')
  })

  it('TC-WEB-033 登录失败：界面提示后端返回的统一文案；锁定时附“N 秒后重试”；不保存令牌（AC-006-03/04）', async () => {
    const spy = vi.spyOn(ElMessage, 'error').mockImplementation(() => {})
    const uniform = '账号或密码错误；若从未设置过密码，请使用验证码登录'
    http.post.mockRejectedValueOnce({ code: 'LOGIN_FAILED', message: uniform })
    const { wrapper } = await mountPage(Login)
    wrapper.vm.form.identifier = '13800000003'
    wrapper.vm.form.password = 'whatever'
    wrapper.vm.agreed = true
    await wrapper.vm.loginPassword()
    await flushPromises()
    expect(spy).toHaveBeenLastCalledWith(uniform)
    http.post.mockRejectedValueOnce({ code: 'LOGIN_LOCKED', message: '登录失败次数过多，请稍后再试', details: { retry_after: 900 } })
    wrapper.vm.agreed = true
    await wrapper.vm.loginPassword()
    await flushPromises()
    expect(spy).toHaveBeenLastCalledWith('登录失败次数过多，请稍后再试（900 秒后重试）')
    expect(useAuthStore().token).toBeFalsy()
    expect(localStorage.getItem('ocap_token')).toBeNull()
    spy.mockRestore()
  })
})

describe('登录页按屏宽切换', () => {
  it('手机不请求微信配置，密码面板共用勾选状态并校验隐私确认', async () => {
    vi.stubGlobal('matchMedia', () => ({ matches: false }))
    const warning = vi.spyOn(ElMessage, 'warning').mockImplementation(() => {})
    const { wrapper } = await mountPage(Login)
    try {
      expect(http.get.mock.calls.some(([url]) => url === '/auth/wechat/web/params')).toBe(false)
      expect(wrapper.find('a[href*="qrconnect"]').exists()).toBe(false)
      const sheet = wrapper.get('dialog.login-fields').element
      sheet.showModal = () => { sheet.open = true }
      sheet.close = () => { sheet.open = false }
      await wrapper.get('.login-alternatives button').trigger('click')
      expect(sheet.open).toBe(true)
      await wrapper.get('#portal-password-login').trigger('submit')
      expect(warning).toHaveBeenCalled()
      expect(http.post).not.toHaveBeenCalled()
      await wrapper.get('.login-fields .login-options input').setValue(true)
      await wrapper.get('.login-close').trigger('click')
      expect(sheet.open).toBe(false)
      expect(wrapper.get('.login-gate .login-options input').element.checked).toBe(true)
      await wrapper.get('.login-gate .el-button').trigger('click')
      expect(wrapper.find('#portal-sms-login').exists()).toBe(true)
    } finally {
      wrapper.unmount()
      warning.mockRestore()
      vi.unstubAllGlobals()
    }
  })

  it('桌面使用后端返回的扫码配置和对应主题的独立配图', async () => {
    vi.stubGlobal('matchMedia', () => ({ matches: true }))
    http.get.mockResolvedValueOnce({ appid: 'web', redirect_uri: 'https://example.org/callback', state: 'state' })
    const { wrapper } = await mountPage(Login)
    try {
      await flushPromises()
      expect(wrapper.get('a[href*="qrconnect"]').attributes('href')).toContain('redirect_uri=https%3A%2F%2Fexample.org%2Fcallback')
      expect(wrapper.get('picture source').attributes('srcset')).toContain('/desktop/')
      expect(wrapper.get('#portal-sms-login').text()).toContain('记住登录状态 15 天')
      expect(wrapper.get('.login-tag').text()).toBe('科技驱动社区发展')
      expect(wrapper.find('dialog').exists()).toBe(false)
    } finally {
      wrapper.unmount()
      vi.unstubAllGlobals()
    }
  })
})
