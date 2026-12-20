import { describe, expect, it } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { mountPage, respondWith, requests } from './helpers'
import { resetLifecycle, runLifecycle } from './stubs/uni-app'
import Login from '../pages/login/index.vue'
import Setup from '../pages/profile-setup/index.vue'
import Home from '../pages/index/index.vue'
import Me from '../pages/me/index.vue'
import { useAuthStore } from '../store/auth'

// 与小程序 reLaunch 一致，卸载页面并保留同一个 Pinia 会话。
async function enter(component, pinia) {
  resetLifecycle()
  const wrapper = mount(component, { global: { plugins: [pinia] } })
  await runLifecycle()
  await flushPromises()
  return wrapper
}

async function login({ theme = 'bento', phone = null, isNew = true, wechat = true } = {}) {
  uni.setStorageSync('ocap_theme', theme)
  const profile = { id: 8, nickname: '林小枫', phone }
  const result = { token: 'new-session', is_new: isNew }
  respondWith({
    'POST /auth/wechat/miniapp': result,
    'POST /auth/login/code': result,
    'GET /me': { profile, identities: { labels: ['游客'], is_guest: true } },
    'GET /me/theme': { theme },
    'GET /me/profile': profile,
    'PATCH /me/profile': fields => fields,
    'GET /info/posts': { results: [] },
    'GET /resolutions': { results: [] },
    'GET /polls': { results: [] }
  })
  uni.login.mockImplementation(({ success }) => success({ code: 'wx-code' }))
  const { wrapper, pinia } = await mountPage(Login, { token: '' })
  wrapper.vm.privacyAgreed = true
  if (wechat) await wrapper.vm.loginWechat()
  else await wrapper.vm.loginCode()
  wrapper.unmount()
  return pinia
}

describe('首次微信登录绑定引导', () => {
  it.each(['bento', 'neon', 'terminal'])('%s 完善或跳过资料后只提示一次，可从名片继续绑定', async theme => {
    const pinia = await login({ theme })
    expect(uni.reLaunch).toHaveBeenLastCalledWith({ url: '/pages/profile-setup/index' })
    const setup = await enter(Setup, pinia)
    if (theme === 'neon') {
      await setup.get('form').trigger('submit', { detail: { value: { nickname: '新昵称' } } })
      await flushPromises()
    } else await setup.get('.btn--secondary').trigger('click')
    expect(uni.reLaunch).toHaveBeenLastCalledWith({ url: '/pages/index/index' })
    setup.unmount()

    const home = await enter(Home, pinia)
    expect(home.get('.theme-root').classes()).toContain('theme-' + theme)
    const guide = home.get('.phone-guide')
    expect(guide.text()).toContain('自动识别身份标识')
    expect(guide.text()).toContain('支持手机号验证码登录')
    expect(guide.text()).not.toMatch(/业主清册|免上传/)
    if (theme === 'terminal') {
      await guide.get('.phone-bind').trigger('click')
      expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/phone/index' })
    } else {
      await guide.get('.phone-skip').trigger('click')
      expect(uni.navigateTo).not.toHaveBeenCalled()
    }
    expect(home.find('.phone-guide').exists()).toBe(false)
    home.unmount()
    const again = await enter(Home, pinia)
    expect(again.find('.phone-guide').exists()).toBe(false)
    again.unmount()
    const me = await enter(Me, pinia)
    uni.navigateTo.mockClear()
    await me.get('.nameplate .bind-phone').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/phone/index' })
    expect(me.find('.sheet-mask').exists()).toBe(false)
    expect(requests().some(r => r.path === '/me/phone/bind')).toBe(false)
    me.unmount()
  })

  it.each([{ isNew: false }, { wechat: false }, { phone: '13800000000' }])('不符合首次微信未绑定条件时不提醒 %o', async options => {
    const pinia = await login(options)
    const home = await enter(Home, pinia)
    expect(home.find('.phone-guide').exists()).toBe(false)
    home.unmount()
    if (options.phone) {
      const me = await enter(Me, pinia)
      expect(me.find('.bind-phone').exists()).toBe(false)
      expect(me.get('.phone').text()).toBe('138****0000')
      me.unmount()
    }
  })

  it('切换账号后不继承微信新用户的待展示提醒', async () => {
    const pinia = await login()
    const auth = useAuthStore(pinia)
    expect(auth.pendingPhoneGuide).toBe(true)
    auth.setAuth('other', null)
    expect(auth.pendingPhoneGuide).toBe(false)
  })
})
