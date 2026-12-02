import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, respondWith, requests, byText } from './helpers'
import Login from '../pages/login/index.vue'
import Privacy from '../pages/privacy/index.vue'
import { PRIVACY_URL, PRIVACY_VERSION } from '../utils/privacy'
import { getToken, isRememberedSession, REMEMBER_UNTIL_KEY } from '../utils/http'
import { useAuthStore } from '../store/auth'

const me = { profile: { id: 1, nickname: '用户' }, identities: { labels: ['游客'] } }
describe('小程序登录同意与记住我', () => {
  it('默认两个选项都未勾选；未同意时不发起任何登录或验证码请求', async () => {
    const { wrapper } = await mountPage(Login, { token: '' })
    expect(wrapper.vm.rememberMe).toBe(false)
    expect(wrapper.vm.privacyAgreed).toBe(false)
    expect(wrapper.findAll('checkbox')).toHaveLength(2)
    await wrapper.vm.send()
    await wrapper.vm.loginCode()
    await wrapper.vm.loginPassword()
    wrapper.vm.loginWechat()
    expect(uni.login).not.toHaveBeenCalled()
    expect(requests()).toHaveLength(0)
    expect(uni.showToast).toHaveBeenCalledWith(expect.objectContaining({ title: '请阅读并同意《隐私保护指引》' }))
    wrapper.unmount()
  })

  it('点击指引不等于勾选同意，指引无需登录即可阅读', async () => {
    const { wrapper } = await mountPage(Login, { token: '' })
    await wrapper.find('.login-privacy-link').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: PRIVACY_URL })
    expect(wrapper.vm.privacyAgreed).toBe(false)
    wrapper.unmount()
    const { wrapper: policy } = await mountPage(Privacy, { token: '' })
    expect(policy.text()).toContain(PRIVACY_VERSION)
    expect(policy.text()).toContain('查看、更正与注销')
    expect(requests()).toHaveLength(0)
    await byText(policy, 'button', '返回').trigger('click')
    expect(uni.navigateBack).toHaveBeenCalledWith({ delta: 1 })
    policy.unmount()
  })

  it('原生 checkbox-group 变更驱动勾选；微信登录携带同意和 15 天选项', async () => {
    respondWith({ 'POST /auth/wechat/miniapp': { token: 'remembered' }, 'GET /me': me,
      'GET /me/theme': { theme: 'bento' } })
    uni.login.mockImplementation(({ success }) => success({ code: 'wx-login' }))
    const { wrapper } = await mountPage(Login, { token: '' })
    const groups = wrapper.findAll('checkbox-group')
    await groups[0].trigger('change', { detail: { value: ['remember'] } })
    await groups[1].trigger('change', { detail: { value: ['privacy'] } })
    wrapper.vm.loginWechat()
    await flushPromises()
    expect(requests().find(r => r.path === '/auth/wechat/miniapp').data).toEqual({
      code: 'wx-login', client: 'miniapp', remember_me: true,
      privacy_agreed: true, privacy_version: PRIVACY_VERSION
    })
    expect(isRememberedSession()).toBe(true)
    expect(Number(uni.getStorageSync(REMEMBER_UNTIL_KEY)) - Date.now()).toBeGreaterThan(14.99 * 86400000)
    useAuthStore().clear()
    expect(getToken()).toBe('')
    expect(isRememberedSession()).toBe(false)
    wrapper.unmount()
  })

  it('重新打开时验证已有会话后进入首页；15 天到期清除本机令牌', async () => {
    respondWith({ 'GET /me': me, 'GET /me/theme': { theme: 'bento' } })
    uni.setStorageSync('ocap_token', 'remembered')
    uni.setStorageSync(REMEMBER_UNTIL_KEY, Date.now() + 10000)
    const { wrapper } = await mountPage(Login, { token: 'remembered' })
    expect(uni.reLaunch).toHaveBeenCalledWith({ url: '/pages/index/index' })
    expect(requests().some(r => r.path.startsWith('/auth/login'))).toBe(false)
    uni.setStorageSync(REMEMBER_UNTIL_KEY, Date.now() - 1)
    expect(getToken()).toBe('')
    expect(uni.getStorageSync(REMEMBER_UNTIL_KEY)).toBe('')
    wrapper.unmount()
  })

  it('未勾选记住我时不保存免登录标记', async () => {
    respondWith({ 'POST /auth/login/password': { token: 'normal' }, 'GET /me': me,
      'GET /me/theme': { theme: 'bento' } })
    const { wrapper } = await mountPage(Login, { token: '' })
    wrapper.vm.privacyAgreed = true
    wrapper.vm.identifier = 'user'
    wrapper.vm.password = 'Pass12345'
    await wrapper.vm.loginPassword()
    expect(requests().find(r => r.path === '/auth/login/password').data.remember_me).toBe(false)
    expect(isRememberedSession()).toBe(false)
    wrapper.unmount()
  })
})
