import { readFileSync, existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, resolve } from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { PORTAL_TITLES, PORTAL_USER_MENU } from '../../frontend/src/layout/menus.js'
import { DEFAULT_THEME, THEMES } from '../theme/generated/registry.js'
import { MP_BOTTOM_TABS, MP_USER_ENTRIES, navigatePortal } from '../utils/menu.js'
import { useNumberedPaging } from '../utils/paging.js'
import { mountPage, respondWith, requests, byText } from './helpers.js'
import { runLifecycle, triggerPageHook } from './stubs/uni-app.js'
import Account from '../pages/account/index.vue'
import Login from '../pages/login/index.vue'
import Auth from '../pages/auth/index.vue'
import Approvals from '../pages/approvals/index.vue'
import Claims from '../pages/claims/index.vue'
import Finance from '../pages/finance/index.vue'
import Home from '../pages/index/index.vue'
import Info from '../pages/info/index.vue'
import InfoDetail from '../pages/info/detail.vue'
import Polls from '../pages/polls/index.vue'
import Resolution from '../pages/resolutions/detail.vue'
import Resolutions from '../pages/resolutions/index.vue'
import Units from '../pages/units/index.vue'
import Reports from '../pages/reports/index.vue'
import UnitPicker from '../components/UnitPicker.vue'
import PollForm from '../pages/polls/PollForm.vue'
import ResolutionForm from '../pages/resolutions/ResolutionForm.vue'

const testDir = dirname(fileURLToPath(import.meta.url))
const config = JSON.parse(readFileSync(resolve(testDir, '../pages.json'), 'utf8'))
const empty = { count: 0, results: [] }
const user = (position = null) => ({
  profile: { id: 1, nickname: '核验账号' },
  identities: { labels: ['游客'], units: [], is_guest: true, committee: position ? { position } : null }
})
const click = async (wrapper, label, selector = 'button') => {
  const control = byText(wrapper, selector, label)
  expect(control, label).toBeTruthy()
  await control.trigger('click')
  await flushPromises()
}
const input = (wrapper, label, value) => wrapper.get('[placeholder="' + label + '"]').setValue(value)
const request = (method, path) => requests().find(row => row.method === method && row.path === path)
const upload = data => uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: JSON.stringify(data) }))

afterEach(() => {
  vi.unstubAllGlobals()
  delete uni.hideTabBar
  delete uni.chooseMessageFile
})

