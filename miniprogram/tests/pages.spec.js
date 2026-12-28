// TC-MP-014~：关键页面脚本与模板在 jsdom 中挂载（真实页面 + 真实 api.js/http.js/store；桩 uni 全局对象与 uni-app 生命周期钩子）。
// 说明：uni 运行时与微信真机行为不在此覆盖，见 e2e_test_report 人工验证清单。
import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, respondWith, requests, byText } from './helpers.js'
import Index from '../pages/index/index.vue'
import Claims from '../pages/claims/index.vue'
import PollDetail from '../pages/polls/detail.vue'
import Phone from '../pages/phone/index.vue'
import Login from '../pages/login/index.vue'
import Auth from '../pages/auth/index.vue'
import CancelPane from '../pages/account/panes/CancelPane.vue'
import ProfileSetup from '../pages/profile-setup/index.vue'
import ProfilePane from '../pages/account/panes/ProfilePane.vue'
import { useAuthStore } from '@/store/auth'

// position：业委会职务（成员才能发起报销/备用金、查看待办，REQ-FUNC-146/157）；summary：汇总身份（IFC-262）
const ME = (labels, phone = '138****0000', position = null, summary = { code: 'GUEST', label: '游客' }) => ({
  profile: { id: 1, nickname: '张三', phone },
  identities: {
    is_guest: labels.includes('游客'), units: [], labels, summary,
    committee: position ? { position, term_end: '2027-01-01' } : null
  }
})
const MEMBER_ME = ME(['户主', '业委会委员'], undefined, 'MEMBER', { code: 'MEMBER', label: '委员' })

describe('首页身份显示（CR-012）', () => {
  it('TC-MP-014 显示昵称与汇总身份 identities.summary；加载待办与公开决议', async () => {
    respondWith({
      'GET /me': MEMBER_ME,
      'GET /approval/tasks': { results: [{ instance_id: 3, scope: 'EXPENSE', subject_title: '报销#1' }] },
      'GET /resolutions': { results: [{ id: 1, title: '加装电梯决议', status: 'APPROVED' }] }
    })
    const { wrapper } = await mountPage(Index)
    await wrapper.findAll('.feed-tab')[1].trigger('click')
    const text = wrapper.text()
    expect(text).toMatch(/(早上|中午|下午|晚上)好，张三/)
    expect(text).toContain('身份：委员') // REQ-FUNC-149：汇总身份取最高一项
    expect(text).toContain('报销#1')
    expect(text).toContain('加装电梯决议')
    expect(requests().find((r) => r.path === '/resolutions').data).toEqual({ scope: 'public', discovery: 1, page_size: 3 })
  })

  it('TC-MP-015 游客：身份显示“游客”；待办接口 403 时按空处理，不抛错', async () => {
    uni.request.mockImplementation(({ url, success }) => {
      const path = url.replace('/api/v1', '')
      if (path === '/me') return success({ statusCode: 200, data: ME(['游客']) })
      if (path === '/approval/tasks') return success({ statusCode: 403, data: { code: 'FORBIDDEN', message: 'x' } })
      return success({ statusCode: 200, data: { results: [] } })
    })
    const { wrapper } = await mountPage(Index)
    expect(wrapper.text()).toContain('身份：游客')
    // REQ-FUNC-157：非成员看不到“待办”卡片，也不会请求待办接口
    expect(wrapper.text()).not.toContain('暂无审批待办')
    expect(requests().some((r) => r.path === '/approval/tasks')).toBe(false)
  })

  it('TC-MP-015b 成员：待办接口 403 时任务卡隐藏，不抛错', async () => {
    uni.request.mockImplementation(({ url, success }) => {
      const path = url.replace('/api/v1', '')
      if (path === '/me') return success({ statusCode: 200, data: MEMBER_ME })
      if (path === '/approval/tasks') return success({ statusCode: 403, data: { code: 'FORBIDDEN', message: 'x' } })
      return success({ statusCode: 200, data: { results: [] } })
    })
    const { wrapper } = await mountPage(Index)
    expect(wrapper.find('.home-todo').exists()).toBe(false)
    expect(wrapper.text()).toContain('业委会工作台')
  })

  it('TC-MP-016 与窄屏 Web 一样进入待办列表处理，不在首页直接审批', async () => {
    respondWith({
      'GET /me': MEMBER_ME,
      'GET /approval/tasks': { results: [{ instance_id: 3, scope: 'EXPENSE', subject_title: '报销#1' }] },
      'GET /resolutions': { results: [] },
      'POST /approval/instances/3/decision': {}
    })
    const { wrapper } = await mountPage(Index)
    await wrapper.get('.home-actions .home-approval').trigger('click')
    await flushPromises()
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/approvals/detail?id=3' })
    expect(requests().find((r) => r.method === 'POST')).toBeUndefined()
  })
})

