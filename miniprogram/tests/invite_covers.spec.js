import { it, expect, vi } from 'vitest'
import { mountPage, requests, respondWith } from './helpers'
import { triggerPageHook } from './stubs/uni-app'
import Invite from '../pages/invite/index.vue'

for (const theme of ['bento', 'terminal', 'neon']) {
  it.each(['owner', 'resident'])(theme + ' 邀请海报与微信分享卡片使用同一主题 · %s', async kind => {
    uni.setStorageSync('ocap_theme', theme)
    uni.hideShareMenu = vi.fn()
    respondWith({
      'GET /me/housing': { units: [{ unit_id: 7, role: 'OWNER', specific_part: '测试房屋' }] },
      'POST /invitations': { token: 'abc', poster: 'data:image/jpeg;base64,abc' }
    })
    const { wrapper } = await mountPage(Invite, { query: { kind } })
    expect(requests().find(r => r.path === '/invitations').data).toEqual({
      kind, theme, unit_id: kind === 'resident' ? 7 : undefined
    })
    expect(wrapper.get('.ticket image').attributes('src')).toBe('data:image/jpeg;base64,abc')
    const [share] = await triggerPageHook('message')
    expect(share.imageUrl).toBe(`/pages/invite/static/${theme}-${kind}.jpg`)
    expect(share.path).toBe('/pages/invite/index?invite=abc')
    wrapper.unmount()
  })
  it(theme + ' 接收页使用本机主题', async () => {
    uni.setStorageSync('ocap_theme', theme)
    uni.hideShareMenu = vi.fn()
    const { wrapper } = await mountPage(Invite, { query: { invite: 'abc' }, token: '' })
    expect(wrapper.get('.letter').attributes('src')).toBe(`/pages/invite/static/${theme}-welcome.jpg`)
    wrapper.unmount()
  })
}
