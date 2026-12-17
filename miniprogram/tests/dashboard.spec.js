import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, requests, respondWith } from './helpers'
import Home from '../pages/index/index.vue'
import { useThemeStore } from '../store/theme'

const daily = Array.from({ length: 30 }, (_, i) => ({
  date: '2026-11-' + String(i + 1).padStart(2, '0'), balance: '90.00'
}))
const owner = {
  profile: { nickname: '林小枫' },
  identities: { labels: ['产权业主'], units: [{ unit_id: 1, specific_part: '2 栋 301', role: 'OWNER', area_display: '90 ㎡' }] }
}
const data = {
  'GET /me': owner,
  'GET /me/housing': { pending_review_count: 2 },
  'GET /resident-applications/to-review': { results: [{ id: 11, applicant: { nickname: '张三' } }] },
  'GET /info/posts': { results: [{
    id: 1, title: '公告', published_at: '2026-11-18T12:00:00+08:00',
    publication: { author: '业委会', cover_thumbnail_url: '/thumb', cover_url: '/cover' }
  }] },
  'GET /resolutions': { results: [{ id: 8, decided_at: '2026-11-15', title: '决议' }] },
  'GET /polls': { results: [{ id: 8, kind: 'REP_VOTE', status: 'CLOSED', deadline: '2026-11-16', title: '代表决议' }] },
  'GET /ledger/accounts/summary': {
    accounts: [{ id: 4, name: '基本户', account_no: '2026123', balance: '90.00' }],
    total_balance: '90.00', trend: { daily, month_income: '100.00', month_expense: '10.00' }
  }
}
let wrapper
async function render(overrides = {}) {
  respondWith({ ...data, ...overrides })
  wrapper = (await mountPage(Home)).wrapper
}
afterEach(() => {
  wrapper?.unmount()
  wrapper = null
  vi.useRealTimers()
})

