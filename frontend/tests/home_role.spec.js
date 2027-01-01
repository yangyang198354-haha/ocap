// TC-WEB-601~606：角色化首页（ocap_role_home GR-D-001；US-354~359 / AC-354-01/02、AC-355-01/02/03、AC-356-02/03、AC-357-01/02/03、AC-358-01、AC-359-01/02/03）
import { beforeEach, describe, expect, it, vi } from 'vitest'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)

import { mountPage, routeTable } from './helpers.js'
import Home from '@/portal/Home.vue'

const { http } = mocked

const ME = ({ units = [], position = null, guest = false, labels = ['游客'] } = {}) => ({
  profile: { id: 1, nickname: '张三', phone: '138****0000' },
  identities: {
    is_guest: guest,
    units,
    committee: position ? { position } : null,
    labels
  }
})

const OWNER_UNIT = { unit_id: 1, role: 'OWNER', role_label: '产权业主', specific_part: 'A' }
const RESIDENT_UNIT = { unit_id: 2, role: 'RESIDENT', role_label: '同住人', specific_part: 'B' }
const empty = { results: [] }

const sectionText = (wrapper) => wrapper.findAll('section').map((s) => s.text())
const sectionIndex = (wrapper, text) => sectionText(wrapper).findIndex((t) => t.includes(text))

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  localStorage.setItem('ocap_token', 'tok')
  document.body.innerHTML = ''
})