describe('报销与核销表单（CR-013）', () => {
  const routes = {
    'GET /me': MEMBER_ME,
    'GET /approval/flows': { results: [{ id: 7, name: '报销流程' }] },
    'GET /ledger/categories': [{direction:'EXPENSE',name:'公共设施维修'}],
    'GET /ledger/accounts/summary': { accounts: [{ id: 5, name: '基本账户', is_default: true }] },
    'POST /attachments': {}
  }
  const claimsList = (data) => ({
    results: data?.type === 'ADVANCE'
      ? [{ id: 11, type: 'ADVANCE', amount: '1000.00', reason: '活动备用金', status: 'APPROVED', settlement_id: null }]
      : data?.type === 'REIMBURSEMENT'
        ? [{ id: 12, type: 'REIMBURSEMENT', amount: '1200.00', reason: '购物', status: 'APPROVED', settlement_id: null }]
        : []
  })

  it('TC-MP-017 onShow 拉取 scope=mine 列表与 EXPENSE 审批流程', async () => {
    respondWith({ ...routes, 'GET /claims': claimsList })
    const { wrapper } = await mountPage(Claims)
    const gets = requests().filter((r) => r.method === 'GET')
    expect(gets.find((r) => r.path === '/approval/flows').data).toEqual({ scope: 'EXPENSE' })
    expect(gets.filter((r) => r.path === '/claims').map((r) => r.data)).toEqual([
      { scope: 'mine', page: 1, page_size: 20 },
      { scope: 'mine', type: 'ADVANCE', status: 'APPROVED', unsettled: 1, page: 1, page_size: 100 },
      { scope: 'mine', type: 'REIMBURSEMENT', status: 'APPROVED', unsettled: 1, page: 1, page_size: 100 }
    ])
    expect(wrapper.text()).toContain('我的申请')
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false)
    expect(wrapper.find('textarea').exists()).toBe(false)
  })

  it('TC-MP-018 报销提交：选发票(uni.chooseImage+uploadFile) → POST /claims/reimbursements 带全部必填字段', async () => {
    respondWith({ ...routes, 'GET /claims': claimsList, 'POST /claims/reimbursements': { id: 1 } })
    uni.chooseImage.mockImplementation(({ success }) => success({ tempFilePaths: ['/tmp/inv.png'] }))
    uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: '{"id":"att-1"}' }))
    const { wrapper } = await mountPage(Claims)
    await wrapper.get('.wb-grid .wb-card').trigger('click')
    await byText(wrapper, 'button', '拍照').trigger('click')
    await flushPromises()
    expect(uni.uploadFile.mock.calls[0][0]).toMatchObject({ formData: { purpose: 'INVOICE' } })
    wrapper.vm.amount = '300.50'
    await wrapper.get('.category-field .wb-field').trigger('click')
    await wrapper.get('.category-option').trigger('click')
    wrapper.vm.reason = '购买灯泡'
    wrapper.vm.occurredOn = '2026-11-01'
    wrapper.vm.pickFlow({ detail: { value: 0 } })
    await byText(wrapper, 'button', '提交').trigger('click')
    await flushPromises()
    const post = requests().find((r) => r.path === '/claims/reimbursements')
    expect(post.data).toEqual({
      category: '公共设施维修', amount: '300.50', reason: '购买灯泡', occurred_on: '2026-11-01',
      invoice_ids: ['att-1'], approval_flow_id: 7, account_id: 5
    })
  })

  it('TC-MP-019 未选审批流程时不发请求并提示', async () => {
    respondWith({ ...routes, 'GET /claims': claimsList })
    const { wrapper } = await mountPage(Claims)
    wrapper.vm.amount = '1.00'
    await wrapper.vm.create()
    expect(requests().some((r) => r.method === 'POST')).toBe(false)
    expect(uni.showToast).toHaveBeenCalledWith({ title: '请选择审批流程', icon: 'none' })
  })

  it('TC-MP-020 备用金预借：POST /claims/advances 带 expected_usage / expected_settle_on', async () => {
    respondWith({ ...routes, 'GET /claims': claimsList, 'POST /claims/advances': { id: 2 } })
    const { wrapper } = await mountPage(Claims)
    wrapper.vm.openCreate(1)
    wrapper.vm.pickFlow({ detail: { value: 0 } })
    wrapper.vm.amount = '1000.00'
    wrapper.vm.reason = '活动'
    wrapper.vm.category = '公共设施维修'
    wrapper.vm.expectedUsage = '小区活动'
    wrapper.vm.expectedSettleOn = wrapper.vm.tomorrow
    await wrapper.vm.create()
    expect(requests().find((r) => r.path === '/claims/advances').data).toEqual({
      category: '公共设施维修', amount: '1000.00', reason: '活动', expected_usage: '小区活动',
      expected_settle_on: wrapper.vm.tomorrow, approval_flow_id: 7, account_id: 5
    })
  })

  it('TC-MP-021 核销：差额“应补付 ¥200.00”，POST /claims/settlements { advance_id, reimbursement_ids, reason, approval_flow_id }', async () => {
    respondWith({ ...routes, 'GET /claims': claimsList, 'POST /claims/settlements': { id: 3 } })
    const { wrapper } = await mountPage(Claims)
    await byText(wrapper, 'view.wb-link', '去核销').trigger('click')
    wrapper.vm.pickFlow({ detail: { value: 0 } })
    wrapper.vm.settle.reimbursementIds = [12]
    wrapper.vm.settle.category = '公共设施维修'
    wrapper.vm.settle.reason = '活动核销'
    expect(wrapper.vm.diffText).toBe('应补付 ¥200.00')
    await wrapper.vm.submitSettle()
    expect(requests().find((r) => r.path === '/claims/settlements').data).toEqual({
      category: '公共设施维修', advance_id: 11, reimbursement_ids: [12], reason: '活动核销', approval_flow_id: 7, account_id: 5
    })
  })
})

