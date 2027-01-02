import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, respondWith, requests, byText } from './helpers'
import Login from '../pages/login/index.vue'
import Auth from '../pages/auth/index.vue'
import manifest from '../manifest.json'
import Privacy from '../pages/privacy/index.vue'
import { PRIVACY_URL, PRIVACY_VERSION } from '../utils/privacy'
import { getToken, isRememberedSession, REMEMBER_UNTIL_KEY } from '../utils/http'
import { useAuthStore } from '../store/auth'

const me = { profile: { id: 1, nickname: '用户' }, identities: { labels: ['游客'] } }
describe('小程序登录同意与记住我', () => {
  it.each(['register', 'reset'])('%s 页面品牌只显示赛博红枫', async mode => {
    const { wrapper } = await mountPage(Auth, { token: '', query: { mode } })
    if (mode === 'register') expect(uni.reLaunch).toHaveBeenCalledWith({ url: '/pages/login/index?mode=register' })
    else expect(wrapper.get('.ui-heading').text()).toBe('找回密码')
    expect(wrapper.get('.wb-note').text()).toBe('赛博红枫')
    expect(wrapper.text()).not.toContain('红枫岭')
    wrapper.unmount()
  })

  it('开发者工具运行的 AppID 与构建配置不一致时提示并停止取码', async () => {
    const { wrapper } = await mountPage(Login, { token: '' })
    wrapper.vm.privacyAgreed = true
    uni.getAccountInfoSync = () => ({ miniProgram: { appId: 'wxwrong0000', envVersion: 'develop' } })
    try {
      await wrapper.vm.loginWechat()
      expect(uni.showModal).toHaveBeenCalledWith(expect.objectContaining({
        title: '小程序 AppID 不匹配',
        content: expect.stringContaining(manifest['mp-weixin'].appid.slice(-4))
      }))
      expect(uni.login).not.toHaveBeenCalled()
      expect(uni.request).not.toHaveBeenCalled()
    } finally {
      delete uni.getAccountInfoSync
    }
  })
  it.each(['trial', 'release', undefined])('环境 %s 不显示开发配置提示，交由服务端验证凭证', async (envVersion) => {
    const { wrapper } = await mountPage(Login, { token: '' })
    wrapper.vm.privacyAgreed = true
    uni.getAccountInfoSync = () => ({ miniProgram: { appId: 'wxwrong0000', envVersion } })
    uni.login.mockImplementationOnce(({ success }) => success({ code: 'wx-login' }))
    respondWith({ 'POST /auth/wechat/miniapp': { token: 'fresh' }, 'GET /me': me,
      'GET /me/theme': { theme: 'bento' } })
    try {
      await wrapper.vm.loginWechat()
      expect(uni.showModal).not.toHaveBeenCalled()
      expect(uni.login).toHaveBeenCalledTimes(1)
      expect(requests().filter(r => r.path === '/auth/wechat/miniapp')).toHaveLength(1)
      expect(getToken()).toBe('fresh')
    } finally {
      delete uni.getAccountInfoSync
      wrapper.unmount()
    }
  })

  it('微信凭证失效时只换取一次新码，连续点击只启动一次登录', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const { wrapper } = await mountPage(Login, { token: '' })
    wrapper.vm.privacyAgreed = true
    uni.login.mockImplementationOnce(({ success }) => success({ code: 'old' }))
      .mockImplementationOnce(({ success }) => success({ code: 'new' }))
    respondWith({ 'POST /auth/wechat/miniapp': { token: 'fresh' }, 'GET /me': me,
      'GET /me/theme': { theme: 'bento' } })
    uni.request.mockImplementationOnce(({ success }) => success({
      statusCode: 400, data: { code: 'WECHAT_CODE_INVALID', message: '微信服务暂不可用' }
    }))
    await Promise.all([wrapper.vm.loginWechat(), wrapper.vm.loginWechat()])
    expect(requests().filter(r => r.path === '/auth/wechat/miniapp').map(r => r.data.code))
      .toEqual(['old', 'new'])
    expect(uni.login).toHaveBeenCalledTimes(2)
    expect(getToken()).toBe('fresh')
    expect(warn.mock.calls.filter(([label]) => label === '[微信登录] WECHAT_CODE_INVALID'))
      .toEqual([['[微信登录] WECHAT_CODE_INVALID', { stage: 'code2session', attempt: 1 }]])
    warn.mockRestore()
    expect(wrapper.vm.wechatBusy).toBe(false)
  })

  it.each([
    ['', 'WECHAT_CODE_INVALID', 0, 1],
    ['first', 'PRIVACY_CONSENT_REQUIRED', 1, 1],
    ['same', 'WECHAT_CODE_INVALID', 1, 2],
    ['first', 'WECHAT_CODE_INVALID', 2, 2]
  ])('微信凭证 %s，响应 %s 时限制请求次数为 %i', async (code, error, posts, logins) => {
    const { wrapper } = await mountPage(Login, { token: '' })
    wrapper.vm.privacyAgreed = true
    uni.login.mockImplementationOnce(({ success }) => success({ code }))
      .mockImplementation(({ success }) => success({ code: 'same' }))
    uni.request.mockImplementation(({ success }) => success({ statusCode: 400, data: { code: error } }))
    await wrapper.vm.loginWechat()
    if (error === 'PRIVACY_CONSENT_REQUIRED') {
      expect(uni.showToast).toHaveBeenCalledWith(expect.objectContaining({ title: '请先阅读并同意《隐私保护》' }))
    }
    expect(uni.request).toHaveBeenCalledTimes(posts)
    expect(uni.login).toHaveBeenCalledTimes(logins)
    expect(wrapper.vm.wechatBusy).toBe(false)
    expect(getToken()).toBe('')
  })

  it('默认两个选项都未勾选；未同意时不发起任何登录或验证码请求', async () => {
    const { wrapper } = await mountPage(Login, { token: '' })
    expect(wrapper.vm.rememberMe).toBe(false)
    expect(wrapper.vm.privacyAgreed).toBe(false)
    expect(wrapper.findAll('checkbox')).toHaveLength(2)
    const privacyRow = wrapper.get('.login-privacy-row').html()
    await wrapper.vm.send()
    await wrapper.vm.loginCode()
    await wrapper.vm.loginPassword()
    wrapper.vm.loginWechat()
    expect(uni.login).not.toHaveBeenCalled()
    expect(requests()).toHaveLength(0)
    await flushPromises()
    expect(wrapper.get('.consent').text()).toContain('请先阅读并同意《隐私保护》')
    expect(wrapper.get('.login-privacy-row').html()).toBe(privacyRow)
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
    expect(policy.text()).not.toContain('个人名义备案')
    expect(policy.text()).not.toContain('平台不代表业委会')
    expect(policy.text()).not.toContain('转载资料')
    expect(policy.text()).toContain('cyber_hongfengling@163.com')
    expect(policy.text()).toContain('查看、更正与注销')
    expect(policy.text()).toContain('六、隐私保护更新与反馈')
    expect(policy.text()).toContain('我的 → 隐私保护')
    expect(policy.text()).not.toMatch(/指引|本说明|隐私保护说明|我的 → 设置 → 隐私保护/)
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
    await groups[1].trigger('change', { detail: { value: ['remember'] } })
    await groups[0].trigger('change', { detail: { value: ['privacy'] } })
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
