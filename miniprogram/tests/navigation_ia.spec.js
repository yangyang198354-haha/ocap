// ocap_navigation_ia GROUP_D（MOD-179/180/181/182）：小程序“我的房屋”三 Tab、“我的”页分组、邮箱验证与账号注销。
// 层级：integration（真实页面/组件 + 真实 api.js/http.js/store，仅 mock uni.request）；E2E 级多步旅程以替代口径计数。
import { describe, expect, it } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, respondWith, requests, byText } from './helpers.js'
import Units from '../pages/units/index.vue'
import Me from '../pages/me/index.vue'
import Account from '../pages/account/index.vue'
import Settings from '../pages/settings/index.vue'
import Email from '../pages/email/index.vue'
import Cancel from '../pages/cancel/index.vue'
import { MP_HOUSING_TABS, MP_USER_ENTRIES, MP_ACCOUNT_TABS } from '../utils/menu.js'

const OWNED = {
  unit_id: 7, specific_part: 'A房', role: 'HEAD', role_label: '产权业主',
  unit_type_label: '住宅', area_display: '89.50 ㎡', residents: []
}
const HOUSING = (units, pending = 0) => ({
  summary: units.some((u) => u.role !== 'RESIDENT')
    ? { code: 'OWNER', label: '产权业主' }
    : units.length ? { code: 'RESIDENT', label: '同住人' } : { code: 'GUEST', label: '游客' },
  units, pending_review_count: pending
})
const ME = (labels = ['游客'], phone = '138****0000', email = 'old@example.com') => ({
  profile: { id: 1, nickname: '张三', phone, email },
  identities: { is_guest: labels.includes('游客'), units: [], labels, summary: { code: 'GUEST', label: '游客' }, committee: null }
})
const unitsTable = (housing) => ({
  'GET /me/housing': housing,
  'GET /resident-applications/to-review': {
    results: [{ id: 8, unit: { unit_id: 7, specific_part: 'A房' }, status: 'PENDING', created_at: '2026-11-13T20:30:00+08:00', applicant: { nickname: '王五', account_no: '1000000005' } }]
  },
  'GET /resident-applications/mine': { results: [] },
  'GET /appeals/mine': { results: [] },
  'GET /units/options': { level: 'building', options: [] },
  'GET /me': ME()
})


describe('我的家独立入口', () => {
  it('TC-E2E-1101 房屋卡片直达详情，不预载申请表单', async () => {
    respondWith(unitsTable(HOUSING([OWNED])))
    const { wrapper } = await mountPage(Units)
    expect(wrapper.find('.housing-tab').exists()).toBe(false)
    expect(wrapper.find('input').exists()).toBe(false)
    await wrapper.find('.house').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({url:'/pages/units/index?view=detail&unit=7'})
    const detail = await mountPage(Units, { query:{ view:'detail',unit:'7' } })
    expect(detail.wrapper.text()).toContain('89.50 ㎡')
    expect(detail.wrapper.text()).toContain('同住管理')
  })

  it('TC-E2E-1102 房屋关联申请分流业主、同住人及记录', async () => {
    respondWith(unitsTable(HOUSING([])))
    const { wrapper } = await mountPage(Units, { query:{ view:'auth' } })
    for (const [label,view] of [['我是业主','owner'],['我是同住人','apply'],['申请记录','records']]) {
      await byText(wrapper, '.card', label).trigger('click')
      expect(uni.navigateTo).toHaveBeenLastCalledWith({url:'/pages/units/index?view='+view})
    }
  })

  it('TC-E2E-1103 首页 review=1 直达待处理申请，游客不可见', async () => {
    respondWith(unitsTable(HOUSING([OWNED],1)))
    const owner = await mountPage(Units, { query:{review:'1'} })
    expect(owner.wrapper.find('#review').text()).toContain('王五')
    uni.showModal.mockImplementationOnce(({success}) => success({confirm:false}))
    await byText(owner.wrapper,'button','拒绝').trigger('click')
    expect(requests().some(r => r.method === 'POST')).toBe(false)
    respondWith(unitsTable(HOUSING([])))
    uni.request.mockClear()
    const guest = await mountPage(Units, {query:{review:'1'}})
    expect(guest.wrapper.find('#review').exists()).toBe(false)
    expect(requests().some(r => r.path.includes('to-review'))).toBe(false)
  })

  it('TC-E2E-1104 同住管理切换房屋后按当前关系展示操作', async () => {
    respondWith(unitsTable(HOUSING([OWNED, {...OWNED,unit_id:8,specific_part:'B房',role:'RESIDENT',role_label:'同住人'}])))
    const {wrapper} = await mountPage(Units, {query:{view:'manage'}})
    expect(wrapper.text()).toContain('同住成员')
    await wrapper.find('picker').trigger('change',{detail:{value:1}})
    expect(wrapper.text()).not.toContain('同住成员')
    expect(wrapper.text()).toContain('退出该房屋')
    await byText(wrapper,'.card','我的申请记录').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({url:'/pages/units/index?view=mine'})
  })

  it('我的申请记录在空列表返回后结束加载，显示空状态', async () => {
    respondWith({'GET /resident-applications/mine': {results: []}})
    const {wrapper} = await mountPage(Units, {query:{view:'mine'}})
    expect(wrapper.text()).not.toContain('正在加载')
    expect(wrapper.text()).toContain('暂无同住人申请')
  })

  it('我的申请记录加载失败后可以重试，成功后只展示记录', async () => {
    respondWith({'GET /resident-applications/mine': [{id: 8, unit: OWNED, status: 'PENDING'}]})
    uni.request.mockImplementationOnce(({success}) => success({statusCode: 500, data: {message: '加载失败'}}))
    const {wrapper} = await mountPage(Units, {query:{view:'mine'}})
    expect(wrapper.text()).toContain('加载失败，点击重试')
    expect(wrapper.text()).not.toContain('正在加载')
    await byText(wrapper,'.link','点击重试').trigger('click')
    await flushPromises()
    expect(wrapper.get('.list-item').text()).toContain('A房')
    expect(wrapper.text()).not.toMatch(/正在加载|加载失败|暂无同住人申请/)
  })
})