describe('投票提交（CR-014）', () => {
  const POLL = {
    id: 5, title: '加装电梯调查', description: 'd', status: 'OPEN', deadline: '2026-12-01', can_respond: true,
    questions: [
      { id: 1, title: '单选题', qtype: 'SINGLE', required: true, options: ['甲', '乙'] },
      { id: 2, title: '表态题', qtype: 'AGREE_OPPOSE_ABSTAIN', required: true, options: [] },
      { id: 3, title: '多选题', qtype: 'MULTI', required: false, options: ['a', 'b'] },
      { id: 4, title: '打分题', qtype: 'SCORE', required: false, options: [] }
    ]
  }

  it('代表头像滚动到末尾才加载下一批，重复回调不重复请求', async () => {
    let enter
    const previous = uni.createIntersectionObserver
    uni.createIntersectionObserver = () => ({
      relativeToViewport() { return this },
      observe(selector, callback) { if (selector === '.roster-more') enter = callback },
      disconnect() {}
    })
    try {
      const people = Array.from({ length: 33 }, (_, i) => ({ user_id: i + 1, display_name: '代表' + i }))
      respondWith({
        'GET /polls/5': { ...POLL, kind:'REP_VOTE', status:'CLOSED', results:{responses:33,participants:40,questions:[]} },
        'GET /polls/5/participants': ({page, page_size}) => ({
          count: 33, page_size, results: people.slice((page-1)*page_size, page*page_size)
        })
      })
      const { wrapper } = await mountPage(PollDetail, { query: {id:'5'} })
      const toggle = wrapper.get('.res-toggle')
      expect(toggle.get('.roster-chevron').classes()).not.toContain('up')
      await toggle.trigger('click')
      await flushPromises()
      expect(toggle.get('.roster-chevron').classes()).toContain('up')
      expect(wrapper.findAll('.res-person')).toHaveLength(32)
      enter({ intersectionRatio: 1 })
      enter({ intersectionRatio: 1 })
      await flushPromises()
      expect(wrapper.findAll('.res-person')).toHaveLength(33)
      expect(wrapper.find('.roster-more').exists()).toBe(false)
      expect(requests().filter(r=>r.path.endsWith('/participants')).map(r=>r.data)).toEqual([
        {page:1, page_size:32}, {page:2, page_size:32}
      ])
    } finally {
      uni.createIntersectionObserver = previous
    }
  })

  it('代表表决截止后仅显示头像，打开名片后可见授权实名和昵称', async () => {
    respondWith({
      'GET /polls/5': { ...POLL, kind:'REP_VOTE', status:'CLOSED', creator_name:'王主任',
        attachments:[{id:'a',name:'预算.pdf'}], results:{responses:1,participants:3,questions:[]} },
      'GET /polls/5/participants': {results:[{user_id:8, display_name:'听竹',real_name:'张林',voted_at:'2026-10-10T01:00:00Z'}]},
      'GET /users/8/profile': {nickname:'听竹',real_name:'张林',signature:'邻里互助'}
    })
    const { wrapper } = await mountPage(PollDetail, { query: {id:'5'} })
    expect(wrapper.text()).toContain('预算.pdf')
    expect(wrapper.text()).toContain('王主任')
    expect(requests().some(r=>r.path.endsWith('/participants'))).toBe(false)
    await wrapper.find('.res-toggle').trigger('click')
    await flushPromises()
    expect(wrapper.get('.res-people').text()).not.toMatch(/听竹|张林|10-10|01:00/)
    expect(wrapper.get('.res-toggle .roster-chevron').exists()).toBe(true)
    await wrapper.find('.res-person').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('个人名片')
    expect(wrapper.text()).toContain('邻里互助')
    expect(wrapper.get('.res-business').text()).toContain('张林')
  })

  it('意见收集按楼栋筛选，不渲染个人资料或答卷', async () => {
    respondWith({
      'GET /polls/5': { ...POLL, kind:'SURVEY', status:'CLOSED',results:{responses:2,questions:[]} },
      'GET /polls/5/participants': {results:[
        {building:'1',specific_part:'1栋101',display_name:'隐私姓名',answers:'秘密回答'},
        {building:'2',specific_part:'2栋202'}]}
    })
    const { wrapper } = await mountPage(PollDetail, { query: {id:'5'} })
    await wrapper.find('[role="button"][aria-expanded]').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('1栋101')
    expect(wrapper.text()).not.toMatch(/隐私姓名|秘密回答/)
    await wrapper.findAll('button').find(b=>b.text()==='2栋').trigger('click')
    expect(wrapper.text()).toContain('2栋202')
    expect(wrapper.text()).not.toContain('1栋101')
  })

  it('多户可查看本户答案，另一户独立提交并携带专有部分编号', async () => {
    const units = [
      { unit_id: 11, specific_part: '一栋101', responded: true, response: {
        submitted_by: '住户甲', submitted_at: '2026-12-01T10:00:00Z',
        answers: [{ question_id: 2, value: 'DISAGREE' }] } },
      { unit_id: 12, specific_part: '一栋102', responded: false }
    ]
    respondWith({ 'GET /polls/5': { ...POLL, kind: 'SURVEY', units }, 'POST /polls/5/responses': {} })
    const { wrapper } = await mountPage(PollDetail, { query: { id: '5' } })
    expect(wrapper.text()).toContain('一栋102')
    await byText(wrapper, '.answer', '甲').trigger('click')
    await byText(wrapper, '.answer', '同意').trigger('click')
    wrapper.vm.switchUnit({ detail: { value: 0 } })
    await flushPromises()
    expect(wrapper.text()).toContain('住户甲')
    expect(wrapper.text()).toContain('反对')
    expect(wrapper.find('.wb-dock').exists()).toBe(false)
    wrapper.vm.switchUnit({ detail: { value: 1 } })
    await flushPromises()
    expect(wrapper.text()).not.toContain('住户甲')
    await byText(wrapper, 'button', '提交答卷').trigger('click')
    await byText(wrapper, 'button', '确认提交').trigger('click')
    await flushPromises()
    expect(requests().find(r => r.method === 'POST').data).toEqual({ unit_id: 12, answers: [
      { question_id: 1, value: '甲' }, { question_id: 2, value: 'AGREE' }
    ] })
  })

  it('TC-MP-022 onLoad 取 id 拉详情；作答后 POST /polls/5/responses，体为 {answers:[{question_id,value}]}', async () => {
    respondWith({ 'GET /polls/5': POLL, 'POST /polls/5/responses': {} })
    const { wrapper } = await mountPage(PollDetail, { query: { id: '5' } })
    expect(wrapper.text()).toContain('加装电梯调查')
    await byText(wrapper, 'button', '提交').trigger('click')
    expect(wrapper.get('#q-1').text()).toContain('请先完成这道必答题')
    for (const label of ['甲','同意','a','b','5']) await byText(wrapper,'.answer',label).trigger('click')
    await byText(wrapper, 'button', '提交').trigger('click')
    expect(requests().find(r=>r.method==='POST')).toBeUndefined()
    expect(wrapper.get('[role="dialog"]').text()).toContain('a、b')
    await byText(wrapper, 'button', '确认提交').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('你已提交')
    const post = requests().find((r) => r.method === 'POST')
    expect(post.path).toBe('/polls/5/responses')
    expect(post.data).toEqual({ answers: [
      { question_id: 1, value: '甲' }, { question_id: 2, value: 'AGREE' },
      { question_id: 3, value: ['a', 'b'] }, { question_id: 4, value: '5' }
    ] })
  })

  it('TC-MP-023 已作答隐藏提交按钮；截止后直接展示选项占比', async () => {
    respondWith({
      'GET /polls/5': { ...POLL, status: 'CLOSED', can_respond: false, my_response: [{ question_id: 1, value: '甲' }] },
      'GET /polls/5/result': { results: { responses: 1, participants: 3, questions: [
        { id: 1, title: '单选题', options: [{ value: '甲', count: 1, percentage: 100.0 }] }] } }
    })
    const { wrapper } = await mountPage(PollDetail, { query: { id: '5' } })
    expect(wrapper.text()).toContain('你已提交')
    expect(byText(wrapper, 'button', '提交')?.text()).not.toBe('提交')
    expect(wrapper.get('.res-option').text()).toContain('甲1 票 · 100%')
    expect(requests().filter(r=>r.path==='/polls/5/result')).toHaveLength(1)
  })
})

