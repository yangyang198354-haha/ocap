// TC-WEB-017~：关键页面挂载渲染与提交（真实页面 + 真实 api.js + 真实 store，仅 mock HTTP 层）
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)
// 破坏性操作的确认框（REQ-FUNC-150）：本文件的用例直接调用页面方法并视为已确认；取消路径见 product_review_confirm.spec.js
vi.mock('@/shared/confirm', () => ({ confirmDanger: vi.fn().mockResolvedValue(true) }))

import { mountPage, routeTable } from './helpers.js'
import { ElMessage } from 'element-plus'
import Login from '@/portal/Login.vue'
import Register from '@/portal/Register.vue'
import ForgotPassword from '@/portal/ForgotPassword.vue'
import Home from '@/portal/Home.vue'
import Claims from '@/portal/Claims.vue'
import PollDetail from '@/portal/PollDetail.vue'
import MePhone from '@/portal/me/MePhone.vue'
import MePassword from '@/portal/me/MePassword.vue'
import MeCancel from '@/portal/me/MeCancel.vue'
import { useAuthStore } from '@/stores/auth'

const { http } = mocked

const ME = (labels, position = null, summary = { code: 'GUEST', label: '游客' }) => ({
  profile: { id: 1, nickname: '张三', phone: '138****0000' },
  identities: {
    is_guest: labels.includes('游客'),
    units: [],
    committee: position ? { position, term_end: '2027-01-01' } : null,
    labels,
    summary
  }
})

const FLOWS = { results: [{ id: 7, name: '报销流程', mode: 'DESIGNATED' }] }

const button = (wrapper, text) => wrapper.findAll('button').find((b) => b.text().includes(text))

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  localStorage.setItem('ocap_token', 'tok')
  document.body.innerHTML = ''
})

describe('首页身份显示（CR-012）', () => {
  it('TC-WEB-017 委员：显示 identities.labels、昵称，不再显示手机号，不重复展示“收入表维护”入口', async () => {
    http.get.mockImplementation(routeTable({
      '/me': ME(['户主', '业委会委员'], 'MEMBER', { code: 'MEMBER', label: '委员' }),
      '/resolutions': { results: [{ id: 1, title: '加装电梯决议', status: 'APPROVED' }] }
    }))
    const { wrapper } = await mountPage(Home)
    const text = wrapper.text()
    expect(text).toMatch(/(早上|中午|下午|晚上)好，张三/)
    expect(text).toContain('当前身份：委员') // REQ-FUNC-149：汇总身份取最高一项
    expect(text).not.toContain('手机号')
    expect(text).toContain('加装电梯决议')
    expect(text).toContain('业委会决议')
    expect(text).not.toContain('收入表维护')
    expect(http.get).toHaveBeenCalledWith('/resolutions', { params: { scope: 'public', page_size: 5 } })
  })

  it('TC-WEB-018 游客：显示“游客”，无“收入表维护”入口', async () => {
    http.get.mockImplementation(routeTable({ '/me': ME(['游客']), '/resolutions': { results: [] } }))
    const { wrapper } = await mountPage(Home)
    expect(wrapper.text()).toContain('当前身份：游客')
    expect(wrapper.text()).not.toContain('收入表维护')
    expect(wrapper.text()).toContain('暂无公开决议')
  })
})

