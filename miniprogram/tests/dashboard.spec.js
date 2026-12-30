import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, requests, respondWith } from './helpers'
import PollList from '../pages/polls/index.vue'
import Home from '../pages/index/index.vue'
import { useThemeStore } from '../store/theme'
import { triggerPageHook } from './stubs/uni-app'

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
  'GET /resolutions': { discovery: true, results: [
    { id: 8, source: 'REPRESENTATIVE', status: 'CLOSED', sort_at: '2026-11-16', title: '代表决议' },
    { id: 8, source: 'COMMITTEE', status: 'APPROVED', sort_at: '2026-11-15', title: '决议' }
  ] },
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

  it('三主题首页顶部只显示字标，欢迎卡保留动态枫叶、场景和天气顺序', async () => {
    await render()
    const theme = useThemeStore()
    for (const item of theme.list) {
      theme.current = item.key
      await flushPromises()
      expect(wrapper.get('.theme-root').classes()).toContain('theme-' + item.key)
      expect(wrapper.get('.dashboard-brand').attributes('aria-label')).toBe('赛博红枫')
      expect(wrapper.get('.dashboard-tools').findAll('image')).toHaveLength(1)
      expect(wrapper.find('.dashboard-leaf').exists()).toBe(false)
      expect(wrapper.get('.dashboard-name').attributes('src')).toBe(item.key === 'bento' ? '/static/login/name-dark.png' : '/static/login/name-light.png')
      const banner = wrapper.get('.home-hero')
      const maple = banner.get('.welcome-maple')
      expect(maple.attributes('aria-hidden')).toBe('true')
      expect(maple.classes().includes('maple-terminal')).toBe(item.key === 'terminal')
      expect(maple.get('.maple-image').attributes('src')).toBe('/static/login/' + item.key + '-maple.png')
      expect(maple.findAll('.maple-pulse')).toHaveLength(8)
      expect(banner.findAll('.welcome-scene').map(i => i.attributes('src'))).toEqual(['/static/login/' + item.key + '-scene.jpg'])
      expect(banner.get('.welcome-scene').attributes('mode')).toBe(item.key === 'terminal' ? 'scaleToFill' : 'aspectFill')
      expect(banner.get('.home-greeting').text()).toMatch(/(早上|中午|下午|晚上)好，林小枫/)
      const html = banner.html()
      expect(html.indexOf('home-calendar')).toBeLessThan(html.indexOf('home-greeting'))
      expect(html.indexOf('home-greeting')).toBeLessThan(html.indexOf('home-weather-summary'))
      expect(html.indexOf('home-weather-summary')).toBeLessThan(html.indexOf('home-identity'))
    }
  })

  it('切到后台时暂停枫叶动效，保留欢迎卡和身份信息', async () => {
    await render()
    const maple = wrapper.get('.welcome-maple')
    expect(maple.classes()).not.toContain('maple-paused')
    await triggerPageHook('hide')
    await flushPromises()
    expect(maple.classes()).toContain('maple-paused')
    expect(wrapper.get('.home-identity').text()).toContain('产权业主')
  })

  it('公告封面优先缩略图，两个决议来源按时间排序且同号记录独立跳转', async () => {
    await render()
    expect(requests().find(r => r.path === '/info/posts').data).toEqual({ page_size: 3, sync: 1 })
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

  it('工作台四个图标随主题切换，99+ 角标只影响审批图标，入口地址保持不变', async () => {
    await render({
      'GET /me': { identities: { committee: { position: 'MEMBER' }, units: [] } },
      'GET /approval/tasks': { count: 100, results: Array.from({ length: 100 }, (_, i) =>
        ({ instance_id: i + 1, scope: 'EXPENSE' })) }
    })
    const theme = useThemeStore()
    for (const key of ['neon', 'bento', 'terminal']) {
      theme.current = key
      await flushPromises()
      expect(wrapper.findAll('.desk-icon').map(icon => icon.attributes('src'))).toEqual(
        ['approval', 'income', 'claim', 'upload'].map(tool => '/static/dashboard/' + key + '-desk-' + tool + '.svg')
      )
    }
    expect(wrapper.get('.desk-approval .desk-badge').text()).toBe('99+')
    expect(wrapper.get('.desk-approval .desk-icon').classes()).toContain('desk-icon-offset')
    expect(wrapper.findAll('.desk-icon-offset')).toHaveLength(1)
    for (const item of wrapper.findAll('.desk-item')) await item.trigger('click')
    expect(uni.navigateTo.mock.calls.slice(-4).map(([v]) => v.url)).toEqual([
      '/pages/approvals/index', '/pages/finance/index', '/pages/claims/index', '/pages/finance/index?kind=history'
    ])
  })

  it('房屋预览一条、审批预览三条，合计和待办数量仍使用完整数据', async () => {
    const units = Array.from({ length: 5 }, (_, i) => ({ unit_id: i + 1, role: 'OWNER', specific_part: '房屋' + i }))
    const tasks = units.map(unit => ({ instance_id: unit.unit_id, scope: 'EXPENSE' }))
    await render({
      'GET /me': { identities: { units, committee: { position: 'MEMBER' } } },
      'GET /ledger/accounts/summary': { total_balance: '1234567.89' },
      'GET /approval/tasks': ({page}) => ({ count: 15, results: tasks.map(t => ({...t, instance_id:t.instance_id + (page-1)*5})) })
    })
    expect(wrapper.get('.home-accounts .stat-value').text()).toBe('¥1,234,567.89')
    expect(wrapper.get('.home-housing').text()).toContain('共 5 套')
    expect(wrapper.findAll('.home-housing .property-row')).toHaveLength(1)
    expect(wrapper.get('.home-actions').text()).toContain('待审批 15')
    expect(wrapper.get('.desk-approval .desk-badge').text()).toBe('15')
    expect(wrapper.find('.desk-icon-offset').exists()).toBe(false)
    expect(wrapper.findAll('.home-actions .inbox-row')).toHaveLength(3)
  })

  it('首页信息公开最多展示 3 条，封面路径含部署前缀时可正常显示', async () => {
    const posts = Array.from({ length: 6 }, (_, i) => ({
      id: i + 1, title: '公告' + (i + 1), published_at: '2026-11-18T12:00:00+08:00',
      publication: { author: '业委会', cover_thumbnail_url: `/ocap/api/v1/content/media/m${i + 1}/cover?sig=s` }
    }))
    await render({ 'GET /info/posts': { results: posts } })
    expect(requests().find(r => r.path === '/info/posts').data).toEqual({ page_size: 3, sync: 1 })
    const stories = wrapper.findAll('.home-info .story')
    expect(stories).toHaveLength(3)
    expect(stories[0].get('.story-cover').attributes('src')).toBe('/ocap/api/v1/content/media/m1/cover?sig=s')
  })

  it('公告加载失败可单独重试，首页仅展示待办数量，直达确认页签', async () => {
    await render({ 'GET /info/posts': undefined })
    expect(wrapper.get('.home-info').text()).toContain('公告加载失败')
    respondWith(data)
    await wrapper.get('.home-info .link').trigger('click')
    await flushPromises()
    expect(wrapper.get('.home-info').text()).toContain('公告')
    expect(wrapper.get('.home-actions').text()).toContain('同住人申请')
    expect(requests().some(r => r.path === '/resident-applications/to-review')).toBe(false)
    await wrapper.get('.home-review').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/units/index?review=1' })
  })

  it('财务展示当月收支、账户占比及可展开的账户，点击查看报表', async () => {
    await render()
    expect(requests().find(r => r.path === '/ledger/accounts/summary').data).toEqual({ status: 'ENABLED', recent: 2, trend: 1 })
    expect(wrapper.get('.cashflow').text()).toContain('100.00')
    expect(wrapper.find('.balance-trend').exists()).toBe(false)
    expect(wrapper.get('.fund-labels').text()).toContain('100%')
    expect(wrapper.text()).not.toContain('2026123')
    await wrapper.get('.account-toggle').trigger('click')
    expect(wrapper.text()).toContain('2026123')
    await wrapper.get('.home-accounts .card-head').trigger('click')
    expect(uni.switchTab).toHaveBeenCalledWith({ url: '/pages/reports/overview' })
    await wrapper.get('.home-accounts .story').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/reports/index?account_id=4' })
  })

  it.each([{ is_guest: true }, null])('游客或身份缺失时只展示合计，隐藏房屋、审批、明细和趋势 %j', async identities => {
    await render({ 'GET /me': { identities } })
    expect(wrapper.get('.home-accounts').text()).toContain('90.00')
    expect(wrapper.find('.balance-trend,.account-toggle,.home-review,.notice,.home-property,.home-todo').exists()).toBe(false)
    expect(requests().some(r => ['/me/housing', '/approval/tasks', '/resident-applications/to-review'].includes(r.path))).toBe(false)
  })

  it('优先展示最早截止且本人可填的意见，截止后切换，全部结束时直达历史', async () => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] })
    vi.setSystemTime(new Date('2026-12-15T08:00:00+08:00'))
    const survey = { kind: 'SURVEY', can_respond: true, status: 'OPEN', deadline: '2026-12-15T08:01:00+08:00' }
    await render({ 'GET /polls': { results: [
      { ...survey, id: 1, title: '已填写', responded: true },
      { ...survey, id: 2, title: '第二个', deadline: '2026-12-15T08:02:00+08:00' },
      { ...survey, id: 3, title: '问卷' }
    ] } })
    expect(wrapper.get('.home-poll').text()).toContain('不足 24 小时')
    expect(wrapper.get('.home-poll').text()).toContain('问卷')
    await wrapper.get('.home-poll button').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/polls/detail?id=3' })
    await vi.advanceTimersByTimeAsync(60000)
    expect(wrapper.get('.home-poll').text()).toContain('第二个')
    await vi.advanceTimersByTimeAsync(60000)
    expect(wrapper.get('.home-poll').text()).toContain('暂无进行中的意见收集')
    await wrapper.get('.home-poll .link').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/polls/index?kind=SURVEY&status=CLOSED' })
  })

  it('历史入口在服务端按意见类型与状态筛选，切换页签重置页码', async () => {
    respondWith(data)
    wrapper = (await mountPage(PollList, { query: { kind: 'SURVEY', status: 'CLOSED' } })).wrapper
    const last = () => requests().filter(r => r.path === '/polls').at(-1).data
    expect(last()).toMatchObject({ kind: 'SURVEY', status: 'CLOSED', page: 1 })
    await wrapper.findAll('.poll-filters button')[0].trigger('click')
    await flushPromises()
    expect(last()).toMatchObject({ kind: 'SURVEY', status: 'OPEN', page: 1 })
  })

  it('无历史记录不显示历史入口，代表表决不混入意见收集', async () => {
    await render()
    expect(wrapper.get('.home-poll').text()).toContain('暂无进行中的意见收集')
    expect(wrapper.find('.home-poll .link').exists()).toBe(false)
  })

  it('跨账户按发生日和流水编号倒序只显示两笔，静默月隐藏双零', async () => {
    const entry = (id, summary) => ({ id, summary, occurred_on: '2026-11-28', amount: '12.00', direction: 'EXPENSE' })
    await render({ 'GET /ledger/accounts/summary': {
      total_balance: '100.00', trend: { month_income: '0.00', month_expense: '0.00' },
      accounts: [
        { id: 1, name: '基本户', balance: '70.00', recent_entries: [entry(2, '电梯'), entry(1, '更早')] },
        { id: 2, name: '备用金', balance: '30.00', recent_entries: [entry(3, null)] }
      ]
    } })
    expect(wrapper.get('.cashflow').text()).toContain('本月暂无收支，最近一笔交易发生于 2026-11-28')
    expect(wrapper.get('.fund-labels').text()).toContain('70%')
    const entries = wrapper.findAll('.transaction')
    expect(entries).toHaveLength(2)
    expect(entries[0].text()).toContain('备用金')
    expect(entries[1].text()).toContain('电梯')
  })
})