describe('窄屏首页', () => {
  it('首页不提供风格切换，点击头像进入我的', async () => {
    await render()
    expect(wrapper.find('.theme-switch').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('界面风格')
    await wrapper.get('.profile-link').trigger('click')
    expect(uni.switchTab).toHaveBeenCalledWith({ url: '/pages/me/index' })
    expect(requests().some(r => r.method === 'PUT' && r.path === '/me/theme')).toBe(false)
  })

  it('首页跟随当前主题更新品牌 Logo 和场景图，保持天气顺序', async () => {
    await render()
    const theme = useThemeStore()
    for (const item of theme.list) {
      theme.current = item.key
      await flushPromises()
      expect(wrapper.get('.theme-root').classes()).toContain('theme-' + item.key)
      expect(wrapper.get('.dashboard-brand').attributes('aria-label')).toBe('赛博红枫')
      expect(wrapper.get('.dashboard-leaf').attributes('src')).toBe('/static/login/neon-maple.png')
      expect(wrapper.get('.dashboard-name').attributes('src')).toBe(item.key === 'bento' ? '/static/login/name-dark.png' : '/static/login/name-light.png')
      const banner = wrapper.get('.home-hero')
      expect(banner.findAll('image,img').map(i => i.attributes('src'))).toEqual(['/static/login/' + item.key + '-scene.jpg'])
      expect(banner.get('.home-greeting').text()).toMatch(/(早上|中午|下午|晚上)好，林小枫/)
      const html = banner.html()
      expect(html.indexOf('home-calendar')).toBeLessThan(html.indexOf('home-greeting'))
      expect(html.indexOf('home-greeting')).toBeLessThan(html.indexOf('home-weather-summary'))
      expect(html.indexOf('home-weather-summary')).toBeLessThan(html.indexOf('home-identity'))
    }
  })

  it('公告封面优先缩略图，两个决议来源按时间排序且同号记录独立跳转', async () => {
    await render()
    expect(requests().find(r => r.path === '/info/posts').data).toEqual({ page_size: 5 })
    const story = wrapper.get('.home-info .story')
    expect(story.get('.story-cover').attributes('src')).toBe('/api/v1/thumb')
    expect(story.text()).toContain('业委会')
    expect(story.text()).toContain('2026-11-18 12:00')
    await story.trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/info/detail?id=1' })
    await wrapper.findAll('.feed-tab')[1].trigger('click')
    const rows = wrapper.findAll('.home-latest .story')
    expect(rows[0].text()).toContain('代表决议')
    await rows[0].trigger('click')
    await rows[1].trigger('click')
    await wrapper.get('.home-feed .link').trigger('click')
    expect(uni.navigateTo.mock.calls.slice(-3).map(([v]) => v.url)).toEqual([
      '/pages/polls/detail?id=8', '/pages/resolutions/detail?id=8', '/pages/resolutions/index'
    ])
    await wrapper.findAll('.feed-tab')[0].trigger('click')
    expect(wrapper.get('.home-info').text()).toContain('公告')
  })

  it('房屋和待办各预览前三条，合计和待办数量仍使用完整数据', async () => {
    const units = Array.from({ length: 5 }, (_, i) => ({ unit_id: i + 1, role: 'OWNER', specific_part: '房屋' + i }))
    const tasks = units.map(unit => ({ instance_id: unit.unit_id, scope: 'EXPENSE' }))
    await render({
      'GET /me': { identities: { units, committee: { position: 'MEMBER' } } },
      'GET /ledger/accounts/summary': { total_balance: '1234567.89' },
      'GET /approval/tasks': { count: 15, results: tasks }
    })
    expect(wrapper.get('.home-accounts .stat-value').text()).toBe('¥1,234,567.89')
    expect(wrapper.get('.home-housing').text()).toContain('共 5 套')
    expect(wrapper.findAll('.home-housing .property-row')).toHaveLength(3)
    expect(wrapper.get('.home-todo').text()).toContain('待办审批 · 15')
    expect(wrapper.findAll('.home-todo .story')).toHaveLength(3)
  })

  it('首页信息公开默认取 5 条并最多展示 5 条，封面路径含部署前缀时可正常显示', async () => {
    const posts = Array.from({ length: 6 }, (_, i) => ({
      id: i + 1, title: '公告' + (i + 1), published_at: '2026-11-18T12:00:00+08:00',
      publication: { author: '业委会', cover_thumbnail_url: `/ocap/api/v1/content/media/m${i + 1}/cover?sig=s` }
    }))
    await render({ 'GET /info/posts': { results: posts } })
    expect(requests().find(r => r.path === '/info/posts').data).toEqual({ page_size: 5 })
    const stories = wrapper.findAll('.home-info .story')
    expect(stories).toHaveLength(5)
    expect(stories[0].get('.story-cover').attributes('src')).toBe('/ocap/api/v1/content/media/m1/cover?sig=s')
  })

  it('公告加载失败可单独重试，房屋内展示申请人且铃铛直达确认页签', async () => {
    await render({ 'GET /info/posts': undefined })
    expect(wrapper.get('.home-info').text()).toContain('公告加载失败')
    respondWith(data)
    await wrapper.get('.home-info .link').trigger('click')
    await flushPromises()
    expect(wrapper.get('.home-info').text()).toContain('公告')
    expect(wrapper.get('.home-property').text()).toContain('90 ㎡')
    expect(wrapper.get('.home-property .home-review').text()).toContain('张三')
    await wrapper.get('.notice').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/units/index?review=1' })
  })

  it('财务展示当月收支、7/30 天趋势和可展开的账户，点击查看当日余额和报表', async () => {
    await render()
    expect(requests().find(r => r.path === '/ledger/accounts/summary').data).toEqual({ status: 'ENABLED', recent: 0, trend: 1 })
    expect(wrapper.get('.cashflow').text()).toContain('100.00')
    expect(wrapper.findAll('.segment')).toHaveLength(29)
    expect(wrapper.get('.plot').html()).not.toMatch(/NaN|Infinity/)
    await wrapper.get('.period').trigger('click')
    expect(wrapper.findAll('.segment')).toHaveLength(6)
    await wrapper.get('.point-target').trigger('click')
    expect(wrapper.get('.tooltip').text()).toContain('2026-11-24 · ¥90.00')
    await wrapper.get('.period').trigger('click')
    expect(wrapper.find('.tooltip').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('2026123')
    await wrapper.get('.account-toggle').trigger('click')
    expect(wrapper.text()).toContain('2026123')
    await wrapper.get('.home-accounts .story').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/reports/index?account_id=4' })
  })

  it.each([{ is_guest: true }, null])('游客或身份缺失时只展示合计，隐藏房屋、审批、明细和趋势 %j', async identities => {
    await render({ 'GET /me': { identities } })
    expect(wrapper.get('.home-accounts').text()).toContain('90.00')
    expect(wrapper.find('.balance-trend,.account-toggle,.home-review,.notice,.home-property,.home-todo').exists()).toBe(false)
    expect(requests().some(r => ['/me/housing', '/approval/tasks', '/resident-applications/to-review'].includes(r.path))).toBe(false)
  })

  it('按真实起止时间计算进度与倒计时，过期后只查看详情', async () => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] })
    vi.setSystemTime(new Date('2026-12-15T08:00:00+08:00'))
    await render({ 'GET /polls': { results: [{
      id: 3, title: '问卷', status: 'OPEN', created_at: '2026-12-15T07:59:00+08:00', deadline: '2026-12-15T08:01:00+08:00'
    }] } })
    expect(wrapper.get('.poll-progress').text()).toContain('50%')
    expect(wrapper.get('.home-countdown').text()).toContain('01分')
    await vi.advanceTimersByTimeAsync(60000)
    expect(wrapper.get('.poll-progress').text()).toContain('100%')
    expect(wrapper.find('.home-countdown').exists()).toBe(false)
    expect(wrapper.get('.home-poll button').text()).toContain('查看详情')
    await wrapper.get('.home-poll button').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/polls/detail?id=3' })
  })
})