describe('小程序“我的”页入口与个人资料/主题外观页（US-305）', () => {
  const meTable = {
    'GET /me': ME(),
    'GET /me/housing': HOUSING([]),
    'GET /me/profile': { real_name: '', email: 'old@example.com' },
    'GET /reports': { results: [], total: 0 },
    'PATCH /me/theme': { theme: 'bento' },
    'PUT /me/theme': { theme: 'bento' }
  }

  it('TC-UNIT-1101 / AC-305-01、AC-305-02、AC-309-01：六项「我的」入口，个人资料含设置密码', () => {
    expect(MP_USER_ENTRIES.map((i) => i.label)).toEqual(['个人资料', '我的房屋', '房屋关联申请', '同住管理', '主题外观', '隐私保护'])
    expect(MP_USER_ENTRIES.map((i) => i.url)).toEqual(['/pages/account/index', '/pages/units/index', '/pages/units/index?view=auth', '/pages/units/index?view=manage', '/pages/settings/index?tab=style', '/pages/privacy/index'])
    expect(MP_ACCOUNT_TABS.map((t) => t.label)).toEqual(['个人资料', '绑定手机', '设置密码', '邮箱验证', '账号注销'])
    expect(MP_HOUSING_TABS.map((t) => t.label)).toEqual(['我的房屋', '房屋关联申请', '同住管理'])
  })

  it.each(['bento', 'neon', 'terminal'])('我的页邀请整行可点，取消后能重开并选择邀请类型 · %s', async theme => {
    uni.setStorageSync('ocap_theme', theme)
    const owner = ME(['产权业主'])
    owner.identities.units = [OWNED]
    respondWith({ ...meTable, 'GET /me': owner })
    const { wrapper } = await mountPage(Me)
    const row = byText(wrapper, '.profile-row', '邀请加入')
    const sheet = wrapper.get('page-container')
    for (const target of [row, row.get('.tile'), row.get('.chevron')]) {
      await target.trigger('click')
      expect(sheet.attributes('show')).toBe('true')
      await sheet.get('button').trigger('click')
      expect(sheet.attributes('show')).toBe('false')
    }
    for (const [label, kind] of [['邀请其他业主','owner'], ['邀请同住人','resident']]) {
      await row.get('text').trigger('click')
      expect(sheet.attributes('show')).toBe('true')
      await byText(sheet, '.choice', label).trigger('click')
      expect(uni.navigateTo).toHaveBeenLastCalledWith({ url: '/pages/invite/index?kind=' + kind })
      expect(sheet.attributes('show')).toBe('false')
    }
  })

  it('TC-E2E-1105 我的页房屋直达、设置入口和主题外观', async () => {
    respondWith(meTable)
    const { wrapper } = await mountPage(Me)
    expect(wrapper.findAll('.shortcut').map(i => i.find('text').text())).toEqual(['我的房屋', '房屋关联申请', '同住管理'])
    for (const { label, url } of MP_USER_ENTRIES.slice(1, 4)) {
      await byText(wrapper, '.shortcut', label).trigger('click')
      expect(uni.navigateTo).toHaveBeenLastCalledWith({ url })
    }
    expect(wrapper.find('.gear').exists()).toBe(false)
    for (const [label,url] of [['隐私保护','/pages/privacy/index'],['账号安全','/pages/account/index?tab=security']]) {
      await byText(wrapper,'.profile-row',label).trigger('click')
      expect(uni.navigateTo).toHaveBeenLastCalledWith({url})
    }
    await byText(wrapper, '.profile-row', '主题外观').trigger('click')
    expect(uni.navigateTo).toHaveBeenLastCalledWith({ url: '/pages/settings/index?tab=style' })
    const settings = await mountPage(Settings)
    for (const [name, url] of [['隐私保护', '/pages/privacy/index'], ['账号安全', '/pages/account/index?tab=security'], ['主题外观', '/pages/settings/index?tab=style']]) {
      await byText(settings.wrapper, '.account-row', name).trigger('click')
      expect(uni.navigateTo).toHaveBeenLastCalledWith({ url })
    }
  })

  it('TC-E2E-1106 / AC-305-04：主题外观选择页渲染 3 个风格，点选调用主题保存', async () => {
    respondWith(meTable)
    const { wrapper } = await mountPage(Settings, { query: { tab: 'style' } })
    expect(uni.setNavigationBarTitle).toHaveBeenCalledWith({ title: '主题外观' })
    expect(wrapper.findAll('.theme-option')).toHaveLength(3)
    const other = wrapper.findAll('.theme-option').find((o) => !o.classes('is-selected'))
    await other.trigger('click')
    await flushPromises()
    expect(requests().some((r) => r.method === 'PUT' && r.path === '/me/theme')).toBe(true)
  })

  it('TC-E2E-1109 账号安全展示联系方式，四个入口均可到达原表单', async () => {
    respondWith({ ...meTable, 'GET /me/profile': ME().profile })
    const { wrapper } = await mountPage(Account, { query: { tab: 'security' } })
    expect(uni.setNavigationBarTitle).toHaveBeenCalledWith({ title: '账号安全' })
    expect(wrapper.text()).toContain('138****0000')
    expect(wrapper.text()).toContain('old@example.com')
    const expected = { phone: '需要原手机号和新手机号各自的验证码', password: '保存密码', email: '当前邮箱', cancel: '继续注销' }
    for (const { key, label } of MP_ACCOUNT_TABS.slice(1)) {
      await byText(wrapper, '.account-row', label).trigger('click')
      expect(uni.navigateTo).toHaveBeenLastCalledWith(expect.objectContaining({ url: '/pages/account/index?tab=' + key }))
      const page = await mountPage(Account, { query: { tab: key } })
      expect(page.wrapper.text()).toContain(expected[key])
    }
  })
})

