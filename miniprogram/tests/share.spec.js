import { afterEach, describe, expect, it, vi } from 'vitest'
import { effectScope, nextTick, ref } from 'vue'
import { usePageShare } from '../utils/usePageShare'
import { byText, mountPage, respondWith } from './helpers'
import { triggerPageHook } from './stubs/uni-app'
import { shareDestination, shareTarget } from '../utils/share'
import { redirectToLogin } from '../utils/http'
import Article from '../pages/info/detail.vue'
import Poll from '../pages/polls/detail.vue'
import Home from '../pages/index/index.vue'
import Setup from '../pages/profile-setup/index.vue'

const imageUrl = '/static/app-icon.png'
afterEach(() => {
  vi.unstubAllGlobals()
  delete uni.showShareMenu
  delete uni.hideShareMenu
})

describe('微信分享权限', () => {
  it('首页不携带身份和路由参数', async () => {
    uni.showShareMenu = vi.fn()
    respondWith({})
    await mountPage(Home, { query: { token: 'private' } })
    expect(uni.showShareMenu).not.toHaveBeenCalled()
    expect(await triggerPageHook('message')).toEqual([{ title: '赛博红枫', path: '/pages/index/index', imageUrl }])
    expect(await triggerPageHook('timeline')).toEqual([{ title: '赛博红枫', query: '', imageUrl }])
  })

  it('资讯仅分享文章编号，禁用默认截图', async () => {
    uni.showShareMenu = vi.fn()
    respondWith({ 'GET /info/posts/12': { title: '内部标题', pages: [], interaction_enabled: false } })
    await mountPage(Article, { query: { id: '12', token: 'private' } })
    expect(uni.showShareMenu).toHaveBeenCalledWith({ menus: ['shareAppMessage', 'shareTimeline'], fail: expect.any(Function) })
    const card = { title: '赛博红枫 · 社区资讯', imageUrl }
    expect(await triggerPageHook('message')).toEqual([{ ...card, path: '/pages/info/detail?id=12' }])
    expect(await triggerPageHook('timeline')).toEqual([{ ...card, query: 'id=12' }])
  })

  it('下线文章隐藏两个菜单，回调不泄露编号', async () => {
    uni.hideShareMenu = vi.fn()
    respondWith({})
    await mountPage(Article, { query: { id: '12' } })
    expect(uni.hideShareMenu).toHaveBeenCalledWith({ menus: ['shareAppMessage', 'shareTimeline'], fail: expect.any(Function) })
    expect(await triggerPageHook('timeline')).toMatchObject([{ query: '', imageUrl }])
    expect(await triggerPageHook('message')).toMatchObject([{ path: '/pages/index/index' }])
  })

  it('组合请求被微信拒绝时仅重试好友分享，重新显示页面时恢复两种分享', async () => {
    uni.showShareMenu = vi.fn().mockImplementationOnce(({ fail }) => fail({ errMsg: 'showShareMenu:fail no permission' }))
    uni.hideShareMenu = vi.fn()
    const scope = effectScope()
    scope.run(() => usePageShare('info', () => ({ id: 12 })))
    await triggerPageHook('show')
    expect(uni.hideShareMenu.mock.calls.map(([o]) => o.menus)).toEqual([['shareTimeline']])
    await triggerPageHook('hide')
    await triggerPageHook('show')
    expect(uni.showShareMenu.mock.calls.map(([o]) => o.menus)).toEqual([
      ['shareAppMessage', 'shareTimeline'], ['shareAppMessage'], ['shareAppMessage', 'shareTimeline']
    ])
    scope.stop()
  })

  it('好友和朋友圈均被拒绝时停止重试，隐藏失败也不抛出异常', async () => {
    uni.showShareMenu = vi.fn().mockRejectedValue({ errMsg: 'showShareMenu:fail no permission' })
    uni.hideShareMenu = vi.fn(() => { throw new Error('hideShareMenu:fail no permission') })
    respondWith({ 'GET /info/posts/12': { title: '公告', pages: [] } })
    const { wrapper } = await mountPage(Article, { query: { id: '12' } })
    expect(uni.showShareMenu).toHaveBeenCalledTimes(2)
    expect(uni.hideShareMenu).toHaveBeenLastCalledWith(expect.objectContaining({ menus: ['shareAppMessage', 'shareTimeline'] }))
    expect(uni.showToast).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('页面隐藏、权限收回或卸载后，旧回调不能重新开启分享', async () => {
    uni.showShareMenu = vi.fn()
    uni.hideShareMenu = vi.fn().mockRejectedValue({ errMsg: 'hideShareMenu:fail no permission' })
    const row = ref({ id: 12 })
    const scope = effectScope()
    const share = scope.run(() => usePageShare('info', () => row.value))
    await triggerPageHook('show')
    await triggerPageHook('hide')
    uni.showShareMenu.mock.calls[0][0].fail()
    await triggerPageHook('show')
    row.value = null
    await nextTick()
    uni.showShareMenu.mock.calls[1][0].fail()
    expect(share.timeline().query).toBe('')
    expect(share.message().path).toBe('/pages/index/index')
    row.value = { id: 13 }
    await nextTick()
    scope.stop()
    uni.showShareMenu.mock.calls[2][0].fail()
    expect(uni.showShareMenu).toHaveBeenCalledTimes(3)
    expect(uni.hideShareMenu).toHaveBeenCalledTimes(1)
  })

  it('分享投票不携带答案、邀请和作答权限', async () => {
    respondWith({ 'GET /polls/7': { id: 7, kind: 'REP_VOTE', status: 'OPEN', questions: [],
      can_respond: false, my_response: [{ question_id: 1, value: 'private' }] } })
    await mountPage(Poll, { query: { id: '7', invite: 'private' } })
    const card = { title: '赛博红枫 · 业主代表表决', imageUrl }
    expect(await triggerPageHook('message')).toEqual([{ ...card, path: '/pages/polls/detail?id=7' }])
    expect(await triggerPageHook('timeline')).toEqual([{ ...card, query: 'id=7' }])
  })

  it('按公开范围和活动状态放行', () => {
    const resolution = (status, approval_mode) => shareTarget('resolutions', { id: 3, status, approval_mode })
    for (const status of ['APPROVED', 'REJECTED']) expect(resolution(status).query).toBe('id=3')
    expect(resolution('PENDING', 'HALF_MAJORITY').path).toBe('/pages/resolutions/detail?id=3')
    expect(resolution('PENDING', 'DESIGNATED')).toBeNull()
    expect(resolution('WITHDRAWN', 'HALF_MAJORITY')).toBeNull()
    const poll = (kind, status) => shareTarget('polls', { id: 7, kind, status })
    expect(poll('SURVEY', 'OPEN').query).toBe('id=7')
    expect(poll('SURVEY', 'CLOSED')).toBeNull()
    expect(poll('REP_VOTE', 'CLOSED').title).toContain('决议')
    expect(poll('REP_VOTE', 'DRAFT')).toBeNull()
    expect(shareTarget('reports', { id: 1 })).toBeNull()
  })

  it('邀请卡和扫码邀请在登录、完善资料后回到同一份邀请', () => {
    const invite = '0123456789abcdef'.repeat(2)
    const page = {route:'pages/invite/index',options:{scene:invite}}
    vi.stubGlobal('getCurrentPages', () => [page])
    expect(shareDestination('/pages/login/index')).toBe('/pages/login/index?invite='+invite)
    page.options = { invite }
    expect(shareDestination('/pages/profile-setup/index')).toBe('/pages/profile-setup/index?invite='+invite)
    expect(shareDestination()).toBe('/pages/invite/index?invite='+invite)
    page.options.invite += '&next=other'
    expect(shareDestination()).toBe('/pages/index/index')
  })
  it('登录和完善资料只保留允许的详情路径', () => {
    const page = { route: 'pages/info/detail', options: { id: '3', token: 'private' } }
    vi.stubGlobal('getCurrentPages', () => [page])
    redirectToLogin()
    expect(uni.reLaunch).toHaveBeenCalledWith(expect.objectContaining({ url: '/pages/login/index?shareSection=info&id=3' }))
    page.route = 'pages/login/index'
    page.options = { shareSection: 'info', id: '3' }
    expect(shareDestination('/pages/profile-setup/index')).toBe('/pages/profile-setup/index?shareSection=info&id=3')
    expect(shareDestination()).toBe('/pages/info/detail?id=3')
    page.options.shareSection = 'approvals'
    expect(shareDestination()).toBe('/pages/index/index')
  })

  it.each(['保存', '跳过'])('从分享进入的用户%s资料后只回到原详情', async action => {
    const options = { shareSection: 'info', id: '12', token: 'private' }
    vi.stubGlobal('getCurrentPages', () => [{ route: 'pages/profile-setup/index', options }])
    respondWith({ 'PATCH /me/profile': fields => fields })
    const { wrapper } = await mountPage(Setup, { query: options })
    if (action === '保存') await wrapper.vm.save({ detail: { value: { nickname: '小枫' } } })
    else await byText(wrapper, 'button', '稍后设置').trigger('click')
    expect(uni.reLaunch).toHaveBeenLastCalledWith({ url: '/pages/info/detail?id=12' })
    wrapper.unmount()
  })
  it.each(['0', '1&token=x', '../2', '1.5', '9999999999999999999'])('拒绝非法编号 %s', id => {
    expect(shareTarget('info', { id })).toBeNull()
  })
})
