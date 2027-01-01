import { afterEach, describe, expect, it, vi } from 'vitest'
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
    expect(setup.get('.skyline').attributes('src')).toBe(`/static/profile/${theme}.jpg`)
    if (theme === 'neon') {
      await setup.get('form').trigger('submit', { detail: { value: { nickname: '新昵称' } } })
      await flushPromises()
    } else await setup.get('.secondary').trigger('click')
    expect(setup.get('.guide').classes()).toContain('guide-' + theme)
    expect(setup.text()).toContain('绑定手机号后，可更方便地关联房屋')
    expect(setup.get('.primary').attributes('disabled')).toBeDefined()
    expect(setup.get('.guide-code').attributes('disabled')).toBeDefined()
    await setup.get('.secondary').trigger('click')
    expect(setup.text()).toContain('以后可以')
    await setup.get('.primary').trigger('click')
    expect(uni.reLaunch).toHaveBeenLastCalledWith({ url: '/pages/index/index' })
    setup.unmount()

    const home = await enter(Home, pinia)
    expect(home.get('.theme-root').classes()).toContain('theme-' + theme)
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

afterEach(() => vi.unstubAllGlobals())

async function openGuide(responses) {
  const pinia = await login()
  vi.stubGlobal('getCurrentPages', () => [{ route: 'pages/profile-setup/index', options: { shareSection: 'info', id: '7' } }])
  const page = await enter(Setup, pinia)
  respondWith({
    'GET /me': { profile: { phone: '138****0000' } },
    'GET /me/theme': { theme: 'bento' },
    'POST /me/codes': { resend_after: 60 },
    ...responses
  })
  await page.get('.secondary').trigger('click')
  const [phone, code] = page.findAll('input')
  await phone.trigger('input', { detail: { value: '13800000000' } })
  await page.get('.guide-code').trigger('click')
  await flushPromises()
  expect(page.vm.focusCode).toBe(true)
  await code.trigger('input', { detail: { value: '012345' } })
  await page.get('.primary').trigger('click')
  await flushPromises()
  return page
}

it('合并取消不提交，重新确认后切换令牌并返回分享来源', async () => {
  const page = await openGuide({
    'POST /me/phone/bind-guided': body => body.confirm_merge
      ? { merged: true, token: 'merged-user' }
      : { requires_merge_confirmation: true }
  })
  const binds = () => requests().filter(r => r.path === '/me/phone/bind-guided')
  expect(binds()[0].data).toEqual({ phone: '13800000000', code: '012345', confirm_merge: false })
  uni.showModal.mock.calls[0][0].success({ confirm: false })
  expect(binds()).toHaveLength(1)
  expect(uni.getStorageSync('ocap_token')).toBe('new-session')
  await page.get('.primary').trigger('click')
  await flushPromises()
  uni.showModal.mock.calls[1][0].success({ confirm: true })
  await flushPromises()
  expect(binds()[2].data.confirm_merge).toBe(true)
  expect(uni.getStorageSync('ocap_token')).toBe('merged-user')
  expect(page.text()).toContain('账号已合并')
  await page.get('.primary').trigger('click')
  expect(uni.reLaunch).toHaveBeenLastCalledWith({ url: '/pages/info/detail?id=7' })
  page.unmount()
})

it('多套房屋主动勾选，二次确认只提交选中的编号', async () => {
  const page = await openGuide({
    'POST /me/phone/bind-guided': { merged: false, registry_match: { pending: true } },
    'GET /me/registry-matches': { pending: true, units: [{ unit_id: 3, specific_part: '101' }, { unit_id: 4, specific_part: '102' }] },
    'POST /me/registry-matches/confirm': { succeeded: 1, failed: 0 }
  })
  expect(page.get('.primary').attributes('disabled')).toBeDefined()
  await page.findAll('.unit')[1].trigger('click')
  await page.get('.primary').trigger('click')
  expect(requests().some(r => r.path.endsWith('/confirm'))).toBe(false)
  await uni.showModal.mock.calls[0][0].success({ confirm: true })
  expect(requests().find(r => r.path.endsWith('/confirm')).data).toEqual({ unit_ids: [4] })
  expect(page.text()).toContain('房屋关联成功')
  page.unmount()
})

it('未匹配时不触发房屋认证', async () => {
  const page = await openGuide({ 'POST /me/phone/bind-guided': { merged: false, registry_match: { pending: false } } })
  expect(page.text()).toContain('暂无待确认房屋')
  expect(page.text()).not.toContain('清册')
  expect(requests().some(r => r.path.includes('registry-matches'))).toBe(false)
  page.unmount()
})

it('读取房屋失败可重试，暂不确认保留待办，不重复绑定', async () => {
  const page = await openGuide({
    'POST /me/phone/bind-guided': { merged: false, registry_match: { pending: true } }
  })
  expect(page.text()).toContain('重新读取房屋')
  respondWith({
    'GET /me/registry-matches': { pending: true, units: [{ unit_id: 8, specific_part: '302' }] }
  })
  await page.get('.secondary').trigger('click')
  await flushPromises()
  expect(page.get('.chosen').text()).toContain('302')
  await page.get('.secondary').trigger('click')
  expect(requests().filter(r => r.path.endsWith('/bind-guided'))).toHaveLength(1)
  expect(requests().some(r => r.path.endsWith('/dismiss') || r.path.endsWith('/confirm'))).toBe(false)
  expect(uni.reLaunch).toHaveBeenLastCalledWith({ url: '/pages/info/detail?id=7' })
  page.unmount()
})

it('绑定接口失败停留在手机步骤，可以改号重新输入', async () => {
  const page = await openGuide({})
  expect(page.text()).toContain('验证并绑定')
  expect(uni.showModal).not.toHaveBeenCalled()
  await page.findAll('input')[0].trigger('input', { detail: { value: '13800000009' } })
  expect(page.vm.code).toBe('')
  expect(page.get('.primary').attributes('disabled')).toBeDefined()
  page.unmount()
})