describe('验证码发送提示', () => {
  it.each([
    ['登录', Login, '获取验证码', '手机号'],
    ['注册', Login, '获取验证码', '手机号'],
    ['绑定', Phone, '发送验证码', '手机号'],
    ['换绑原号', Phone, '发送原号验证码', '原手机号'],
    ['换绑新号', Phone, '发送新号验证码', '新手机号'],
    ['注销', CancelPane, '发送注销验证码', '已绑定的手机号']
  ])('%s短信仅发送成功后提示签名', async (scene, page, label, placeholder) => {
    const routes = { 'GET /me': ME(['游客'], scene === '绑定' ? null : '138****0000') }
    respondWith(routes)
    const { wrapper } = await mountPage(page)
    if (page === Login) {
      wrapper.vm.privacyAgreed = true
      await wrapper.get(scene === '注册' ? '.login-register' : '#login-tab-code').trigger('click')
    }
    if (scene === '换绑新号') {
      await wrapper.get('[placeholder="原手机号"]').setValue('13800000000')
      await wrapper.get('[placeholder="原号验证码"]').setValue('111111')
      await byText(wrapper,'button','下一步').trigger('click')
    }
    if (scene === '注销') await byText(wrapper,'button','继续注销').trigger('click')
    await wrapper.get('input[placeholder="' + placeholder + '"]').setValue('13900000000')
    const send = byText(wrapper, 'button', label)
    await send.trigger('click')
    await flushPromises()
    const notice = expect.objectContaining({ title: '验证码已发送，请留意「恒创联众」签名的短信', icon: 'none' })
    expect(uni.showToast).not.toHaveBeenCalledWith(notice)
    respondWith({ ...routes, 'POST /auth/codes': {}, 'POST /me/codes': {} })
    await send.trigger('click')
    await flushPromises()
    expect(uni.showToast).toHaveBeenCalledWith(notice)
    wrapper.unmount()
  })

  it('邮箱找回密码只提示查看邮箱', async () => {
    respondWith({ 'POST /auth/codes': {} })
    const { wrapper } = await mountPage(Auth, { query: { mode: 'reset' } })
    wrapper.vm.form.email = 'owner@example.com'
    await wrapper.vm.send()
    expect(uni.showToast).toHaveBeenCalledWith(expect.objectContaining({ title: '验证码已发送，请查看邮箱' }))
    expect(uni.showToast).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })
})

