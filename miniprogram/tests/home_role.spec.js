// TC-INT-601~603：小程序角色化首页（ocap_role_home GR-D-001；US-354、US-357、US-359）
import { describe, expect, it } from 'vitest'
import { mountPage, respondWith, requests } from './helpers.js'
import Index from '../pages/index/index.vue'

const ME = ({ units = [], position = null, guest = false, labels = ['游客'] } = {}) => ({
  profile: { id: 1, nickname: '张三', phone: '138****0000' },
  identities: { is_guest: guest, units, committee: position ? { position } : null, labels }
})

const OWNER_UNIT = { unit_id: 1, role: 'OWNER', role_label: '产权业主', specific_part: 'A' }
const cards = (wrapper) => wrapper.findAll('.card').map((c) => c.text())
const cardIndex = (wrapper, text) => cards(wrapper).findIndex((t) => t.includes(text))

describe('小程序角色化首页', () => {
  it('TC-INT-601 游客：无房屋/任务/管理模块，不请求 housing 与 tasks；财务仅合计；决议带来源标签', async () => {
    respondWith({
      'GET /me': ME({ guest: true }),
      'GET /resolutions': { results: [{ id: 1, title: '加装电梯决议', status: 'APPROVED', decided_at: '2026-11-01T10:00:00Z' }] },
      'GET /polls': { results: [{ id: 2, title: '满意度调查', kind: 'SURVEY', status: 'OPEN' }] },
      'GET /ledger/accounts/summary': { accounts: [{ id: 1, name: '公共账户', balance: '100.00' }], total_balance: '100.00' },
      'GET /info/posts': { results: [] }
    })
    const { wrapper } = await mountPage(Index)
    const text = wrapper.text()
    expect(text).toContain('身份：游客')
    expect(text).toContain('去认证')
    expect(text).not.toContain('我的房屋')
    expect(text).not.toContain('待我处理')
    expect(text).not.toContain('审批中心')
    expect(text).not.toContain('业委会工作台')
    expect(text).toContain('¥100.00')
    expect(text).not.toContain('公共账户')
    await wrapper.findAll('.feed-tab')[1].trigger('click')
    expect(wrapper.get('.home-latest').text()).toContain('业委会决议')
    expect(cardIndex(wrapper, '公开决议')).toBeLessThan(cardIndex(wrapper, '意见收集'))
    expect(requests().some((r) => r.path === '/me/housing')).toBe(false)
    expect(requests().some((r) => r.path === '/approval/tasks')).toBe(false)
  })

  it('TC-INT-602 业主代表：待我表决只含 OPEN REP_VOTE，排除已参与且无参与率', async () => {
    respondWith({
      'GET /me': ME({ position: 'REPRESENTATIVE', units: [OWNER_UNIT], labels: ['业主代表'] }),
      'GET /me/housing': { pending_review_count: 0, units: [] },
      'GET /resolutions': { results: [] },
      'GET /polls': {
        results: [
          { id: 21, title: '代表表决一', kind: 'REP_VOTE', status: 'OPEN', can_respond: true, responded: true },
          { id: 22, title: '代表表决二', kind: 'REP_VOTE', status: 'OPEN', can_respond: true, responded: false },
          { id: 23, title: '普通调查', kind: 'SURVEY', status: 'OPEN' }
        ]
      },
      'GET /ledger/accounts/summary': { accounts: [], total_balance: '0.00' },
      'GET /info/posts': { results: [] }
    })
    const { wrapper } = await mountPage(Index)
    const text = wrapper.text()
    expect(text).toContain('待投票 1')
    expect(text).not.toContain('代表表决一')
    expect(text).toContain('代表表决二')
    expect(text).not.toContain('参与率')
    const detailPaths = requests().map((r) => r.path).filter((p) => /^\/polls\/\d+$/.test(p))
    expect(detailPaths).toEqual([])
    expect(text).not.toContain('普通调查 · 待我表决')
  })

  it('TC-INT-603 委员兼户主：待办合并审批，个人待办置于公告前', async () => {
    respondWith({
      'GET /me': ME({ position: 'MEMBER', units: [OWNER_UNIT], labels: ['户主', '业委会委员'] }),
      'GET /me/housing': { pending_review_count: 2, units: [] },
      'GET /approval/tasks': { count: 1, results: [{ instance_id: 1, scope: 'EXPENSE', subject_title: '报销#1' }] },
      'GET /resolutions': { results: [] },
      'GET /polls': { results: [] },
      'GET /ledger/accounts/summary': { accounts: [], total_balance: '0.00' },
      'GET /info/posts': { results: [] }
    })
    const { wrapper } = await mountPage(Index)
    const text = wrapper.text()
    expect(text).toContain('待审批 1')
    expect(wrapper.get('.home-actions .action-head').text()).toBe('我的待办')
    expect(wrapper.find('.home-actions .desk-badge').exists()).toBe(false)
    expect(wrapper.get('.home-actions .home-review .count').text()).toBe('2')
    expect(text).toContain('业委会工作台')
    const order = ['我的待办', '信息公开', '财务公开', '意见收集', '我的房屋']
    expect(order.map(label => cardIndex(wrapper, label))).toEqual([1, 2, 3, 4, 5])
    const reviewCards = wrapper.findAll('.card').filter((c) => c.text().includes('同住人申请'))
    expect(reviewCards).toHaveLength(1)
    expect(wrapper.find('.home-management').exists()).toBe(false)
    for (let i = 0; i < 4; i++) {
      await wrapper.get('.desk-open').trigger('click')
      expect(wrapper.get('.home-management .desk-badge').text()).toBe('1')
      const tools = wrapper.findAll('.desk-item')
      expect(tools).toHaveLength(4)
      await tools[i].trigger('click')
    }
    expect(uni.navigateTo.mock.calls.slice(-4).map(([arg]) => arg.url)).toEqual([
      '/pages/approvals/index', '/pages/finance/index', '/pages/claims/index', '/pages/finance/index?kind=history'
    ])
    expect(wrapper.find('.home-todo').exists()).toBe(false)
    expect(wrapper.get('.inbox-bell .desk-badge').text()).toBe('3')
    await wrapper.get('.inbox-bell').trigger('click')
    expect(wrapper.get('.inbox-sheet').text()).toContain('同住人确认')
    await wrapper.get('.inbox-group').trigger('click')
    expect(wrapper.get('.inbox-sheet').text()).toContain('报销#1')
    expect(wrapper.get('.inbox-sheet').findAll('.inbox-row')).toHaveLength(1)
  })
})
