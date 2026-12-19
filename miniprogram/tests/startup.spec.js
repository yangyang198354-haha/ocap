import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { triggerPageHook } from './stubs/uni-app.js'
import { mountPage, requests, respondWith } from './helpers.js'
import Home from '../pages/index/index.vue'
import { getToken, http, setToken, TOKEN_KEY, REMEMBER_UNTIL_KEY } from '../utils/http.js'

const unauthorized = { statusCode: 401, data: { code: 'UNAUTHORIZED', message: '请先登录' } }
const didOpenLogin = expect.objectContaining({ url: '/pages/login/index' })

afterEach(() => vi.unstubAllGlobals())

describe('小程序启动与登录跳转', () => {
  it('未登录冷启动不在首页 ready 前重启路由', async () => {
    const wrapper = mount(Home, { global: { plugins: [createPinia()] } })
    await triggerPageHook('show')
    expect(uni.reLaunch).not.toHaveBeenCalled()
    await triggerPageHook('ready')
    expect(uni.reLaunch.mock.calls).toEqual([[didOpenLogin]])
    wrapper.unmount()
  })

  it('首次打开首页未登录，只跳转一次，不发首页或天气请求', async () => {
    const { wrapper } = await mountPage(Home, { token: '' })
    expect(uni.reLaunch.mock.calls).toEqual([[didOpenLogin]])
    expect(uni.request).not.toHaveBeenCalled()
    expect(wrapper.find('.home-grid').exists()).toBe(false)
  })

  it('保存的登录已过期，只跳转一次，不加载首页', async () => {
    uni.setStorageSync(TOKEN_KEY, 'expired-token')
    uni.setStorageSync(REMEMBER_UNTIL_KEY, Date.now() - 1000)
    await mountPage(Home, { token: '' })
    expect(getToken()).toBe('')
    expect(uni.reLaunch.mock.calls).toEqual([[didOpenLogin]])
    expect(uni.request).not.toHaveBeenCalled()
  })

  it('当前令牌被服务端拒绝时，首页在身份校验后停止', async () => {
    uni.request.mockImplementation(({ success }) => success(unauthorized))
    const { wrapper } = await mountPage(Home)
    expect(requests().map(({ path }) => path)).toEqual(['/me'])
    expect(uni.reLaunch.mock.calls).toEqual([[didOpenLogin]])
    expect(wrapper.find('.home-grid').exists()).toBe(false)
  })

  it('同一会话的多条 401 只重建一次登录页', async () => {
    setToken('old-token')
    const pending = [http.get('/me'), http.get('/resolutions'), http.get('/polls')]
    for (const [request] of uni.request.mock.calls) request.success(unauthorized)
    expect((await Promise.allSettled(pending)).every(result => result.status === 'rejected')).toBe(true)
    expect(getToken()).toBe('')
    expect(uni.reLaunch.mock.calls).toEqual([[didOpenLogin]])
  })

  it('忽略旧请求迟到的 401，保留已经换发的令牌', async () => {
    setToken('old-token')
    const stale = http.get('/me')
    setToken('new-token')
    uni.request.mock.calls[0][0].success(unauthorized)
    await expect(stale).rejects.toMatchObject({ status: 401 })
    expect(getToken()).toBe('new-token')
    expect(uni.reLaunch).not.toHaveBeenCalled()
  })

  it('登录接口拒绝凭据时，把错误返回给原表单', async () => {
    uni.request.mockImplementation(({ success }) => success(unauthorized))
    await expect(http.post('/auth/login/password', {})).rejects.toMatchObject({ status: 401 })
    expect(uni.reLaunch).not.toHaveBeenCalled()
  })

  it('已在登录页且并发匿名请求返回 401 时，不再次打开登录页', async () => {
    vi.stubGlobal('getCurrentPages', () => [{ route: 'pages/login/index' }])
    uni.request.mockImplementation(({ success }) => success(unauthorized))
    await Promise.allSettled([http.get('/me'), http.get('/resolutions')])
    expect(uni.reLaunch).not.toHaveBeenCalled()
  })

  it('有效登录首次启动，先校验身份，再加载首页数据', async () => {
    respondWith({
      'GET /me': { profile: { nickname: '居民' }, identities: { is_guest: true } },
      'GET /resolutions': { results: [] },
      'GET /polls': { results: [] },
      'GET /info/posts': { results: [] },
      'GET /ledger/accounts/summary': { accounts: [] }
    })
    const { wrapper } = await mountPage(Home)
    expect(requests()[0].path).toBe('/me')
    expect(requests().some(({ path }) => path === '/info/posts')).toBe(true)
    expect(wrapper.find('.home-grid').exists()).toBe(true)
    expect(uni.reLaunch).not.toHaveBeenCalled()
  })
})