describe('报销与核销表单（CR-013）', () => {
  const claimsRoutes = (me) => routeTable({
    '/ledger/categories': [{direction:'EXPENSE',name:'办公及日常费用'},{direction:'INCOME',name:'公共收益'}],
    '/me': me,
    '/claims': (arg) => ({ results: arg?.params?.type === 'ADVANCE'
      ? [{ id: 11, category:'办公及日常费用', type: 'ADVANCE', amount: '1000.00', reason: '活动备用金', status: 'APPROVED', settlement_id: null }]
      : arg?.params?.type === 'REIMBURSEMENT'
        ? [{ id: 12, type: 'REIMBURSEMENT', amount: '800.00', reason: '购物', status: 'APPROVED', settlement_id: null }]
        : [] }),
    '/approval/flows': FLOWS
  })

  it('TC-WEB-019 挂载后按 scope=mine 拉取列表、按 EXPENSE 拉取审批流程；委员可见“备用金核销”', async () => {
    http.get.mockImplementation(claimsRoutes(ME(['户主', '业委会委员'], 'MEMBER')))
    const { wrapper } = await mountPage(Claims)
    expect(http.get).toHaveBeenCalledWith('/claims', { params: { scope: 'mine', page: 1, page_size: 20 } })
    expect(http.get).toHaveBeenCalledWith('/approval/flows', { params: { scope: 'EXPENSE' } })
    expect(wrapper.text()).toContain('报销与备用金')
    expect(button(wrapper, '备用金核销')).toBeTruthy()
  })

  it('TC-WEB-020 非委员看不到“备用金核销”按钮', async () => {
    http.get.mockImplementation(claimsRoutes(ME(['游客'])))
    const { wrapper } = await mountPage(Claims)
    expect(button(wrapper, '备用金核销')).toBeUndefined()
  })

  it('TC-WEB-021 报销提交：先上传发票(purpose=INVOICE)，再 POST /claims/reimbursements 带全部必填字段', async () => {
    http.get.mockImplementation(claimsRoutes(ME(['户主', '业委会委员'], 'MEMBER')))
    http.post.mockImplementation(async (url) => (url === '/attachments' ? { id: 'att-1' } : { id: 99 }))
    const { wrapper } = await mountPage(Claims)
    await wrapper.vm.uploadInvoice({ file: new File(['x'], 'inv.pdf') })
    const upload = http.post.mock.calls.find((c) => c[0] === '/attachments')
    expect(upload[1].get('purpose')).toBe('INVOICE')
    Object.assign(wrapper.vm.form, {
      type: 'REIMBURSEMENT', category:'办公及日常费用', amount: '300.50', reason: '购买灯泡', occurred_on: '2026-11-01',
      approval_flow_id: 7, account_id: 1
    })
    await wrapper.vm.create()
    await flushPromises()
    expect(http.post).toHaveBeenLastCalledWith('/claims/reimbursements', {
      category:'办公及日常费用', amount: '300.50', reason: '购买灯泡', occurred_on: '2026-11-01',
      invoice_ids: ['att-1'], approval_flow_id: 7, account_id: 1
    })
  })

  it('TC-WEB-022 备用金预借：POST /claims/advances 带 expected_usage / expected_settle_on', async () => {
    http.get.mockImplementation(claimsRoutes(ME(['户主', '业委会委员'], 'MEMBER')))
    http.post.mockResolvedValue({ id: 5 })
    const { wrapper } = await mountPage(Claims)
    Object.assign(wrapper.vm.form, {
      type: 'ADVANCE', category:'办公及日常费用', amount: '1000.00', reason: '活动', expected_usage: '小区活动',
      expected_settle_on: '2026-12-01', approval_flow_id: 7, account_id: 1
    })
    await wrapper.vm.create()
    expect(http.post).toHaveBeenLastCalledWith('/claims/advances', {
      category:'办公及日常费用', amount: '1000.00', reason: '活动', expected_usage: '小区活动',
      expected_settle_on: '2026-12-01', approval_flow_id: 7, account_id: 1
    })
  })

  it('TC-WEB-023 核销：载入已通过未核销的预借与报销单，差额提示“多退/少补”，提交 POST /claims/settlements', async () => {
    http.get.mockImplementation(claimsRoutes(ME(['户主', '业委会委员'], 'MEMBER')))
    http.post.mockResolvedValue({ id: 30 })
    const { wrapper } = await mountPage(Claims)
    await wrapper.vm.openSettle()
    expect(http.get).toHaveBeenCalledWith('/claims', {
      params: { scope: 'mine', type: 'ADVANCE', status: 'APPROVED', unsettled:1, page:1, page_size: 100 } })
    expect(http.get).toHaveBeenCalledWith('/claims', {
      params: { scope: 'mine', type: 'REIMBURSEMENT', status: 'APPROVED', unsettled:1, page:1, page_size: 100 } })
    Object.assign(wrapper.vm.settle, {
      category:'办公及日常费用', advance_id: 11, reimbursement_ids: [12], reason: '活动核销', approval_flow_id: 7
    })
    expect(wrapper.vm.diffText).toContain('多退 ¥200.00')
    await wrapper.vm.submitSettle()
    expect(http.post).toHaveBeenLastCalledWith('/claims/settlements', {
      category:'办公及日常费用', advance_id: 11, reimbursement_ids: [12], reason: '活动核销', approval_flow_id: 7
    })
  })

  it('TC-WEB-024 差额文案：报销 1200 > 预借 1000 → 少补 ¥200.00；相等 → 刚好核销', async () => {
    http.get.mockImplementation(routeTable({
      '/me': ME(['户主', '业委会委员'], 'MEMBER'),
      '/claims': (arg) => ({ results: arg?.params?.type === 'ADVANCE'
        ? [{ id: 11, amount: '1000.00', reason: 'a', settlement_id: null }]
        : arg?.params?.type === 'REIMBURSEMENT'
          ? [{ id: 12, amount: '1200.00', reason: 'b', settlement_id: null },
             { id: 13, amount: '1000.00', reason: 'c', settlement_id: null }]
          : [] }),
      '/approval/flows': FLOWS
    }))
    const { wrapper } = await mountPage(Claims)
    await wrapper.vm.openSettle()
    wrapper.vm.settle.advance_id = 11
    wrapper.vm.settle.reimbursement_ids = [12]
    expect(wrapper.vm.diffText).toContain('少补 ¥200.00')
    wrapper.vm.settle.reimbursement_ids = [13]
    expect(wrapper.vm.diffText).toContain('刚好核销')
  })
})

