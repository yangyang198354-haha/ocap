// ocap_profile_hierarchy GROUP_D：critical path 替代用例（小程序用户主页多步旅程）。
import { describe, expect, it, vi } from 'vitest'
import { mountPage, requests, respondWith } from './helpers.js'
import UserProfile from '../pages/account/user.vue'

const UNIT_A = {
  unit_id: 107, specific_part: '1栋1单元9层902号', role: 'HEAD', role_label: '产权业主',
  unit_type: 'RESIDENCE', unit_type_label: '住宅', area: '89.50', area_display: '89.50 ㎡'
}
const ME = (labels, units = []) => ({
  profile: { id: 1, nickname: '张三', phone: '138****0000' },
  identities: { is_guest: labels.includes('游客'), units, committee: null, labels }
})

describe('critical path（替代）：小程序用户主页实名降级与恢复（US-276）', () => {
  it('TC-E2E-1503：实名请求失败时无徽章，恢复后显示实名与徽章', async () => {
    uni.request.mockImplementation(({ url, success }) => {
      const path = url.replace('/api/v1', '')
      if (path === '/me') return success({ statusCode: 200, data: ME(['产权业主'], [UNIT_A]) })
      if (path === '/users/1/profile') return success({ statusCode: 500, data: { code: 'SERVER_ERROR' } })
      return success({ statusCode: 200, data: { results: [] } })
    })
    const failed = await mountPage(UserProfile, { query: { id: '1' } })
    expect(failed.wrapper.find('.real-name').exists()).toBe(false)
    expect(failed.wrapper.text()).not.toContain('已实名认证')

    respondWith({
      'GET /me': ME(['产权业主'], [UNIT_A]),
      'GET /me/housing': { units: [UNIT_A] },
      'GET /users/1/profile': { nickname: '张三', identity: { label: '产权业主' }, real_name: '杨扬' },
      'GET /ledger/reports': { results: [] }
    })
    const recovered = await mountPage(UserProfile, { query: { id: '1' } })
    const text = recovered.wrapper.text()
    expect(text).toMatch(/张三.*产权业主.*杨扬.*已实名认证/)
    expect(recovered.wrapper.get('.verified').text()).toContain('已实名认证')
  })
})

describe('个人名片公开视角', () => {
  for (const theme of ['bento', 'neon', 'terminal']) {
    it.each([true, false])(`${theme} 本人视角=%s 使用公开资料，支持头像放大和原生返回`, async self => {
      uni.setStorageSync('ocap_theme', theme)
      vi.stubGlobal('getCurrentPages', () => [{ route: 'pages/account/user' }])
      uni.downloadFile = vi.fn(({ success }) => success({ statusCode: 200, tempFilePath: 'wxfile://photo.jpg' }))
      uni.previewImage = vi.fn()
      try {
        respondWith({
          'GET /users/7/profile': {
            is_self: self, nickname: '小满', identity: { label: '产权业主' }, real_name: self ? null : '林小满',
            avatar_url: '/api/v1/attachments/photo/download', signature: self ? '  ' : '分享花种\n一起种花',
            phone: '13812345678', email: 'hidden@example.test', birthday: '1995-02-03'
          }
        })
        const { wrapper } = await mountPage(UserProfile, { query: { id: '7' } })
        expect(requests().map(r => r.path)).toEqual(['/users/7/profile'])
        expect(uni.setNavigationBarTitle).toHaveBeenCalledWith({ title: self ? '主页预览' : '个人主页' })
        expect(wrapper.get('.city').attributes('src')).toBe('/static/profile/' + theme + '.jpg')
        expect(wrapper.get('.city').attributes('mode')).toBe('widthFix')
        expect(wrapper.find('.portal-tabs').exists()).toBe(false)
        expect(wrapper.text()).not.toMatch(/编辑资料|主页预览|个人主页|签名档|这个人很懒|13812345678|hidden@|1995-02-03/)
        expect(wrapper.find('.real-name').exists()).toBe(!self)
        expect(wrapper.find('.verified').exists()).toBe(!self)
        expect(wrapper.find('.signature').exists()).toBe(!self)
        expect(wrapper.find('.divider').exists()).toBe(!self)
        if (!self) expect(wrapper.get('.signature').text()).toContain('分享花种\n一起种花')
        expect(uni.downloadFile).toHaveBeenCalledWith(expect.objectContaining({
          url: '/api/v1/attachments/photo/download', header: { Authorization: 'Bearer tok' }
        }))
        await wrapper.get('.avatar').trigger('click')
        expect(uni.previewImage).toHaveBeenCalledWith({ current: 'wxfile://photo.jpg', urls: ['wxfile://photo.jpg'] })
        await wrapper.get('.avatar').trigger('error')
        expect(wrapper.get('.initial').text()).toBe('小')
        wrapper.unmount()
      } finally {
        vi.unstubAllGlobals()
        delete uni.downloadFile
        delete uni.previewImage
      }
    })
  }
})
