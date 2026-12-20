import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { byText, mountPage, requests, respondWith } from './helpers'
import Me from '../pages/me/index.vue'
import Privacy from '../pages/privacy/index.vue'
import Settings from '../pages/settings/index.vue'
import Account from '../pages/account/index.vue'
import ProfilePane from '../pages/account/panes/ProfilePane.vue'

const sample = { id: 13, nickname: '胖子熊', gender: 1, birthday: '2024-01-31', signature: '你好', can_show_real_name: true }
function setup(extra = {}) {
  respondWith({
    'GET /me': { profile: sample },
    'GET /me/profile': sample,
    'PATCH /me/profile': fields => fields,
    'GET /approval/signature-template': { version: 'v1' },
    ...extra
  })
}
const patches = () => requests().filter(r => r.method === 'PATCH').map(r => r.data)
const open = (w, name) => byText(w, '.profile-row', name).trigger('click')

describe('个人资料逐项编辑', () => {
  it.each(['bento', 'neon', 'terminal'])('%s 名片引导填写签名，直接编辑后返回名片', async theme => {
    uni.setStorageSync('ocap_theme', theme)
    setup({ 'GET /me/profile': { ...sample, signature: '' } })
    const { wrapper: w } = await mountPage(Me)
    const row = w.get('.nameplate .bio-row')
    const terminal = theme === 'terminal'
    const hint = terminal ? '添加个性签名' : '写一句个性签名吧'
    expect(row.get('.bio-line').text()).toBe(hint)
    expect(row.find('.bio-pen').exists()).toBe(!terminal)
    expect(row.find('.bio-cursor').exists()).toBe(terminal)
    await row.trigger('click')
    await w.get('textarea').setValue('晚风')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.find('.sheet-mask').exists()).toBe(false)
    expect(row.get('.bio-line').text()).toBe('晚风')
    expect(row.get('.bio-mark').text()).toBe(terminal ? '>' : '❝')
    expect(row.find('.bio-cursor').exists()).toBe(terminal)
    await row.trigger('click')
    expect(w.get('textarea').element.value).toBe('晚风')
    await w.get('textarea').setValue('不保存')
    await w.get('.sheet-action').trigger('click')
    expect(w.find('.sheet-mask').exists()).toBe(false)
    expect(row.get('.bio-line').text()).toBe('晚风')
    await row.trigger('click')
    await w.get('textarea').setValue('')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(row.get('.bio-line').text()).toBe(hint)
    expect(patches()).toEqual([{ signature: '晚风' }, { signature: '' }])
    w.unmount()
  })

  it('已认证用户可以在隐私保护修改实名展示后预览自己的主页', async () => {
    setup({ 'GET /me/profile': { ...sample, real_name: '陈小雨' } })
    const { wrapper } = await mountPage(Privacy)
    await wrapper.get('switch').trigger('change', { detail: { value: true } })
    await flushPromises()
    expect(patches()).toEqual([{ real_name_visible: true }])
    expect(wrapper.get('.visibility-hint').text()).toContain('陈小雨')
    await wrapper.get('.preview').trigger('click')
    expect(uni.navigateTo).toHaveBeenLastCalledWith({ url: '/pages/account/user?id=13' })
  })

  it('取消退出保留登录，不发退出请求', async () => {
    uni.showModal.mockImplementation(({ success }) => success({ confirm: false }))
    const { wrapper } = await mountPage(Settings)
    await wrapper.get('.logout').trigger('click')
    expect(uni.showModal).toHaveBeenCalledOnce()
    expect(uni.getStorageSync('ocap_token')).toBe('tok')
    expect(requests()).toHaveLength(0)
  })
  it('个人名片遮住完整手机号，待处理数量可见，退出取消后仍保留会话', async () => {
    setup({
      'GET /me/profile':{ ...sample, phone:'13812345678' },
      'GET /me/housing':{units:[{role:'OWNER'}],pending_review_count:2}
    })
    const { wrapper } = await mountPage(Me)
    expect(wrapper.get('.phone').text()).toBe('138****5678')
    expect(wrapper.text()).not.toContain('13812345678')
    expect(wrapper.get('.pending').text()).toBe('2 条待处理')
    uni.showModal.mockImplementationOnce(({success}) => success({confirm:false}))
    await wrapper.get('.logout').trigger('click')
    expect(uni.getStorageSync('ocap_token')).toBe('tok')
    expect(requests().some(r => r.method === 'POST')).toBe(false)
  })

  it('原个人资料入口切到我的，仅首次直接弹出资料编辑', async () => {
    setup()
    await mountPage(Account, { query: { tab: 'profile' } })
    expect(uni.switchTab).toHaveBeenCalledWith(expect.objectContaining({ url: '/pages/me/index' }))
    const { wrapper } = await mountPage(Me)
    expect(wrapper.get('.sheet-head').text()).toContain('编辑资料')
    await open(wrapper, '昵称')
    expect(wrapper.get('input[name="nickname"]').attributes('type')).toBe('nickname')
    const again = await mountPage(Me)
    expect(again.wrapper.find('.sheet-mask').exists()).toBe(false)
  })

  it('房屋数量只统计产权房，切换到同住人或游客时刷新', async () => {
    function identity(label, units) {
      setup({ 'GET /me': { profile: sample, identities: { summary: { label }, units } } })
    }
    identity('业委会委员', [{ role: 'OWNER' }, { role: 'HEAD' }, { role: 'RESIDENT' }])
    const { wrapper } = await mountPage(ProfilePane)
    expect(wrapper.get('.badge').text()).toBe('业委会委员')
    expect(wrapper.findAll('.shortcut')[1].text()).toContain('已认证 2 套')
    identity('同住人', [{ role: 'RESIDENT' }])
    await wrapper.setProps({ revision: 2 })
    await flushPromises()
    expect(wrapper.findAll('.shortcut')[1].text()).toContain('已关联')
    expect(wrapper.findAll('.shortcut')[0].text()).toContain('1 套')
    identity('游客', [])
    await wrapper.setProps({ revision: 3 })
    await flushPromises()
    await wrapper.findAll('.shortcut')[0].trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/units/index' })
  })

  it.each(['bento', 'neon', 'terminal'])('%s 使用当前主题，性别与签名单独保存，取消不提交', async theme => {
    uni.setStorageSync('ocap_theme', theme)
    setup()
    const { wrapper: w } = await mountPage(Me)
    expect(w.get('.theme-root').classes()).toContain('theme-' + theme)
    expect(w.find('.sheet-mask').exists()).toBe(false)
    expect(w.get('.current-style').text()).toBe({ bento: '极光 Bento', neon: '霓虹玻璃', terminal: '赛博终端' }[theme])
    await w.get('.edit-profile').trigger('click')
    expect(w.findAll('.sheet-panel .profile-row .label').map(el => el.text())).toEqual(['昵称', '性别', '生日', '个性签名'])
    expect(w.get('.sheet-panel .visibility').text()).toContain('展示实名')
    expect(w.find('.sheet-panel switch').exists()).toBe(true)
    await open(w, '性别')
    await byText(w, '.choice', '女').trigger('click')
    await flushPromises()
    await open(w, '个性签名')
    await w.get('textarea').setValue('不保存')
    await w.get('.sheet-action').trigger('click')
    await open(w, '个性签名')
    expect(w.get('textarea').element.value).toBe('你好')
    await w.get('textarea').setValue('晚风')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(patches()).toEqual([{ gender: 2 }, { signature: '晚风' }])
    await w.get('.sheet-done').trigger('click')
    expect(w.find('.sheet-mask').exists()).toBe(false)
    expect(w.get('.bio-line').text()).toBe('晚风')
  })

  it('生日滚轮切换闰月自动修正天数，清除仅提交 null', async () => {
    setup()
    const { wrapper: w } = await mountPage(Me)
    await w.get('.edit-profile').trigger('click')
    expect(w.find('.clear-date').exists()).toBe(false)
    await open(w, '生日')
    await w.get('picker-view').trigger('change', { detail: { value: [124, 1, 30] } })
    expect(w.findAll('picker-view-column')[2].findAll('.date-item')).toHaveLength(29)
    await w.get('.sheet-done').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('2024-02-29')
    await open(w, '生日')
    await w.get('.clear-date').trigger('click')
    await flushPromises()
    expect(patches()).toEqual([{ birthday: '2024-02-29' }, { birthday: null }])
    expect(byText(w, '.profile-row', '生日').text()).toContain('未填写')
  })

  it('点击头像直接使用微信原生选择器，取消不上传，选中后回显', async () => {
    setup()
    uni.chooseMessageFile = vi.fn()
    uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: '{"id":12}' }))
    try {
      const { wrapper: w } = await mountPage(Me)
      const button = w.get('button.avatar-trigger[open-type="chooseAvatar"]')
      expect(button.find('.portrait').exists()).toBe(true)
      await button.trigger('click')
      expect(w.find('.sheet-mask').exists()).toBe(false)
      await button.trigger('chooseavatar', { detail: {} })
      expect(uni.uploadFile).not.toHaveBeenCalled()
      await button.trigger('chooseavatar', { detail: { avatarUrl: '/tmp/wechat.jpg' } })
      await flushPromises()
      expect(w.get('.avatar-image').attributes('src')).toBe('/tmp/wechat.jpg')
      expect(uni.chooseMessageFile).not.toHaveBeenCalled()
      expect(uni.chooseImage).not.toHaveBeenCalled()
      expect(patches()).toEqual([{ avatar_attachment_id: 12 }])
    } finally {
      delete uni.chooseMessageFile
    }
  })

  it('相机返回后资料刷新尚未完成时仍可接收原生头像，旧响应不能覆盖新头像', async () => {
    setup()
    const { wrapper: w } = await mountPage(ProfilePane)
    const request = uni.request.getMockImplementation()
    let finish
    uni.request.mockImplementation(opts => {
      if (opts.method === 'GET' && opts.url.endsWith('/me/profile')) {
        finish = () => opts.success({ statusCode: 200, data: { ...sample, avatar_url: '/old.png' } })
      } else request(opts)
    })
    uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: '{"id":42}' }))
    await w.setProps({ revision: 2 })
    await flushPromises()
    await w.get('.avatar-trigger').trigger('chooseavatar', { detail: { avatarUrl: '/tmp/camera.jpg' } })
    await flushPromises()
    finish()
    await flushPromises()
    expect(patches()).toEqual([{ avatar_attachment_id: 42 }])
    expect(w.get('.avatar-image').attributes('src')).toBe('/tmp/camera.jpg')
  })

  it('保存失败保留编辑内容，实名开关回退，非产权业主不能开启', async () => {
    setup({ 'PATCH /me/profile': undefined })
    const { wrapper: w } = await mountPage(ProfilePane)
    await w.get('.edit-profile').trigger('click')
    await w.get('switch').trigger('change', { detail: { value: true } })
    await flushPromises()
    expect(w.text()).toContain('主页仅展示昵称')
    await open(w, '昵称')
    await w.get('input').setValue('新名字')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.get('input').element.value).toBe('新名字')
    expect(patches()).toEqual([{ real_name_visible: true }, { nickname: '新名字' }])
    setup({ 'GET /me/profile': { can_show_real_name: false } })
    const guest = await mountPage(Me)
    await guest.wrapper.get('.edit-profile').trigger('click')
    expect(guest.wrapper.find('switch').exists()).toBe(false)
  })

  it('个人主页、手写签名可达，返回后刷新签名状态与绑定摘要', async () => {
    setup()
    const { wrapper: w } = await mountPage(ProfilePane)
    expect(w.get('.public-profile').text()).toBe('预览主页')
    await w.get('.public-profile').trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/account/user?id=13' })
    expect(byText(w, '.profile-row', '手写签名').text()).toContain('已设置')
    await open(w, '手写签名')
    expect(uni.navigateTo).toHaveBeenLastCalledWith({ url: '/pages/account/index?tab=signature' })
    const page = await mountPage(Account, { query: { tab: 'signature' } })
    expect(uni.setNavigationBarTitle).toHaveBeenCalledWith({ title: '手写签名' })
    expect(page.wrapper.get('.title').text()).toBe('手写签名')
    expect(page.wrapper.text()).toContain('重新手写并替换')
    setup({ 'GET /approval/signature-template': {}, 'GET /me/profile': { phone: '138****5678' } })
    await w.setProps({ revision: 1 })
    await flushPromises()
    expect(byText(w, '.profile-row', '手写签名').text()).toContain('未设置')
    const security = await mountPage(Account, { query: { tab: 'security' } })
    expect(security.wrapper.text()).toContain('138****5678')
  })
})