describe('投票提交（CR-014）', () => {
  const POLL = {
    id: 5, title: '加装电梯调查', description: 'd', kind: 'SURVEY', status: 'OPEN',
    deadline: '2026-12-01T00:00:00Z', can_respond: true,
    questions: [
      { id: 1, title: '单选题', qtype: 'SINGLE', required: true, options: ['甲', '乙'] },
      { id: 2, title: '表态题', qtype: 'AGREE_OPPOSE_ABSTAIN', required: true, options: [] },
      { id: 3, title: '多选题', qtype: 'MULTI', required: false, options: ['a', 'b', 'c'] },
      { id: 4, title: '打分题', qtype: 'SCORE', required: false, options: [] }
    ]
  }

  it('滚动加载代表头像失败可重试同一页，总数与已加载头像保持独立', async () => {
    let enter
    vi.stubGlobal('IntersectionObserver', class {
      constructor(callback) { this.callback = callback }
      observe(el) { if (el.classList.contains('roster-more')) enter = this.callback }
      disconnect() {}
    })
    try {
      const pages = []
      const people = Array.from({ length: 33 }, (_, i) => ({ user_id: i+1, display_name: '代表' + i }))
      http.get.mockImplementation(routeTable({
        '/polls/5': { ...POLL, kind:'REP_VOTE', status:'CLOSED', results:{responses:33,participants:40,questions:[]} },
        '/polls/5/participants': ({params:{page, page_size}}) => {
          pages.push(page)
          if (pages.length === 2) throw new Error('网络中断')
          return { count:33, page_size, results:people.slice((page-1)*page_size, page*page_size) }
        }
      }))
      const { wrapper } = await mountPage(PollDetail, { path:'/polls/5' })
      await wrapper.get('button.toggle').trigger('click')
      await flushPromises()
      expect(wrapper.get('button.toggle').text()).toContain('33 人')
      expect(wrapper.findAll('.participant-person')).toHaveLength(32)
      enter([{isIntersecting:true}])
      enter([{isIntersecting:true}])
      await flushPromises()
      expect(wrapper.findAll('.participant-person')).toHaveLength(32)
      await wrapper.get('[role="alert"] button').trigger('click')
      await flushPromises()
      expect(pages).toEqual([1, 2, 2])
      expect(wrapper.findAll('.participant-person')).toHaveLength(33)
      expect(wrapper.find('.roster-more').exists()).toBe(false)
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('代表表决截止后仅显示头像，打开名片后可见授权实名和昵称', async () => {
    http.get.mockImplementation(routeTable({
      '/polls/5': { ...POLL, kind:'REP_VOTE', status:'CLOSED', creator_name:'王主任',
        attachments:[{id:'a',name:'预算.pdf'}], results:{responses:1,participants:3,questions:[]} },
      '/polls/5/participants': {results:[{user_id:8, display_name:'听竹',real_name:'张林',voted_at:'2026-10-10T01:00:00Z'}]},
      '/users/8/profile': {nickname:'听竹',real_name:'张林',signature:'邻里互助'}
    }))
    const { wrapper } = await mountPage(PollDetail, { path: '/polls/5' })
    expect(wrapper.text()).toContain('预算.pdf')
    expect(wrapper.text()).toContain('王主任')
    expect(http.get.mock.calls.some(c=>c[0].endsWith('/participants'))).toBe(false)
    await wrapper.find('button.toggle').trigger('click')
    await flushPromises()
    expect(wrapper.get('.participant-items').text()).not.toMatch(/听竹|张林|10-10|01:00/)
    expect(wrapper.get('button.toggle .roster-chevron').exists()).toBe(true)
    expect(wrapper.find('.participant-person').attributes('href')).toBe('/users/8/profile')
    await wrapper.find('.participant-person').trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain('邻里互助')
    expect(document.querySelector('.business').textContent).toContain('张林')
    wrapper.unmount()
  })

  it('意见收集从完整楼栋列表筛选，忽略切换前迟到的下一页', async () => {
    let finish
    const requests = []
    http.get.mockImplementation(routeTable({
      '/polls/5': { ...POLL, kind:'SURVEY', status:'CLOSED', results:{responses:33, questions:[]} },
      '/polls/5/participants': ({ params }) => {
        requests.push(params)
        if (params.building === '2') return { page_size:32, count:1, results:[{building:'2', specific_part:'2栋202'}] }
        if (params.page === 2) return new Promise(resolve => { finish = resolve })
        return {
          page_size:32, count:33, buildings:[{value:'1',count:32},{value:'2',count:1}],
          results:Array.from({length:32}, (_, i) => ({building:'1',specific_part:'1栋'+(101+i)}))
        }
      }
    }))
    const { wrapper } = await mountPage(PollDetail, { path:'/polls/5' })
    await wrapper.get('button.toggle').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('共 33 个专有部分')
    expect(wrapper.text()).not.toContain('部分历史反馈')
    await wrapper.get('.roster-more').trigger('click')
    await wrapper.findAll('.buildings button').find(b => b.text()==='2栋').trigger('click')
    await flushPromises()
    expect(requests[2]).toEqual({page:1, page_size:32, building:'2'})
    finish({page_size:32, count:33, results:[{building:'2', specific_part:'2栋202'}]})
    await flushPromises()
    expect(wrapper.get('.units').text()).toBe('2栋202')
    expect(wrapper.text()).toContain('共 1 个专有部分')
  })

  it('意见收集按楼栋筛选，不渲染个人资料或答卷', async () => {
    http.get.mockImplementation(routeTable({
      '/polls/5': { ...POLL, kind:'SURVEY', status:'CLOSED',results:{responses:2,questions:[]} },
      '/polls/5/participants': {results:[
        {building:'1',specific_part:'1栋101',display_name:'隐私姓名',answers:'秘密回答'},
        {building:'2',specific_part:'2栋202'}]}
    }))
    const { wrapper } = await mountPage(PollDetail, { path: '/polls/5' })
    await wrapper.find('button.toggle').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('1栋101')
    expect(wrapper.text()).not.toMatch(/隐私姓名|秘密回答/)
    await wrapper.findAll('button').find(b=>b.text()==='2栋').trigger('click')
    expect(wrapper.text()).toContain('2栋202')
    expect(wrapper.text()).not.toContain('1栋101')
  })

  it('切换专有部分隔离答案，提交冲突后显示本户实际提交人和答案', async () => {
    const units = [11, 12].map(unit_id => ({ unit_id, specific_part: '房屋' + unit_id, responded: false }))
    const response = { submitted_by: '住户甲', submitted_at: '2026-12-01T10:00:00Z',
      answers: [{ question_id: 1, value: '乙' }, { question_id: 2, value: 'DISAGREE' }] }
    http.get.mockResolvedValueOnce({ ...POLL, units }).mockResolvedValueOnce({
      ...POLL, units: [units[0], { ...units[1], responded: true, response }]
    })
    http.post.mockRejectedValueOnce({ code: 'ALREADY_VOTED', message: '本户已提交' })
    const { wrapper } = await mountPage(PollDetail, { path: '/polls/5' })
    wrapper.vm.answers[1] = '乙'
    wrapper.vm.unitId = 12
    await flushPromises()
    expect(wrapper.vm.answers[1]).toBe('')
    wrapper.vm.answers[1] = '甲'
    wrapper.vm.answers[2] = 'AGREE'
    await button(wrapper, '一键提交').trigger('click')
    expect(wrapper.text()).toContain('房屋12')
    await button(wrapper, '确认提交').trigger('click')
    await flushPromises()
    expect(http.post).toHaveBeenCalledWith('/polls/5/responses', expect.objectContaining({ unit_id: 12 }))
    expect(wrapper.text()).toContain('住户甲')
    expect(wrapper.text()).toContain('反对')
    expect(button(wrapper, '一键提交')).toBeUndefined()
    wrapper.vm.unitId = 11
    await flushPromises()
    expect(wrapper.vm.answers[1]).toBe('乙')
    expect(wrapper.text()).not.toContain('住户甲')
  })

  it('TC-WEB-025 按题型渲染并“一键提交”：POST /polls/5/responses，体为 {answers:[{question_id,value}]}', async () => {
    http.get.mockImplementation(routeTable({ '/polls/5': POLL }))
    http.post.mockResolvedValue({})
    const { wrapper } = await mountPage(PollDetail, { path: '/polls/5' })
    const text = wrapper.text()
    for (const t of ['加装电梯调查', '单选题', '表态题', '多选题', '打分题', '调查']) expect(text).toContain(t)
    wrapper.vm.answers[1] = '甲'
    wrapper.vm.answers[2] = 'AGREE'
    wrapper.vm.answers[3] = ['a', 'c']
    wrapper.vm.answers[4] = 5
    await flushPromises()
    await button(wrapper, '一键提交').trigger('click')
    expect(http.post).not.toHaveBeenCalled()
    await button(wrapper, '确认提交').trigger('click')
    await flushPromises()
    expect(http.post).toHaveBeenCalledWith('/polls/5/responses', {
      answers: [
        { question_id: 1, value: '甲' },
        { question_id: 2, value: 'AGREE' },
        { question_id: 3, value: ['a', 'c'] },
        { question_id: 4, value: '5' }
      ]
    })
  })

  it('TC-WEB-026 未填写的选答题不提交；已作答（my_response）时不显示提交按钮并回填答案', async () => {
    http.get.mockImplementation(routeTable({
      '/polls/5': { ...POLL, my_response: [
        { question_id: 1, value: '乙' }, { question_id: 3, value: 'a,c' }, { question_id: 4, value: '4' }] }
    }))
    const { wrapper } = await mountPage(PollDetail, { path: '/polls/5' })
    expect(button(wrapper, '一键提交')).toBeUndefined()
    expect(wrapper.text()).toContain('你已提交')
    expect(wrapper.vm.answers[1]).toBe('乙')
    expect(wrapper.vm.answers[3]).toEqual(['a', 'c'])
    expect(wrapper.vm.answers[4]).toBe(4)
  })

  it('TC-WEB-027 截止后“查看结果”：GET /polls/5/result，展示意见份数与选项占比', async () => {
    http.get.mockImplementation(routeTable({
      '/polls/5': { ...POLL, status: 'CLOSED', can_respond: false },
      '/polls/5/result': { results: { responses: 1, participants: 3, questions: [
        { id: 1, title: '单选题', options: [{ value: '甲', count: 1, percentage: 100.0 }, { value: '乙', count: 0, percentage: 0.0 }] }] } }
    }))
    const { wrapper } = await mountPage(PollDetail, { path: '/polls/5' })
    await button(wrapper, '查看结果').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('汇总结果（1 份意见）')
    expect(wrapper.text()).toContain('甲：1（100%）')
  })
})

describe('验证码发送提示', () => {
  it.each([
    ['登录', Login, vm => vm.sendCode()],
    ['注册', Register, vm => vm.send()],
    ['绑定', MePhone, vm => vm.sendBindCode()],
    ['换绑', MePhone, vm => vm.sendChangeCode('13900000000')],
    ['注销', MeCancel, vm => vm.sendCancelCode()]
  ])('%s短信仅发送成功后提示签名', async (_, page, send) => {
    http.get.mockResolvedValue({})
    http.post.mockRejectedValueOnce(new Error('短信发送失败')).mockResolvedValueOnce({})
    const { wrapper } = await mountPage(page)
    const success = vi.spyOn(ElMessage, 'success').mockImplementation(() => {})
    try {
      await send(wrapper.vm)
      expect(success).not.toHaveBeenCalled()
      await send(wrapper.vm)
      expect(success).toHaveBeenCalledWith('验证码已发送，请留意「恒创联众」签名的短信')
    } finally {
      success.mockRestore()
      wrapper.unmount()
    }
  })

  it('邮箱找回密码只提示查看邮箱', async () => {
    http.post.mockResolvedValueOnce({})
    const { wrapper } = await mountPage(ForgotPassword)
    wrapper.vm.form.email = 'owner@example.com'
    await wrapper.vm.send()
    expect(document.body.textContent).toContain('验证码已发送，请查看邮箱')
    expect(document.body.textContent).not.toContain('恒创联众')
    wrapper.unmount()
  })
})

describe('绑定 / 换绑手机号（CR-019）', () => {
  it('TC-WEB-028 已有手机号 → 标题统一为“绑定手机”；换绑 POST /me/phone/change，合并时换用新令牌并重取 /me', async () => {
    http.get.mockImplementation(routeTable({
      '/me/profile': { nickname: '张三', gender: 0, phone: '138****0000', email: null },
      '/me': ME(['户主'])
    }))
    http.post.mockResolvedValue({ merged: true, token: 'MERGED-TOKEN', user: { id: 2 } })
    // 拆分同步：手机号区块迁为独立页 /me/phone（MePhone），原挂载 Me 整页
    const { wrapper } = await mountPage(MePhone)
    const titles = wrapper.findAll('h1').map((h) => h.text())
    expect(titles).toContain('绑定手机')
    expect(titles).not.toContain('更换手机号')
    Object.assign(wrapper.vm.change, {
      oldPhone: '13800000000', newPhone: '13900000000', oldCode: '111111', newCode: '222222'
    })
    await wrapper.vm.changePhone()
    await flushPromises()
    expect(http.post).toHaveBeenCalledWith('/me/phone/change', {
      old_phone: '13800000000', new_phone: '13900000000', old_code: '111111', new_code: '222222'
    })
    expect(useAuthStore().token).toBe('MERGED-TOKEN')
    expect(localStorage.getItem('ocap_token')).toBe('MERGED-TOKEN')
    expect(http.get).toHaveBeenCalledWith('/me', { params: undefined })
  })

  it('TC-WEB-029 无手机号（仅微信登录）→ 标题统一为“绑定手机”；发码 POST /me/codes，绑定 POST /me/phone/bind；未合并不换令牌', async () => {
    http.get.mockImplementation(routeTable({
      '/me/profile': { nickname: '微信用户', gender: 0, phone: null, email: null },
      '/me': ME(['游客'])
    }))
    http.post.mockResolvedValue({ merged: false, phone: '139****0000' })
    // 拆分同步：手机号区块迁为独立页 /me/phone（MePhone），原挂载 Me 整页
    const { wrapper } = await mountPage(MePhone)
    const titles = wrapper.findAll('h1').map((h) => h.text())
    expect(titles).toContain('绑定手机')
    expect(titles).not.toContain('更换手机号')
    Object.assign(wrapper.vm.bind, { phone: '13900000000', code: '123456' })
    await wrapper.vm.sendBindCode()
    expect(http.post).toHaveBeenCalledWith('/me/codes', { purpose: 'BIND_PHONE', target: '13900000000' })
    await wrapper.vm.bindPhone()
    await flushPromises()
    expect(http.post).toHaveBeenLastCalledWith('/me/phone/bind', { phone: '13900000000', code: '123456' })
    expect(useAuthStore().token).toBe('tok')
  })

  it('TC-WEB-030 改密字段 PUT /me/password {password,password_confirm}；注销带 phone 与 code', async () => {
    http.get.mockImplementation(routeTable({
      '/me/profile': { nickname: 'x', gender: 0, phone: '138****0000', email: null }
    }))
    http.put.mockResolvedValue({})
    http.post.mockResolvedValue({})
    // 拆分同步：改密迁为 /me/password（MePassword），注销迁为 /me/cancel（MeCancel），两页各自挂载
    const pw = await mountPage(MePassword)
    Object.assign(pw.wrapper.vm.pwd, { current: '', password: 'Ocap2026pass', confirm: 'Ocap2026pass' })
    await pw.wrapper.vm.savePassword()
    expect(http.put).toHaveBeenCalledWith('/me/password', { password: 'Ocap2026pass', password_confirm: 'Ocap2026pass' })
    const cc = await mountPage(MeCancel)
    Object.assign(cc.wrapper.vm.cancel, { phone: '13800000000', code: '654321' })
    await cc.wrapper.vm.cancelAccount()
    expect(http.post).toHaveBeenCalledWith('/me/cancel', { phone: '13800000000', code: '654321' })
  })
})