describe('绑定 / 换绑手机号（CR-019）', () => {
  it('TC-MP-024 无手机号：显示绑定表单；发码用途 BIND_PHONE；绑定未合并不换令牌', async () => {
    respondWith({
      'GET /me': ME(['游客'], null),
      'POST /me/codes': {}, 'POST /me/phone/bind': { merged: false, phone: '139****0000' }
    })
    const { wrapper } = await mountPage(Phone)
    expect(wrapper.text()).toContain('绑定手机')
    expect(wrapper.text()).not.toContain('更换手机号')
    // MOD-182：手机号表单抽为 PhonePane，页面壳无内部状态，改由输入框驱动
    await wrapper.find('input[placeholder="手机号"]').setValue('13900000000')
    await wrapper.find('input[placeholder="验证码"]').setValue('123456')
    await byText(wrapper, 'button', '发送验证码').trigger('click')
    await flushPromises()
    await byText(wrapper, 'button', '绑定').trigger('click')
    await flushPromises()
    const posts = requests().filter((r) => r.method === 'POST')
    expect(posts[0]).toMatchObject({ path: '/me/codes', data: { purpose: 'BIND_PHONE', target: '13900000000' } })
    expect(posts[1]).toMatchObject({ path: '/me/phone/bind', data: { phone: '13900000000', code: '123456' } })
    expect(uni.getStorageSync('ocap_token')).toBe('tok')
  })

  it('TC-MP-025 已有手机号：显示更换表单；POST /me/phone/change；合并后换用返回的新令牌', async () => {
    respondWith({
      'GET /me': ME(['户主']),
      'POST /me/phone/change': { merged: true, token: 'MERGED', user: { id: 2 } }
    })
    const { wrapper } = await mountPage(Phone)
    expect(wrapper.text()).toContain('绑定手机')
    expect(wrapper.text()).not.toContain('更换手机号')
    await wrapper.find('input[placeholder="原手机号"]').setValue('13800000000')
    await wrapper.find('input[placeholder="原号验证码"]').setValue('111111')
    await byText(wrapper,'button','下一步').trigger('click')
    expect(requests().some(r=>r.path==='/me/phone/change')).toBe(false)
    await wrapper.find('input[placeholder="新手机号"]').setValue('13900000000')
    await wrapper.find('input[placeholder="新号验证码"]').setValue('222222')
    await byText(wrapper, 'button', '更换').trigger('click')
    await flushPromises()
    expect(requests().find((r) => r.path === '/me/phone/change').data).toEqual({
      old_phone: '13800000000', new_phone: '13900000000', old_code: '111111', new_code: '222222' })
    expect(uni.getStorageSync('ocap_token')).toBe('MERGED')
    expect(useAuthStore().token).toBe('MERGED')
  })
})

