// 小程序首页语义区块 / 决议卡片三段比例 / 报销类型卡片（GR-C-001-F01/F02）
import { describe, expect, it } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, respondWith, requests } from './helpers.js'
import Index from '../pages/index/index.vue'
import Resolutions from '../pages/resolutions/index.vue'
import Claims from '../pages/claims/index.vue'
import { voteShare } from '../utils/voteShare.js'

const ME = {
  profile: { id: 1, nickname: '张三', phone: '138****0000' },
  identities: { is_guest: false, units: [{ id: 1 }], committee: { position: 'MEMBER' }, labels: ['户主'] } // 成员：待办、报销入口可见（REQ-FUNC-146/157）
}

describe('首页语义区块', () => {
  it('Hero / 待办 / 业委会工作台 / 投票 / 公开决议 均渲染，数据来自现有接口；不再有统计卡与快捷宫格', async () => {
    respondWith({
      'GET /me': ME,
      'GET /approval/tasks': { results: [{ instance_id: 3, scope: 'EXPENSE', subject_title: '报销#1' }] },
      'GET /resolutions': { results: [{ id: 1, title: '加装电梯决议', status: 'APPROVED' }] },
      'GET /polls': { results: [{ id: 9, kind: 'SURVEY', title: '快递柜选址', status: 'OPEN', deadline: '2030-01-01T00:00:00Z' }, { id: 8, title: '旧调查', status: 'CLOSED' }] }
    })
    const { wrapper } = await mountPage(Index)
    for (const cls of ['.home-hero', '.home-todo', '.home-poll', '.home-info']) {
      expect(wrapper.find(cls).exists(), cls).toBe(true)
    }
    expect(wrapper.findAll('.home-stat')).toHaveLength(0)
    expect(wrapper.findAll('.home-q')).toHaveLength(0)
    expect(wrapper.find('.home-poll').text()).toContain('快递柜选址')
    expect(wrapper.find('.home-poll').text()).not.toContain('旧调查')
    expect(wrapper.text()).toContain('业委会工作台')
    await wrapper.findAll('.feed-tab')[1].trigger('click')
    expect(wrapper.get('.home-latest').text()).toContain('业委会决议')
  })

  it('投票 / 待办取不到时保留空态或不渲染，不编造', async () => {
    respondWith({ 'GET /me': ME, 'GET /resolutions': { results: [] } })
    const { wrapper } = await mountPage(Index)
    expect(wrapper.find('.home-poll').text()).toContain('意见收集加载失败')
    expect(wrapper.find('.home-todo').exists()).toBe(false)
    expect(wrapper.findAll('.home-stat')).toHaveLength(0)
  })
})

describe('决议卡片三段比例', () => {
  it('voteShare 口径与 Web 一致', () => {
    const s = voteShare({ agree: 5, disagree: 1, abstain: 4 })
    expect([s.agreePct, s.disagreePct, s.abstainPct]).toEqual([50, 10, 40])
  })

  it('列表渲染卡片：编号、比例条宽度、票数；指定负责人不画比例条；请求参数不变', async () => {
    respondWith({
      'GET /resolutions': {
        results: [
          { id: 31, title: '车库照明改造', status: 'PENDING', approval_mode: 'HALF_MAJORITY', vote_deadline: '2026-11-10T18:00:00Z',
            initiator: { labels: ['副主任'] }, vote_counts: { agree: 5, disagree: 1, abstain: 4 } },
          { id: 28, title: '地胶更换', status: 'APPROVED', approval_mode: 'DESIGNATED', initiator: { labels: ['委员'] } }
        ]
      }
    })
    const { wrapper } = await mountPage(Resolutions)
    const cards = wrapper.findAll('.res-card')
    expect(cards).toHaveLength(2)
    expect(cards[0].find('.res-idx').text()).toBe('R-0031')
    expect(cards[0].find('.vote-agree').attributes('style')).toContain('width: 50%')
    expect(cards[0].find('.vote-disagree').attributes('style')).toContain('width: 10%')
    expect(cards[0].find('.vote-abstain').attributes('style')).toContain('width: 40%')
    expect(cards[0].text()).toContain('同意 5')
    expect(cards[0].text()).toContain('半数以上参与者同意')
    expect(cards[1].find('.vote-bar').exists()).toBe(false)
    expect(requests().find((r) => r.path === '/resolutions').data).toEqual({ scope: 'public', page: 1, page_size: 20 })
  })
})

describe('报销类型卡片', () => {
  it('点击“备用金预借”卡片切换类型，提交仍走 /claims/advances 且字段不变', async () => {
    respondWith({
      'GET /me': ME,
      'GET /approval/flows': { results: [{ id: 7, name: '报销流程' }] },
      'GET /ledger/accounts/summary': { accounts: [{ id: 5, name: '基本账户', is_default: true }] },
      'GET /claims': { results: [] },
      'POST /claims/advances': { id: 2 }
    })
    const { wrapper } = await mountPage(Claims)
    const cards = wrapper.findAll('.wb-grid .wb-card')
    expect(cards).toHaveLength(2)
    await cards[1].trigger('click')
    expect(wrapper.vm.typeIndex).toBe(1)
    expect(wrapper.get('[placeholder=预计用途]').exists()).toBe(true)
    wrapper.vm.pickFlow({ detail: { value: 0 } })
    Object.assign(wrapper.vm, { amount: '1000.00', reason: '活动', expectedUsage: '小区活动', expectedSettleOn: wrapper.vm.tomorrow })
    await wrapper.vm.create()
    await flushPromises()
    expect(requests().find((r) => r.path === '/claims/advances').data).toEqual({
      amount: '1000.00', reason: '活动', expected_usage: '小区活动',
      expected_settle_on: wrapper.vm.tomorrow, approval_flow_id: 7, account_id: 5
    })
  })
})