describe('小程序邮箱验证与账号注销（US-305、US-310）', () => {
  it('TC-E2E-1107 / AC-305-01、AC-310-01：邮箱页保存邮箱、发送 EMAIL_VERIFY、提交 /me/email/verify', async () => {
    respondWith({
      'GET /me': ME(['游客'], '138****0000', 'old@example.com'),
      'PATCH /me/profile': {},
      'POST /me/codes': {},
      'POST /me/email/verify': {}
    })
    const { wrapper } = await mountPage(Email)
    expect(wrapper.text()).toContain('old@example.com')
    const emailInput = wrapper.find('input[placeholder="邮箱"]')
    await emailInput.setValue('new@example.com')
    await byText(wrapper, 'button', '保存邮箱').trigger('click')
    await flushPromises()
    expect(requests().find((r) => r.method === 'PATCH' && r.path === '/me/profile').data).toEqual({ email: 'new@example.com' })
    await byText(wrapper, 'button', '发送验证码').trigger('click')
    await flushPromises()
    expect(requests().find((r) => r.method === 'POST' && r.path === '/me/codes').data).toEqual({ purpose: 'EMAIL_VERIFY' })
    await wrapper.find('input[placeholder="验证码"]').setValue('123456')
    await wrapper.findAll('button').find((b) => b.text() === '验证').trigger('click')
    await flushPromises()
    expect(requests().find((r) => r.method === 'POST' && r.path === '/me/email/verify').data)
      .toEqual({ email: 'new@example.com', code: '123456' })
  })

  it('TC-E2E-1108 / AC-305-01、AC-310-01：注销页发送 CANCEL 验证码，确认后提交 /me/cancel 并清登录态回登录页', async () => {
    respondWith({
      'GET /me': ME(['游客'], '13800000000', 'old@example.com'),
      'POST /me/codes': {},
      'POST /me/cancel': {}
    })
    uni.showModal.mockImplementationOnce(({ success }) => success({ confirm: true }))
    const { wrapper, pinia } = await mountPage(Cancel)
    expect(wrapper.find('input[placeholder="已绑定的手机号"]').exists()).toBe(false)
    await byText(wrapper,'button','继续注销').trigger('click')
    expect(wrapper.find('input[placeholder="已绑定的手机号"]').element.value).toBe('13800000000')
    await byText(wrapper, 'button', '发送注销验证码').trigger('click')
    await flushPromises()
    expect(requests().find((r) => r.method === 'POST' && r.path === '/me/codes').data).toEqual({ purpose: 'CANCEL' })
    await wrapper.find('input[placeholder="验证码"]').setValue('654321')
    await byText(wrapper, 'button', '确认注销').trigger('click')
    await flushPromises()
    expect(requests().find((r) => r.method === 'POST' && r.path === '/me/cancel').data)
      .toEqual({ phone: '13800000000', code: '654321' })
    expect(uni.reLaunch.mock.calls[0][0]).toMatchObject({ url: '/pages/login/index' })
    expect(uni.getStorageSync('ocap_token')).toBe('')
  })
})