describe('窄屏导航与主题契约', () => {
  it('共用底栏项与 Web 顺序、文案和图标一致，所有路由与图标有实体', () => {
    const source = readFileSync(resolve(testDir, '../../frontend/src/portal/BottomTabBar.vue'), 'utf8')
    const webTabs = [...source.matchAll(/label: (?:'([^']+)'|PORTAL_TITLES\.(\w+)), to: '([^']+)', icon: '([^']+)'/g)]
      .map(([, label, key, to, icon]) => ({ label: label ?? PORTAL_TITLES[key], to, icon }))
    expect(MP_BOTTOM_TABS[2]).toMatchObject({ label: '财务公开', path: '/pages/reports/overview', icon: 'wallet' })
    expect(MP_BOTTOM_TABS.filter(tab => tab.icon !== 'wallet').map(({ label, icon }) => ({ label, icon }))).toEqual(
      webTabs.filter(tab => tab.to !== '/cyber').map(({ label, icon }) => ({ label, icon }))
    )
    expect(config.tabBar.list.map(tab => [tab.text, '/' + tab.pagePath])).toEqual(MP_BOTTOM_TABS.map(tab => [tab.label, tab.path]))
    // 个人中心在小程序按任务命名。
    expect(MP_USER_ENTRIES.map(item => item.label)).toEqual(['个人资料','我的房屋','房屋关联申请','同住管理','主题外观','隐私保护'])
    expect(PORTAL_USER_MENU.map(item => item.label)).toContain('隐私保护')
    for (const tab of MP_BOTTOM_TABS) {
      expect(config.pages.some(page => '/' + page.path === tab.path)).toBe(true)
      for (const theme of THEMES) {
        for (const state of ['active', 'idle']) {
          expect(existsSync(resolve(testDir, '../static/navigation', tab.icon + '-' + theme.key + '-' + state + '.png'))).toBe(true)
        }
      }
    }
    expect(new Set(config.pages.map(page => page.path)).size).toBe(config.pages.length)
  })

  it('文章详情由互动栏替代主导航，点击写留言才打开编辑区', async () => {
    vi.stubGlobal('getCurrentPages', () => [{ route: 'pages/info/detail' }])
    respondWith({ 'GET /info/posts/7': { title: '小区公告' }, 'POST /info/posts/7/read': {}, 'GET /info/posts/7/comments': empty })
    const { wrapper } = await mountPage(InfoDetail, { query: { id: '7' } })
    expect(wrapper.find('.portal-tabs').exists()).toBe(false)
    expect(wrapper.find('.discussion-bar').exists()).toBe(true)
    expect(wrapper.find('textarea').exists()).toBe(false)
    await wrapper.get('.write-entry').trigger('click')
    expect(wrapper.find('textarea').exists()).toBe(true)
  })

  it('微信首页使用自定义底栏，首页公开信息用 switchTab，非底栏按页面堆栈跳转', async () => {
    expect(config.tabBar.custom).toBe(true)
    vi.stubGlobal('getCurrentPages', () => [{ route: 'pages/index/index' }])
    uni.hideTabBar = vi.fn()
    respondWith({ 'GET /me': user(), 'GET /polls': empty, 'GET /resolutions': empty, 'GET /info/posts': empty })
    const { wrapper } = await mountPage(Home)
    expect(wrapper.findAll('.portal-tabs')).toHaveLength(1)
    await click(wrapper.find('.home-feed'), '查看全部', '.link')
    expect(uni.switchTab).toHaveBeenCalledWith({ url: '/pages/info/index' })
    navigatePortal('/pages/polls/detail?id=4')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/polls/detail?id=4' })
  })

  it('三套主题的基础色、面板色、字号族、按钮与圆角沿用 Web 有效参数', () => {
    expect(DEFAULT_THEME).toBe('bento')
    for (const mini of THEMES) {
      const file = JSON.parse(readFileSync(resolve(testDir, '../../themes', mini.key + '.theme.json'), 'utf8'))
      const web = { ...file.tokens, ...file.webTokens }
      const fields = { bg: '--bg', surface: '--surface', text: '--text', accentText: '--accent-text',
        accentBg: '--accent-bg', radiusLg: '--radius-lg', radiusBtn: '--radius-btn', font: '--font' }
      for (const [field, css] of Object.entries(fields)) expect(mini.tokens[css], mini.key + ':' + field).toBe(web[field])
      expect(mini.native.windowBackground).toBe(web.bg)
    }
  })
})

describe('账号和房屋流程', () => {
  it('个人资料设置密码提交当前密码与两次新密码', async () => {
    respondWith({ 'GET /me': user(), 'GET /me/profile': {}, 'GET /approval/signature-template': {}, 'PUT /me/password': {} })
    const { wrapper } = await mountPage(Account, { query: { tab: 'password' } })
    await input(wrapper, '当前密码（首次设置可留空）', 'test-old-1')
    await input(wrapper, '新密码（8~64 位，含字母和数字）', 'test-new-2')
    await input(wrapper, '再次输入新密码', 'test-new-2')
    await click(wrapper, '保存密码')
    expect(request('PUT', '/me/password').data).toEqual({ current_password: 'test-old-1', password: 'test-new-2', password_confirm: 'test-new-2' })
    expect(wrapper.get('input').element.value).toBe('')
  })

  it('注册完成后命中清册，应进入认证入口', async () => {
    respondWith({ 'POST /auth/register': { token: 'new-token', user: { maple_id: 'hf_test12' }, registry_match: { pending: true } }, 'GET /me': user(), 'GET /me/theme': { theme: 'bento' } })
    const { wrapper } = await mountPage(Login, { token: '', query: { mode: 'register' } })
    wrapper.vm.privacyAgreed = true
    await input(wrapper, '手机号', '13800000000')
    await input(wrapper, '验证码', '123456')
    await input(wrapper, '邮箱（选填，用于找回密码）', 'fixture@example.com')
    await click(wrapper, '注册并登录')
    expect(request('POST', '/auth/register').data).toEqual({ phone: '13800000000', code: '123456', email: 'fixture@example.com', client: 'miniapp', privacy_agreed: true, privacy_version: '2027-01-02', remember_me: false })
    expect(wrapper.text()).toContain('hf_test12')
    await click(wrapper, '暂不设置，直接进入')
    expect(uni.reLaunch).toHaveBeenCalledWith({ url: '/pages/units/index' })
  })

  it('找回密码发送邮箱验证码，确认不匹配不发请求，成功后返回登录', async () => {
    respondWith({ 'POST /auth/password/reset': {} })
    const { wrapper } = await mountPage(Auth, { query: { mode: 'reset' }, token: '' })
    await input(wrapper, '注册邮箱或已验证邮箱', 'fixture@example.com')
    await input(wrapper, '6 位邮箱验证码', '012345')
    await input(wrapper, '新密码（须包含字母和数字）', 'test-new1')
    await input(wrapper, '再次输入新密码', 'test-new2')
    await click(wrapper, '重置密码')
    expect(request('POST', '/auth/password/reset')).toBeUndefined()
    await input(wrapper, '再次输入新密码', 'test-new1')
    await click(wrapper, '重置密码')
    expect(request('POST', '/auth/password/reset').data).toEqual({ email: 'fixture@example.com', code: '012345', password: 'test-new1', confirm_password: 'test-new1' })
    expect(wrapper.text()).toContain('密码已重置')
    await click(wrapper, '返回登录')
    expect(uni.reLaunch).toHaveBeenCalledWith({ url: '/pages/login/index' })
  })

  it('同住资料撤回后重提，保留原申请编号并允许改实名', async () => {
    const record = { id: 3, unit: { unit_id: 7, specific_part: 'A房' }, applicant_name: '原姓名', status: 'PENDING' }
    respondWith({
      'GET /resident-applications/mine': () => [{ ...record }],
      'GET /me/registry-matches': [],
      'GET /units/options': { options: [] },
      'POST /resident-applications/3/withdraw': () => { record.status = 'WITHDRAWN'; return {} },
      'POST /resident-applications': {}
    })
    uni.showModal.mockImplementation(({ success }) => success({ confirm: true }))
    const { wrapper } = await mountPage(Units, { query: { view: 'mine' } })
    await click(wrapper, '撤回')
    await click(wrapper, '重新提交')
    expect(wrapper.get('[placeholder="本人实名"]').element.value).toBe('原姓名')
    await input(wrapper, '本人实名', ' 新姓名 ')
    await click(wrapper, '申请成为同住人')
    expect(request('POST', '/resident-applications').data).toEqual({ unit_id: 7, applicant_name: '新姓名', previous_application_id: 3 })
  })

  it('业主核验未通过后，带入原房号与姓名，证明仅在确认时上传', async () => {
    uni.request.mockImplementation(({url, success}) => {
      if (url.endsWith('/me')) return success({statusCode:200,data:{profile:{phone:'138****0011'}}})
      if (url.endsWith('/certifications')) return success({statusCode:422,data:{code:'OWNER_NOT_MATCHED', message:'不应透出的清册详情'}})
      success({statusCode:200,data:{options:[]}})
    })
    upload({id:85})
    uni.chooseMedia.mockResolvedValue({tempFiles:[{tempFilePath:'/tmp/demo.jpg',size:100}]})
    const {wrapper} = await mountPage(Units,{query:{view:'owner'}})
    const picker = wrapper.getComponent(UnitPicker)
    picker.vm.$emit('update:modelValue', 15)
    picker.vm.$emit('change',{specific_part:'3栋2单元601室'})
    await flushPromises()
    await click(wrapper,'下一步')
    await input(wrapper,'请输入本人姓名',' 陈林 ')
    await click(wrapper,'确认关联')
    expect(wrapper.text()).not.toContain('不应透出的清册详情')
    await click(wrapper,'提交证明材料')
    expect(wrapper.text()).toContain('3栋2单元601室')
    expect(wrapper.findComponent(UnitPicker).exists()).toBe(false)
    await click(wrapper,'拍照上传')
    expect(uni.uploadFile).not.toHaveBeenCalled()
    await click(wrapper,'提交申请')
    expect(request('POST','/appeals').data).toEqual({owner_name:'陈林',unit_id:15,proof_ids:[85]})
    expect(wrapper.text()).toContain('等待管理员审核')
  })

  it('拍照上传直接调用后置相机，在提交时才上传并带附件编号', async () => {
    respondWith({ 'GET /appeals/mine': [], 'GET /units/options': { options: [] }, 'POST /appeals': {} })
    upload({ id: 4 })
    uni.chooseMessageFile = vi.fn()
    uni.chooseMedia.mockResolvedValue({ tempFiles: [{ tempFilePath: '/tmp/deed.jpg', fileType: 'image', size: 1024 }] })
    const { wrapper } = await mountPage(Units, { query: { tab: 'appeal' } })
    wrapper.findComponent(UnitPicker).vm.$emit('update:modelValue', 7)
    await input(wrapper, '请输入产权人姓名', '核验人')
    expect(wrapper.text()).not.toContain('PDF')
    await click(wrapper, '拍照上传')
    expect(uni.chooseMedia).toHaveBeenCalledWith(expect.objectContaining({
      count: 1, mediaType: ['image'], sourceType: ['camera'], camera: 'back'
    }))
    expect(uni.chooseMessageFile).not.toHaveBeenCalled()
    expect(uni.chooseImage).not.toHaveBeenCalled()
    expect(uni.uploadFile).not.toHaveBeenCalled()
    await click(wrapper, '提交申请')
    expect(uni.uploadFile).toHaveBeenCalledWith(expect.objectContaining({ filePath: '/tmp/deed.jpg', formData: { purpose: 'APPEAL_PROOF' } }))
    expect(request('POST', '/appeals').data).toEqual({ unit_id: 7, owner_name: '核验人', proof_ids: [4] })
  })
})

describe('列表、财务及决议流程', () => {
  it('分页过时响应不会覆盖后发请求，切每页条数从第一页加载', async () => {
    const pending = []
    const paging = useNumberedPaging(params => new Promise(resolve => pending.push({ params, resolve })))
    const first = paging.load()
    const second = paging.resize(50)
    expect(pending[1].params).toEqual({ page: 1, page_size: 50 })
    pending[1].resolve({ results: [{ id: 2 }], count: 1 })
    await second
    pending[0].resolve({ results: [{ id: 1 }], count: 1 })
    await first
    expect(paging.items.value).toEqual([{ id: 2 }])
    expect(paging.loading.value).toBe(false)
  })

  it('已处理审批行显示本人的处理信息并进入同一审批详情', async () => {
    respondWith({ 'GET /approval/tasks': ({ view }) => view === 'handled'
      ? { count: 1, results: [{ instance_id: 9, title: '报销单', my_action: 'APPROVE', my_comment: '核验完成', status: 'APPROVED' }] } : empty,
    'GET /approval/instances/9': { can_decide: true, subject_title: '报销单', steps: [] } })
    const { wrapper } = await mountPage(Approvals)
    await click(wrapper, '已处理')
    expect(wrapper.text()).toContain('核验完成')
    expect(byText(wrapper, 'button', '同意')).toBeUndefined()
    const query = requests().filter(row => row.path === '/approval/tasks')
    expect(query.map(row => row.data.view)).toEqual(['todo', 'handled'])
    await wrapper.get('.wb-card').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/approvals/detail?id=9&readonly=1' })
  })

  it('财务报表选择账户及年报，并带账户视角进入明细', async () => {
    respondWith({
      'GET /me': user(),
      'GET /ledger/accounts/summary': { accounts: [{ id: 1, name: '基本户' }, { id: 2, name: '备用户', is_default: true }] },
      'GET /ledger/reports': { count: 1, results: [{ id: 5, period_type: 'YEAR', year: 2026 }] },
      'GET /ledger/reports/5': { period_type: 'YEAR', year: 2026, detail: [] }
    })
    const { wrapper } = await mountPage(Reports)
    await click(wrapper, '基本户', '.ui-item')
    await click(wrapper, '年报')
    expect(requests().filter(row => row.path === '/ledger/reports').map(row => [row.data.account_id, row.data.period_type]))
      .toEqual([[undefined, undefined], [1, undefined], [1, 'YEAR']])
    await click(wrapper, '2026 年度', '.report-row')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/reports/detail?id=5&account_id=1&masked=0' })
    expect(wrapper.get('.ui-segments .active').text()).toBe('年报')
  })

  it('非业委会进入收入维护不会请求管理数据', async () => {
    respondWith({ 'GET /me': user() })
    const { wrapper } = await mountPage(Finance)
    expect(wrapper.text()).toContain('需要业委会成员身份')
    expect(request('GET', '/admin/income/sheets')).toBeUndefined()
  })

  it('CSV 无法转发时明确询问，确认后只用 openDocument 打开 Excel', async () => {
    respondWith({
      'GET /me': user('MEMBER'), 'GET /ledger/accounts/summary': { accounts: [] },
      'GET /ledger/categories': [], 'GET /approval/flows': [], 'GET /admin/ledger/historical-expenses/batches': empty
    })
    const { wrapper } = await mountPage(Finance, { query: { kind: 'history' } })
    uni.downloadFile = vi.fn(({ success }) => success({ statusCode: 200, tempFilePath: '/tmp/template' }))
    uni.openDocument = vi.fn()
    try {
      await click(wrapper, '↓ CSV', 'text')
      expect(uni.downloadFile).not.toHaveBeenCalled()
      uni.showModal.mock.calls[0][0].success({ confirm: true })
      expect(uni.downloadFile.mock.calls[0][0].url).toContain('file_type=xlsx')
      expect(uni.openDocument).toHaveBeenCalledWith(expect.objectContaining({ fileType: 'xlsx' }))
      uni.shareFileMessage = vi.fn(({ fail }) => fail({ errMsg: 'fail cancel' }))
      await click(wrapper, '↓ CSV', 'text')
      expect(uni.showModal).toHaveBeenCalledOnce()
      uni.shareFileMessage.mockImplementation(({ fail }) => fail({ errMsg: 'fail' }))
      await click(wrapper, '↓ CSV', 'text')
      expect(uni.showModal).toHaveBeenCalledTimes(2)
      expect(uni.openDocument).toHaveBeenCalledOnce()
    } finally {
      delete uni.downloadFile
      delete uni.openDocument
      delete uni.shareFileMessage
      wrapper.unmount()
    }
  })

  it('收入逐条保存带入账账户并建立草稿，历史支出上传带入账账户和审批流', async () => {
    const dependencies = {
      'GET /me': user('MEMBER'), 'GET /ledger/accounts/summary': { accounts: [{ id: 2, name: '默认户', is_default: true }] },
      'GET /ledger/categories': [{direction:'INCOME',name:'公共收益'}],
      'GET /approval/flows': [{ id: 9, name: '财务审批' }]
    }
    respondWith({ ...dependencies, 'GET /admin/income/sheets': empty, 'POST /admin/income/sheets': {} })
    const income = await mountPage(Finance)
    await click(income.wrapper, '新增收入')
    await input(income.wrapper, '金额（最多两位小数）', '12.30')
    await income.wrapper.get('.category-field .wb-field').trigger('click')
    await income.wrapper.get('.category-option').trigger('click')
    await click(income.wrapper, '保存草稿')
    expect(request('POST', '/admin/income/sheets').data).toMatchObject({ account_id: 2, records: [{ category: '公共收益', amount: '12.30' }] })
    income.wrapper.unmount()

    respondWith({ ...dependencies, 'GET /admin/ledger/historical-expenses/batches': empty })
    uni.chooseMessageFile = vi.fn(({ success }) => success({ tempFiles: [{ path: '/tmp/history.xlsx' }] }))
    upload({ preview_id: 'check', records: [], errors: [], valid_count: 1 })
    const history = await mountPage(Finance, { query: { kind: 'history' } })
    expect(requests().filter(r => r.path === '/approval/flows').at(-1).data).toEqual({ scope: 'INCOME' })
    await click(history.wrapper, '选择文件导入')
    await click(history.wrapper, '从微信选择文件')
    await click(history.wrapper, '开始预检')
    expect(uni.uploadFile).toHaveBeenCalledTimes(1)
    expect(uni.uploadFile.mock.calls[0][0].url).toBe('/api/v1/admin/ledger/historical-expenses/preview')
    upload({ batch: { id: 7 } })
    await click(history.wrapper, '确认提交审批')
    expect(uni.uploadFile).toHaveBeenLastCalledWith(expect.objectContaining({
      url: '/api/v1/admin/ledger/historical-expenses/import',
      filePath: '/tmp/history.xlsx', formData: { account_id: 2, approval_flow_id: 9, preview_id: 'check' }
    }))
    expect(history.wrapper.text()).toContain('已提交审批，尚未入账')
  })

  it('报销页只管理本人申请，待办统一进入审批中心', async () => {
    respondWith({
      'GET /me': user('MEMBER'), 'GET /system/limits': {}, 'GET /approval/flows': [],
      'GET /ledger/accounts/summary': { accounts: [] }, 'GET /claims': empty
    })
    const { wrapper } = await mountPage(Claims)
    await click(wrapper, '审批中心', '.wb-link')
    expect(requests().filter(row => row.path === '/claims').every(row => row.data.scope === 'mine')).toBe(true)
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/approvals/index' })
    expect(byText(wrapper, 'button', '撤回')).toBeUndefined()
  })

  it('议事记录分组，待我处理使用 todo，发起限定主任和副主任', async () => {
    respondWith({
      'GET /me': user('MEMBER'),
      'GET /resolutions': ({ scope }) => scope === 'public' ? { count: 2, results: [
        { id: 8, title: '未结束', status: 'PENDING' }, { id: 9, title: '已通过议案', status: 'APPROVED' }
      ] } : empty
    })
    const { wrapper } = await mountPage(Resolutions)
    expect(wrapper.text()).toContain('进行中')
    expect(wrapper.text()).toContain('历史记录')
    expect(byText(wrapper, 'button', '发起决议')).toBeUndefined()
    await click(wrapper, '待我处理')
    expect(requests().filter(row => row.path === '/resolutions').map(row => row.data.scope)).toEqual(['public', 'todo'])
  })

  it('重新发起说明随新决议展示，新旧编号分别打开对应详情', async () => {
    respondWith({
      'GET /resolutions/9': {id:9, title:'施工调整',status:'APPROVED',origin_id:7,reissue_reason:'分批施工', attachments:[{id:1,name:'方案.pdf'}]},
      'GET /resolutions/7': {id:7, title:'施工计划',status:'REJECTED',reopened_by_id:9,reopened_by_status:'APPROVED'}
    })
    const current=await mountPage(Resolution, { query:{id:'9'} })
    expect(current.wrapper.text()).toContain('分批施工')
    expect(current.wrapper.text()).toContain('方案.pdf')
    await current.wrapper.get('.wb-link').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({url:'/pages/resolutions/detail?id=7'})
    current.wrapper.unmount()
    const old=await mountPage(Resolution, { query:{id:'7'} })
    expect(old.wrapper.text()).toContain('已通过')
    await old.wrapper.get('.wb-link').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({url:'/pages/resolutions/detail?id=9'})
    old.wrapper.unmount()
  })

  it('决议表决按钮与 Web 一样仅显示给业委会，参与人列表可查看', async () => {
    const payload = {
      'GET /resolutions/9': { id: 9, title: '议案', status: 'PENDING', approval_mode: 'HALF_MAJORITY',
        can_vote: true, revision: 1, vote_deadline: '2099-01-01T00:00:00Z', participation: { voted: 1, expected: 7 } },
      'GET /resolutions/9/participants': [{ user_id: 2, display_name: '参与人甲' }],
      'POST /resolutions/9/votes': {}
    }
    respondWith({ ...payload, 'GET /me': user() })
    const guest = await mountPage(Resolution, { query: { id: '9' } })
    expect(byText(guest.wrapper, 'button', '反对')).toBeUndefined()
    await click(guest.wrapper, '已参与')
    expect(guest.wrapper.get('.res-person').attributes('aria-label')).toContain('参与人甲')
    guest.wrapper.unmount()
    respondWith({ ...payload, 'GET /me': user('MEMBER') })
    const member = await mountPage(Resolution, { query: { id: '9' } })
    await click(member.wrapper, '反对')
    expect(request('POST', '/resolutions/9/votes')).toBeUndefined()
    await click(member.wrapper, '确认提交')
    expect(request('POST', '/resolutions/9/votes').data).toEqual({ choice: 'DISAGREE', revision: 1 })
  })

  it('主任发起意见收集时提交调查范围和题目', async () => {
    respondWith({ 'GET /me': user('CHAIR'), 'GET /polls': empty, 'POST /polls': {} })
    const { wrapper } = await mountPage(Polls)
    await click(wrapper, '发起')
    await input(wrapper, '标题', '公共事务调查')
    await input(wrapper, '题目 1', '是否赞同')
    const form = wrapper.findComponent(PollForm)
    form.vm.date = '2099-01-03'
    form.vm.time = '18:30'
    await click(wrapper, '预览')
    expect(wrapper.text()).toContain('尚未发布')
    expect(request('POST', '/polls')).toBeUndefined()
    await click(wrapper, '发布')
    await click(wrapper, '确认发布')
    expect(request('POST', '/polls').data).toMatchObject({
      kind: 'SURVEY', title: '公共事务调查', survey_scope: 'OWNERS_AND_RESIDENTS',
      questions: [{ title: '是否赞同', qtype: 'AGREE_OPPOSE_ABSTAIN', required: true, options: [] }]
    })
    expect(new Date(request('POST', '/polls').data.deadline).toISOString()).toBe(request('POST', '/polls').data.deadline)
  })

  it('已撤回决议可修改并重提原编号，拒绝状态的决议才可重新发起', async () => {
    respondWith({
      'GET /me': user('CHAIR'),
      'GET /resolutions/9': { id: 9, title: '原决议', content: '原正文', status: 'WITHDRAWN', initiator: { id: 1 } },
      'GET /approval/flows': [{ id: 3, mode: 'DESIGNATED', name: '指定审批' }],
      'GET /system/limits': {},
      'POST /resolutions/9/resubmit': {}
    })
    const { wrapper } = await mountPage(Resolution, { query: { id: '9' } })
    expect(byText(wrapper, 'button', '新建决议')).toBeUndefined()
    await click(wrapper, '修改后重新提交')
    const form = wrapper.findComponent(ResolutionForm)
    expect(form.get('[placeholder="标题"]').element.value).toBe('原决议')
    form.vm.flowIndex = 0
    await input(form, '标题', '更新决议')
    uni.showModal.mockImplementationOnce(({ success }) => success({ confirm: true }))
    await click(form, '提交决议')
    expect(request('POST', '/resolutions/9/resubmit').data).toEqual({
      title: '更新决议', content: '原正文', approval_flow_id: 3
    })
  })
})

describe('信息公开阅读与互动', () => {
  it('列表触底追加旧公告并保留已有内容，详情记录阅读，点赞和回复提交正确目标', async () => {
    const first = { id: 7, title: '公告', summary: '公告正文摘要', publication: { author: '作者甲', location: '成都' } }
    respondWith({ 'GET /info/posts': ({ cursor }) => cursor
      ? { results: [first, { id: 8, title: '纯图片公告', summary: '' }], next_cursor: null }
      : { results: [first], next_cursor: 'older' } })
    const list = await mountPage(Info)
    expect(list.wrapper.text()).not.toContain('作者：')
    expect(list.wrapper.text()).not.toContain('发布地点：')
    expect(list.wrapper.findAll('.info-summary').map(item => item.text())).toEqual(['公告正文摘要'])
    await triggerPageHook('reachBottom')
    await flushPromises()
    expect(list.wrapper.findAll('.info-record .title').map(row => row.text())).toEqual(['公告', '纯图片公告'])
    expect(list.wrapper.text()).toContain('已显示全部')
    await triggerPageHook('reachBottom')
    await runLifecycle()
    expect(requests().filter(row => row.path === '/info/posts').map(row => row.data.cursor)).toEqual([undefined, 'older'])
    list.wrapper.unmount()

    const engagement = { read_count: 7, like_count: 0, comment_count: 1, liked: false }
    respondWith({
      'GET /info/posts/7': { title: '公告', publication: { author: '作者甲' }, pages: [{ blocks: [] }] },
      'POST /info/posts/7/read': engagement,
      'PUT /info/posts/7/like': { ...engagement, liked: true, like_count: 1 },
      'GET /info/posts/7/comments': params => params.thread_id ? empty : { count: 1, results: [{ id: 4, author: { name: '居民甲' }, body: '留言' }] },
      'POST /info/posts/7/comments': { engagement: { ...engagement, comment_count: 2 } }
    })
    const detail = await mountPage(InfoDetail, { query: { id: '7' } })
    expect(detail.wrapper.text()).toContain('阅读 7')
    await click(detail.wrapper, '点赞 0')
    expect(request('PUT', '/info/posts/7/like').data).toEqual({ liked: true })
    await click(detail.wrapper, '回复')
    await input(detail.wrapper, '友善交流，支持表情，最多 1000 字', ' 回复内容 ')
    await click(detail.wrapper, '发送回复')
    expect(request('POST', '/info/posts/7/comments').data).toEqual({ body: '回复内容', parent_id: 4 })
  })

  it('互动关闭时详情保留正文和阅读记录，隐藏整个底部面板', async () => {
    respondWith({
      'GET /info/posts/7': { title: '公告', interaction_enabled: false, pages: [{ blocks: [] }] },
      'POST /info/posts/7/read': { read_count: 7, interaction_enabled: false }
    })
    const { wrapper } = await mountPage(InfoDetail, { query: { id: '7' } })
    expect(wrapper.text()).toContain('公告')
    expect(wrapper.text()).not.toMatch(/阅读|留言|点赞/)
    expect(wrapper.find('#article-comments .card, .discussion-bar, .composer-shade').exists()).toBe(false)
    expect(request('POST', '/info/posts/7/read')).toBeDefined()
    expect(request('GET', '/info/posts/7/comments')).toBeUndefined()
  })

  it('触底出错后保留列表，重试同一批，下拉刷新作废旧响应', async () => {
    const first = { id: 9, title: '首批公告' }
    let pending
    let calls = 0
    uni.request.mockImplementation(({ data, success, fail }) => {
      if (!data.cursor) {
        success({ statusCode: 200, data: { results: [first], next_cursor: 'older' } })
      } else if (++calls === 1) {
        fail({ errMsg: '网络异常' })
      } else {
        pending = success
      }
    })
    const { wrapper } = await mountPage(Info)
    await triggerPageHook('reachBottom')
    await flushPromises()
    expect(wrapper.text()).toContain('首批公告')
    expect(wrapper.text()).toContain('网络异常')
    await byText(wrapper, 'button', '重试').trigger('click')
    await triggerPageHook('reachBottom')
    expect(calls).toBe(2)
    await triggerPageHook('pullDownRefresh')
    pending({ statusCode: 200, data: { results: [{ id: 8, title: '旧响应' }], next_cursor: null } })
    await flushPromises()
    expect(uni.stopPullDownRefresh).toHaveBeenCalledOnce()
    expect(wrapper.text()).not.toContain('旧响应')
  })
})
