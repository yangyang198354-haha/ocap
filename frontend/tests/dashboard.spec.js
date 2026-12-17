import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, routeTable } from './helpers'
import Home from '@/portal/Home.vue'
import AdminHome from '@/admin/AdminHome.vue'
import ThemeSwitch from '@/layout/ThemeSwitch.vue'
import CityBanner from '@/layout/CityBanner.vue'
import { useThemeStore } from '@/theme/store'
import { useAdminThemeStore } from '@/theme/adminStore'
import BalanceTrend from '@/portal/BalanceTrend.vue'

const mocked = await vi.hoisted(async () => (await import('./http.mock')).createHttpMock())
vi.mock('@/shared/http', () => mocked)
const { http, adminHttp } = mocked
const post = { id: 21, title: '小区绿化', publication: { cover_thumbnail_url: '/thumb.png', cover_url: '/cover.png' } }
const daily = Array.from({ length: 30 }, (_, i) => ({ date: '2026-11-' + String(i+1).padStart(2, '0'), balance: '0.00' }))
beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  document.body.innerHTML = ''
})

describe('新版主页', () => {
  it.each([false, true])('欢迎卡按当前端切换登录页纯背景，不渲染枫叶或字标 admin=%s', async admin => {
    const { wrapper, pinia } = await mountPage(CityBanner, { props: { admin, name: '小枫' } })
    const theme = admin ? useAdminThemeStore(pinia) : useThemeStore(pinia)
    for (const [key, dir, light] of [
      ['terminal', 'terminal', 'circuits'], ['bento', 'aurora', 'glow'], ['neon', 'neon', 'glow']
    ]) {
      theme.current = key
      await wrapper.vm.$nextTick()
      const art = wrapper.get('.city-scene')
      expect(art.attributes('aria-hidden')).toBe('true')
      expect(art.text()).toBe('')
      expect(art.findAll('img').map(img => img.attributes('src'))).toEqual([
        expect.stringContaining(dir + '-layers/landscape.png'),
        expect.stringContaining(dir + '-layers/' + light + '.png')
      ])
      expect(wrapper.find('canvas,.brand-mark,.leaf').exists()).toBe(false)
      expect(wrapper.get('h2').text()).toContain('小枫')
      expect(wrapper.find('.home-weather-summary').exists()).toBe(!admin)
    }
    wrapper.unmount()
  })

  it('公告封面优先使用缩略图，切换公开决议后查看全部和明细分别指向对应页面', async () => {
    localStorage.setItem('ocap_token', 'guest')
    http.get.mockImplementation(routeTable({
      '/me': { profile: { nickname: '小枫' }, identities: { units: [], is_guest: true } },
      '/info/posts': { results: [post] },
      '/resolutions': { results: [{ id: 17, title: '中心花园修缮' }] },
      '/polls': { results: [] },
      '/ledger/accounts/summary': { accounts: [{ id: 1 }], trend: { daily } }
    }))
    const { wrapper } = await mountPage(Home)
    expect(wrapper.text()).toContain('当前身份：游客')
    expect(wrapper.get('.home-info img').attributes('src')).toBe('/thumb.png')
    expect(http.get).toHaveBeenCalledWith('/info/posts', { params: { page_size: 5 } })
    expect(wrapper.get('.home-info a').attributes('href')).toBe('/info/21')
    expect(wrapper.get('.home-feed .card-link').attributes('href')).toBe('/info')
    expect(wrapper.find('.balance-trend').exists()).toBe(false)
    await wrapper.findAll('.home-feed button')[1].trigger('click')
    expect(wrapper.get('.home-info').isVisible()).toBe(false)
    expect(wrapper.get('.home-latest a').attributes('href')).toBe('/resolutions/17')
    expect(wrapper.get('.home-feed .card-link').attributes('href')).toBe('/resolutions')
    wrapper.unmount()
  })

  it('收支趋势能切换七天和三十天，零波动时图形仍然有效', async () => {
    const { wrapper } = await mountPage(BalanceTrend, { props: { trend: { daily, month_income: '100.00', month_expense: '40.00' } } })
    expect(wrapper.get('.trend-axis').text()).toContain('11/01')
    expect(wrapper.get('svg').html()).not.toMatch(/NaN|Infinity/)
    await wrapper.get('button').trigger('click')
    expect(wrapper.get('.trend-axis').text()).toContain('11/24')
    expect(wrapper.get('.cashflow').text()).toContain('100.00')
    await wrapper.get('button').trigger('click')
    expect(wrapper.get('.trend-axis').text()).toContain('11/01')
    wrapper.unmount()
  })

  it('管理主页独立加载各项，单项失败后可重试，不调用业主接口', async () => {
    const appeals = vi.fn().mockRejectedValueOnce(new Error()).mockResolvedValue({ count: 8 })
    adminHttp.get.mockImplementation(routeTable({
      '/admin/content/posts': { count: 32, results: [post] },
      '/admin/registry/units': { count: 435 },
      '/admin/users': { count: 120 },
      '/admin/appeals': appeals
    }))
    const { wrapper } = await mountPage(AdminHome)
    expect(wrapper.get('.story').attributes('href')).toBe('/admin/content/posts/21')
    expect(wrapper.get('.stats').text()).toContain('435')
    expect(wrapper.find('.home-weather-summary').exists()).toBe(false)
    expect(appeals.mock.calls[0][0].params.status).toBe('PENDING')
    await wrapper.get('.stats .retry').trigger('click')
    await flushPromises()
    expect(wrapper.get('.stats strong').text()).toBe('8')
    expect(http.get).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it.each([false, true])('顶栏风格切换使用各自账号的接口 admin=%s', async admin => {
    const { wrapper } = await mountPage(ThemeSwitch, { props: { admin } })
    const button = wrapper.get('[data-top-theme=terminal]')
    await button.trigger('click')
    await flushPromises()
    expect(button.attributes('aria-pressed')).toBe('true')
    expect((admin ? adminHttp : http).put).toHaveBeenCalledWith(admin ? '/admin/me/theme' : '/me/theme', { theme: 'terminal' })
    expect((admin ? http : adminHttp).put).not.toHaveBeenCalled()
    wrapper.unmount()
  })
})