describe('登录（CR-020）', () => {
  it('TC-MP-026 密码登录：POST /auth/login/password；is_new 为 false 进首页', async () => {
    respondWith({
      'POST /auth/login/password': { token: 'T', user: { id: 1 }, is_new: false },
      'GET /me': ME(['户主'])
    })
    const { wrapper } = await mountPage(Login, { token: '' })
    wrapper.vm.mode = 'password'
    await flushPromises()
    wrapper.vm.identifier = 'acc'
    wrapper.vm.password = 'pw'
    wrapper.vm.privacyAgreed = true
    await wrapper.vm.loginPassword()
    expect(requests()[0]).toMatchObject({ path: '/auth/login/password', data: { identifier: 'acc', password: 'pw' } })
    expect(uni.getStorageSync('ocap_token')).toBe('T')
    expect(uni.reLaunch).toHaveBeenCalledWith({ url: '/pages/index/index' })
  })

  it('TC-MP-027 验证码登录：登录响应 is_new=true 进入头像昵称设置页', async () => {
    respondWith({
      'POST /auth/login/code': { token: 'T2', user: { id: 2 }, is_new: true },
      'GET /me': ME(['游客'])
    })
    const { wrapper } = await mountPage(Login, { token: '' })
    wrapper.vm.phone = '13800000001'
    wrapper.vm.code = '123456'
    wrapper.vm.privacyAgreed = true
    await wrapper.vm.loginCode()
    expect(requests()[0]).toMatchObject({ path: '/auth/login/code', data: { phone: '13800000001', code: '123456' } })
    expect(uni.reLaunch).toHaveBeenCalledWith({ url: '/pages/profile-setup/index' })
  })
})