describe('角色化首页（Web）', () => {
  it('TC-WEB-601 游客：不渲染房屋/任务/管理模块，不请求 /me/housing 与 /approval/tasks；财务只显示合计；决议带来源标签', async () => {
    http.get.mockImplementation(routeTable({
      '/me': ME({ guest: true }),
      '/resolutions': { results: [{ id: 11, title: '加装电梯决议', status: 'APPROVED', decided_at: '2026-11-01T10:00:00Z' }] },
      '/polls': { results: [{ id: 12, title: '满意度调查', kind: 'SURVEY', status: 'OPEN' }] },
      '/ledger/accounts/summary': { accounts: [{ id: 1, name: '公共账户', balance: '100.00' }], total_balance: '100.00' },
      '/info/posts': empty
    }))
    const { wrapper } = await mountPage(Home)
    const text = wrapper.text()
    expect(text).toContain('当前身份：游客')
    expect(text).toContain('去关联房屋')
    expect(text).not.toContain('我的房屋')
    expect(text).not.toContain('待我确认的同住人申请')
    expect(text).not.toContain('待办审批')
    expect(text).not.toContain('管理快捷')
    // D-RH-03：游客看合计 + 报表入口，不看逐账户明细
    expect(text).toContain('¥100.00')
    expect(text).not.toContain('公共账户')
    expect(text).toContain('业委会议题 · 已通过')
    expect(http.get.mock.calls.some((c) => c[0] === '/me/housing')).toBe(false)
    expect(http.get.mock.calls.some((c) => c[0] === '/approval/tasks')).toBe(false)
    // AC-354-01：公开决议在投票之前
    expect(sectionIndex(wrapper, '议事记录')).toBeLessThan(sectionIndex(wrapper, '意见收集'))
  })

  it('TC-WEB-602 业主代表：待我表决只含业主达标投票，展示参与状态、无参与率，详情请求有上界', async () => {
    http.get.mockImplementation(routeTable({
      '/me': ME({ position: 'REPRESENTATIVE', units: [OWNER_UNIT], labels: ['业主代表'] }),
      '/me/housing': { pending_review_count: 0, units: [] },
      '/resolutions': empty,
      '/polls': {
        results: [
          { id: 21, title: '代表表决一', kind: 'REP_VOTE', status: 'OPEN', can_respond: true, responded: true, deadline: '2099-12-01T00:00:00Z' },
          { id: 22, title: '代表表决二', kind: 'REP_VOTE', status: 'OPEN', can_respond: true, responded: false, deadline: '2099-12-02T00:00:00Z' },
          { id: 23, title: '普通调查', kind: 'SURVEY', status: 'OPEN' },
          { id: 24, title: '已截止代表表决', kind: 'REP_VOTE', status: 'CLOSED' }
        ]
      },
      '/polls/21': { id: 21, title: '代表表决一', can_respond: true, my_response: 'YES' },
      '/polls/22': { id: 22, title: '代表表决二', can_respond: true, my_response: null },
      '/ledger/accounts/summary': { accounts: [], total_balance: '0.00' },
      '/info/posts': empty
    }))
    const { wrapper } = await mountPage(Home)
    const text = wrapper.text()
    const panel = wrapper.get('.inbox-panel')
    expect(panel.text()).toContain('待投票 1')
    expect(panel.text()).toContain('代表表决二')
    expect(panel.text()).not.toContain('代表表决一')
    expect(panel.text()).not.toContain('普通调查')
    expect(panel.get('a').attributes('href')).toBe('/polls/22')
    expect(http.get.mock.calls.some(([url]) => /^\/polls\//.test(url))).toBe(false)
    // AC-357-03 / AC-354-02：已截止代表投票进入公开决议并带来源标签
    expect(text).toContain('已截止代表表决')
    expect(text).toContain('业主代表表决结果')
  })

  it('TC-WEB-603 委员兼户主：房屋不重复展示申请，审批和确认统一展示', async () => {
    http.get.mockImplementation(routeTable({
      '/me': ME({ position: 'MEMBER', units: [OWNER_UNIT], labels: ['户主', '业委会委员'] }),
      '/me/housing': { pending_review_count: 2, units: [] },
      '/approval/tasks': { results: [
        { instance_id: 1, scope: 'EXPENSE', subject_title: '报销#1' },
        { instance_id: 2, scope: 'EXPENSE', subject_title: '报销#2' },
        { instance_id: 3, scope: 'ADVANCE', subject_title: '备用金#3' },
        { instance_id: 4, scope: 'SETTLEMENT', subject_title: '核销#4' }
      ] },
      '/resolutions': empty,
      '/polls': empty,
      '/ledger/accounts/summary': { accounts: [], total_balance: '0.00' },
      '/info/posts': empty
    }))
    const { wrapper } = await mountPage(Home)
    const text = wrapper.text()
    const panel = wrapper.get('.inbox-panel')
    expect(wrapper.findAll('.desk-links a').map(a => a.attributes('href'))).toEqual([
      '/tasks', '/income', '/claims', '/historical-expenses'
    ])
    expect(wrapper.get('.desk-links b').text()).toBe('4')
    expect(panel.text()).toContain('待审批 4')
    expect(panel.text()).toContain('待确认 2')
    expect(panel.get('.inbox-count').text()).toBe('6')
    expect(panel.findAll('.inbox-row')).toHaveLength(3)
    expect(panel.text()).toContain('查看全部')
    expect(text).not.toContain('管理快捷')
    expect(wrapper.get('.home-property').text()).not.toContain('同住人申请')
    expect(sectionIndex(wrapper, '我的待办')).toBeLessThan(sectionIndex(wrapper, '信息公开'))
    expect(sectionIndex(wrapper, '财务公开')).toBeLessThan(sectionIndex(wrapper, '我的房屋'))
    await panel.findAll('.inbox-tabs button').find(b => b.text().includes('待确认')).trigger('click')
    expect(panel.get('a').attributes('href')).toBe('/units?tab=review')
    expect(http.get.mock.calls.map(([url]) => url)).not.toContain('/resident-applications/to-review')
  })

  it('TC-WEB-604 同住人：与产权业主同版式，只读房屋，不请求 /me/housing，不显示待我确认的同住人申请', async () => {
    http.get.mockImplementation(routeTable({
      '/me': ME({ units: [RESIDENT_UNIT], labels: ['同住人'] }),
      '/resolutions': { results: [{ id: 31, title: '公共决议', status: 'APPROVED' }] },
      '/polls': { results: [{ id: 32, title: '街道代表表决', kind: 'REP_VOTE', status: 'CLOSED' }] },
      '/ledger/accounts/summary': { accounts: [{ id: 1, name: '账户A', balance: '1.00' }], total_balance: '1.00' },
      '/info/posts': empty
    }))
    const { wrapper } = await mountPage(Home)
    const text = wrapper.text()
    expect(wrapper.get('.home-housing h3').text()).toMatch(/共\s*1\s*套/)
    expect(text).not.toContain('待我确认的同住人申请')
    // 信息与决议同卡，接着为收支、意见收集和房屋。
    expect(sectionIndex(wrapper, '议事记录')).toBe(sectionIndex(wrapper, '信息公开'))
    expect(sectionIndex(wrapper, '信息公开')).toBeLessThan(sectionIndex(wrapper, '财务公开'))
    expect(sectionIndex(wrapper, '财务公开')).toBeLessThan(sectionIndex(wrapper, '意见收集'))
    expect(sectionIndex(wrapper, '意见收集')).toBeLessThan(sectionIndex(wrapper, '我的房屋'))
    expect(http.get.mock.calls.some((c) => c[0] === '/me/housing')).toBe(false)
    expect(http.get.mock.calls.some((c) => c[0] === '/approval/tasks')).toBe(false)
    // 同住人不是游客：保留逐账户明细；AC-355-03：公开决议含业主代表来源
    expect(text).toContain('账户A')
    expect(text).toContain('业主代表表决结果')
  })

  it('TC-WEB-605 内容类空态保留、任务类 0 隐藏', async () => {
    http.get.mockImplementation(routeTable({
      '/me': ME({ units: [OWNER_UNIT], labels: ['产权业主'] }),
      '/me/housing': { pending_review_count: 0, units: [] },
      '/resolutions': empty,
      '/polls': empty,
      '/ledger/accounts/summary': { accounts: [], total_balance: '0.00' },
      '/info/posts': empty
    }))
    const { wrapper } = await mountPage(Home)
    const text = wrapper.text()
    expect(text).toContain('意见收集 · 0')
    expect(text).toContain('暂无进行中的投票')
    expect(text).toContain('议事记录 · 0')
    expect(text).toContain('暂无议事记录')
    expect(text).toContain('暂无公告')
    expect(text).not.toContain('待我确认的同住人申请')
  })

  it('手机端与待办共用问卷，优先可填调查，已参与不提示重复提交', async () => {
    const survey = { kind:'SURVEY', status:'OPEN', deadline:'2099-12-01T00:00:00Z' }
    for (const available of [true,false]) {
      http.get.mockClear()
      http.get.mockImplementation(routeTable({
        '/me': ME({ units:[RESIDENT_UNIT] }), '/info/posts':empty, '/resolutions':empty,
        '/ledger/accounts/summary': { accounts:[], total_balance:'0.00' },
        '/polls': { results:[
          { ...survey, id:1, title:'已参与调查', responded:true, can_respond:true },
          { ...survey, id:2, title:'另一份调查', can_respond:available },
          { ...survey, id:3, kind:'REP_VOTE', title:'代表表决', can_respond:true }
        ] }
      }))
      const { wrapper } = await mountPage(Home)
      expect(wrapper.find('.phone-desk').exists()).toBe(false)
      expect(wrapper.get('.home-poll-title').text()).toBe(available ? '另一份调查' : '已参与调查')
      expect(wrapper.get('.home-poll-btn').text()).toContain(available ? '参与填写' : '已参与')
      expect(http.get.mock.calls.filter(([url]) => url === '/polls')).toHaveLength(1)
      wrapper.unmount()
    }
  })

  it('TC-WEB-606 业主代表兼户主：我的待办→公告决议→财务→意见收集→房屋，无待办审批与管理快捷', async () => {
    http.get.mockImplementation(routeTable({
      '/me': ME({ position: 'REPRESENTATIVE', units: [OWNER_UNIT], labels: ['业主代表', '户主'] }),
      '/me/housing': { pending_review_count: 1, units: [] },
      '/polls': { results: [{ id: 41, title: '代表表决', kind: 'REP_VOTE', status: 'OPEN', can_respond: true, responded: false, deadline: '2099-12-01T00:00:00Z' }] },
      '/polls/41': { id: 41, title: '代表表决', can_respond: true, my_response: null },
      '/resolutions': { results: [{ id: 42, title: '公共决议', status: 'APPROVED' }] },
      '/ledger/accounts/summary': { accounts: [], total_balance: '0.00' },
      '/info/posts': empty
    }))
    const { wrapper } = await mountPage(Home)
    const text = wrapper.text()
    expect(text).toContain('待投票 1')
    expect(text).toContain('我的房屋')
    expect(sectionIndex(wrapper, '我的待办')).toBeLessThan(sectionIndex(wrapper, '我的房屋'))
    expect(wrapper.get('.inbox-panel').text()).toContain('同住人申请')
    expect(sectionIndex(wrapper, '议事记录')).toBeLessThan(sectionIndex(wrapper, '财务公开'))
    expect(sectionIndex(wrapper, '议事记录')).toBe(sectionIndex(wrapper, '信息公开'))
    expect(wrapper.get('.home-property').text()).not.toContain('同住人申请')
    expect(text).not.toContain('待办审批')
    expect(text).not.toContain('管理快捷')
    expect(http.get.mock.calls.some((c) => c[0] === '/approval/tasks')).toBe(false)
  })
})
