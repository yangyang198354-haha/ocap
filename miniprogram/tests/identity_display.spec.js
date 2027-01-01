import { flushPromises } from '@vue/test-utils'
// TC-MP-501~503：小程序身份与认证房屋展示（US-145/146/148 / AC-146-01~08、AC-148-01/02）
import { describe, expect, it } from 'vitest'
import { mountPage, respondWith } from './helpers.js'
import Index from '../pages/index/index.vue'
import UserProfile from '../pages/account/user.vue'

const UNIT_A = {
  unit_id: 107, specific_part: '1栋1单元9层902号', role: 'HEAD', role_label: '产权业主',
  unit_type: 'RESIDENCE', unit_type_label: '住宅', area: '89.50', area_display: '89.50 ㎡'
}
const UNIT_B = {
  unit_id: 108, specific_part: '2栋1单元3层301号', role: 'RESIDENT', role_label: '同住人',
  unit_type: 'APARTMENT', unit_type_label: '公寓', area: null, area_display: '未登记'
}

const ME = (labels, units = []) => ({
  profile: { id: 1, nickname: '张三', phone: '138****0000' },
  identities: { is_guest: labels.includes('游客'), units, committee: null, labels }
})

describe('小程序认证房屋（US-146 / US-148）', () => {
  it('TC-MP-501 首页展示认证房屋摘要并可进入我的房屋', async () => {
    respondWith({
      'GET /me': ME(['产权业主'], [UNIT_A, UNIT_B]),
      'GET /approval/tasks': { results: [] },
      'GET /resolutions': { results: [] },
      'GET /polls': { results: [] }
    })
    const { wrapper } = await mountPage(Index)
    const text = wrapper.text()
    expect(text).toContain('身份：产权业主')
    expect(text).toContain('共 2 套')
    for (const detail of ['1栋1单元9层902号', '共 2 套']) expect(wrapper.get('.home-property').text()).toContain(detail)
    const card = wrapper.get('.home-housing')
    await card.trigger('click')
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/units/index' })
  })

  it('TC-MP-502 游客：不显示“我的房屋”，欢迎区提供“去关联房屋”（AC-354-01）', async () => {
    respondWith({
      'GET /me': ME(['游客']),
      'GET /approval/tasks': { results: [] },
      'GET /resolutions': { results: [] },
      'GET /polls': { results: [] }
    })
    const { wrapper } = await mountPage(Index)
    const text = wrapper.text()
    expect(text).toContain('身份：游客')
    expect(text).not.toContain('共 0 套')
    expect(text).not.toContain('我的房屋')
    expect(text).toContain('去关联房屋')
  })

  it('TC-MP-503 用户主页显示单一身份，不出现“户主”', async () => {
    respondWith({
      'GET /users/1/profile': { nickname: '张三', identity: { label: '产权业主' } },
      'GET /ledger/reports': { results: [] }
    })
    const { wrapper } = await mountPage(UserProfile, { query: { id: '1' } })
    const text = wrapper.text()
    expect(text).toContain('产权业主')
    expect(wrapper.findAll('.identity-badge').map(item => item.text())).toEqual(['产权业主'])
    expect(text).not.toContain('户主')
  })

  it('TC-MP-504 个人名片依次显示昵称、身份和带认证徽章的公开实名', async () => {
    respondWith({
      'GET /me': ME(['产权业主'], [UNIT_A]),
      'GET /me/housing': { units: [UNIT_A] },
      'GET /users/1/profile': { nickname: '张三', identity: { label: '产权业主' }, real_name: '杨扬' },
      'GET /ledger/reports': { results: [] }
    })
    const { wrapper } = await mountPage(UserProfile, { query: { id: '1' } })
    const text = wrapper.text()
    expect(wrapper.get('.nickname').text()).toBe('张三')
    expect(text.indexOf('张三')).toBeLessThan(text.indexOf('产权业主'))
    expect(text.indexOf('产权业主')).toBeLessThan(text.indexOf('杨扬'))
    expect(wrapper.get('.real-value').text()).toBe('杨扬')
    expect(wrapper.get('.verified').text()).toContain('已实名认证')
  })

  it('TC-MP-505 名片服务异常时不显示认证信息并提供重试（AC-276-02/276-03）', async () => {
    uni.request.mockImplementation(({ url, success }) => {
      const path = url.replace('/api/v1', '')
      if (path === '/me') return success({ statusCode: 200, data: ME(['产权业主'], [UNIT_A]) })
      if (path === '/users/1/profile') return success({ statusCode: 500, data: { code: 'SERVER_ERROR' } })
      return success({ statusCode: 200, data: { results: [] } })
    })
    const { wrapper } = await mountPage(UserProfile, { query: { id: '1' } })
    expect(wrapper.find('.real-name').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('已实名认证')
    expect(wrapper.text()).toContain('名片暂时无法查看')
    expect(wrapper.text()).not.toContain('用户不存在或已注销')
    respondWith({})
    await wrapper.get('button').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('用户不存在或已注销')
  })
})