describe('首次微信登录后设置头像昵称（US-070）', () => {
  it('微信一键登录的新用户可跳过资料设置，已有账号直接进入首页', async () => {
    let firstLogin = true
    respondWith({
      'POST /auth/wechat/miniapp': () => ({ token: 'WX', is_new: firstLogin }),
      'GET /me': ME(['游客'])
    })
    uni.login.mockImplementation(({ success }) => success({ code: 'wx-code' }))
    const first = await mountPage(Login, { token: '' })
    first.wrapper.vm.privacyAgreed = true
    first.wrapper.vm.loginWechat()
    await flushPromises()
    expect(uni.reLaunch).toHaveBeenLastCalledWith({ url: '/pages/profile-setup/index' })
    first.wrapper.unmount()

    const setup = await mountPage(ProfileSetup)
    await setup.wrapper.findAll('button').find(button => button.text() === '稍后设置').trigger('click')
    expect(uni.reLaunch).toHaveBeenLastCalledWith({ url: '/pages/index/index' })
    expect(requests().filter(row => row.path === '/me/profile')).toHaveLength(0)
    expect(uni.uploadFile).not.toHaveBeenCalled()
    setup.wrapper.unmount()

    firstLogin = false
    const returning = await mountPage(Login, { token: '' })
    returning.wrapper.vm.privacyAgreed = true
    returning.wrapper.vm.loginWechat()
    await flushPromises()
    expect(uni.reLaunch).toHaveBeenLastCalledWith({ url: '/pages/index/index' })
  })

  it('TC-MP-028 设置页：选择头像回填预览；保存 PATCH /me/profile 昵称和头像 后进入首页（AC-070-01）', async () => {
    respondWith({ 'PATCH /me/profile': { nickname: '微信小明' } })
    const { wrapper } = await mountPage(ProfileSetup)
    uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: '{"id":9}' }))
    await wrapper.get('button[open-type="chooseAvatar"]').trigger('chooseavatar', { detail: { avatarUrl: 'wxfile://tmp_avatar.png' } })
    expect(wrapper.get('input').attributes('type')).toBe('nickname')
    await wrapper.get('form').trigger('submit', { detail: { value: { nickname: '微信小明' } } })
    await flushPromises()
    expect(wrapper.vm.avatarUrl).toBe('wxfile://tmp_avatar.png')
    expect(requests()[0]).toMatchObject({ method: 'PATCH', path: '/me/profile', data: { nickname: '微信小明', avatar_attachment_id: 9 } })
    expect(uni.reLaunch).toHaveBeenCalledWith({ url: '/pages/index/index' })
  })

  it('从相册选择并预览图片，留空昵称时只保存头像', async () => {
    respondWith({ 'PATCH /me/profile': {} })
    uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: '{"id":10}' }))
    const { wrapper } = await mountPage(ProfileSetup)
    await wrapper.get('[open-type="chooseAvatar"]').trigger('chooseavatar', { detail: { avatarUrl: '/tmp/album.png' } })
    expect(wrapper.get('image').attributes('src')).toBe('/tmp/album.png')
    expect(uni.uploadFile).not.toHaveBeenCalled()
    await wrapper.get('form').trigger('submit', { detail: { value: { nickname: ' ' } } })
    await flushPromises()
    expect(requests()[0].data).toEqual({ avatar_attachment_id: 10 })
  })

  it('首次完善资料也只提供微信原生头像入口，取消不上传', async () => {
    const { wrapper } = await mountPage(ProfileSetup)
    expect(wrapper.findAll('[open-type="chooseAvatar"]')).toHaveLength(1)
    expect(wrapper.text()).not.toMatch(/从相册选择|从微信文件选择/)
    await wrapper.get('[open-type="chooseAvatar"]').trigger('chooseavatar', { detail: {} })
    expect(uni.uploadFile).not.toHaveBeenCalled()
    expect(uni.showToast).not.toHaveBeenCalled()
  })

  it('头像选择：不支持的文件类型在前端拦截并 toast，不发上传请求', async () => {
    respondWith({ 'GET /me': ME(['游客']), 'GET /me/profile': { nickname: '原昵称' } })
    const { wrapper } = await mountPage(ProfilePane)
    await wrapper.get('.avatar-trigger').trigger('chooseavatar', { detail: { avatarUrl: '/tmp/avatar.webp' } })
    expect(uni.uploadFile).not.toHaveBeenCalled()
    expect(uni.showToast).toHaveBeenCalledWith(expect.objectContaining({ title: '头像仅支持 jpg/jpeg/png 图片' }))
    expect(wrapper.get('.avatar-image').attributes('src')).toBe('/static/me/avatar.svg')
  })

  it('头像选择：超过 5 MB 的图片在前端拦截并 toast，不发上传请求', async () => {
    respondWith({ 'GET /me': ME(['游客']), 'GET /me/profile': { nickname: '原昵称' } })
    uni.getFileSystemManager = vi.fn(() => ({ getFileInfo: ({ success }) => success({ size: 6 * 1024 * 1024 }) }))
    try {
      const { wrapper } = await mountPage(ProfilePane)
      await wrapper.get('.avatar-trigger').trigger('chooseavatar', { detail: { avatarUrl: '/tmp/big.png' } })
      expect(uni.uploadFile).not.toHaveBeenCalled()
      expect(uni.showToast).toHaveBeenCalledWith(expect.objectContaining({ title: '头像不能超过 5 MB' }))
    } finally {
      delete uni.getFileSystemManager
    }
  })

  it('头像选择：真实图片类型不被支持时（如 gif）前端拦截并 toast', async () => {
    respondWith({ 'GET /me': ME(['游客']), 'GET /me/profile': { nickname: '原昵称' } })
    uni.getImageInfo = vi.fn(({ success }) => success({ type: 'gif' }))
    try {
      const { wrapper } = await mountPage(ProfilePane)
      await wrapper.get('.avatar-trigger').trigger('chooseavatar', { detail: { avatarUrl: '/tmp/fake.png' } })
      expect(uni.uploadFile).not.toHaveBeenCalled()
      expect(uni.showToast).toHaveBeenCalledWith(expect.objectContaining({ title: '头像仅支持 jpg/jpeg/png 图片' }))
    } finally {
      delete uni.getImageInfo
    }
  })

  it('刷新个人资料时正确下载并显示已保存头像（不重复 /api/v1 前缀）', async () => {
    const me = { ...ME(['游客']), profile: { ...ME(['游客']).profile, avatar_url: '/api/v1/attachments/att-1/download' } }
    respondWith({ 'GET /me': me, 'GET /me/profile': { nickname: '张三', avatar_url: me.profile.avatar_url } })
    uni.downloadFile = vi.fn(({ success }) => success({ statusCode: 200, tempFilePath: 'wxfile://local-avatar.png' }))
    try {
      const { wrapper } = await mountPage(ProfilePane)
      await flushPromises()
      expect(uni.downloadFile).toHaveBeenCalledWith(expect.objectContaining({
        url: '/api/v1/attachments/att-1/download', header: { Authorization: 'Bearer tok' }
      }))
      expect(wrapper.get('.avatar-image').attributes('src')).toBe('wxfile://local-avatar.png')
    } finally {
      delete uni.downloadFile
    }
  })

  it('已登录用户可在个人资料中更换头像，再独立保存手输昵称', async () => {
    respondWith({
      'GET /me': ME(['游客']),
      'GET /me/profile': { nickname: '原昵称', gender: 0 },
      'PATCH /me/profile': (data) => data
    })
    uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: '{"id":12}' }))
    const { wrapper } = await mountPage(ProfilePane)
    await wrapper.get('.avatar-trigger').trigger('chooseavatar', { detail: { avatarUrl: '/tmp/replacement.png' } })
    await flushPromises()
    expect(wrapper.get('.avatar-image').attributes('src')).toBe('/tmp/replacement.png')
    await wrapper.get('.edit-profile').trigger('click')
    await byText(wrapper, '.profile-row', '昵称').trigger('click')
    await wrapper.get('form').trigger('submit', { detail: { value: { nickname: '新昵称' } } })
    await flushPromises()
    const patches = requests().filter(row => row.method === 'PATCH' && row.path === '/me/profile')
    expect(patches.map(row => row.data)).toEqual([
      { avatar_attachment_id: 12 },
      { nickname: '新昵称' }
    ])
  })

  it('TC-MP-029 设置页：保存失败提示后端文案且不跳转；“稍后再说”直接进入首页（AC-070-01 异常路径）', async () => {
    uni.request.mockImplementation(({ success }) => {
      success({ statusCode: 400, data: { code: 'INVALID_VALUE', message: '昵称长度不合法' } })
    })
    const { wrapper } = await mountPage(ProfileSetup)
    wrapper.vm.nickname = 'x'.repeat(40)
    await wrapper.vm.save()
    await flushPromises()
    expect(uni.showToast).toHaveBeenCalledWith(expect.objectContaining({ title: '昵称长度不合法' }))
    expect(uni.reLaunch).not.toHaveBeenCalled()
    await wrapper.vm.skip()
    expect(uni.reLaunch).toHaveBeenCalledWith({ url: '/pages/index/index' })
  })

  it('TC-MP-030 登录响应 is_new=false（手机号登录或已关联微信的再次登录）不进入设置页（AC-070-03）', async () => {
    respondWith({
      'POST /auth/login/code': { token: 'T3', user: { id: 3 }, is_new: false },
      'GET /me': ME(['户主'])
    })
    const { wrapper } = await mountPage(Login, { token: '' })
    wrapper.vm.phone = '13800000009'
    wrapper.vm.code = '123456'
    wrapper.vm.privacyAgreed = true
    await wrapper.vm.loginCode()
    expect(uni.reLaunch).toHaveBeenCalledWith({ url: '/pages/index/index' })
    expect(uni.reLaunch).not.toHaveBeenCalledWith({ url: '/pages/profile-setup/index' })
  })
})
