import { describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, respondWith, requests, byText } from './helpers'
import { triggerPageHook } from './stubs/uni-app'
import { exportVisual } from './visual-export'
import { resolution, participants, feed } from './resolutionFixtures'
import List from '../pages/resolutions/index.vue'
import Detail from '../pages/resolutions/detail.vue'
import Poll from '../pages/polls/detail.vue'

const user = position => ({ profile: { id: 1 }, identities: { committee: position ? { position } : null } })
const routes = {
  'GET /me': user(),
  'GET /resolutions': feed,
  'GET /resolutions/1': resolution,
  'GET /resolutions/1/participants': { count: 5, results: participants },
  'GET /users/2/profile': {
    nickname: '陈委员', identity: { label: '业委会委员' }, signature: '让小区更美好',
    phone: '13800000000', real_name: '非公开姓名', choice: 'DISAGREE'
  }
}
const click = async (target) => {
  await target.trigger('click')
  await flushPromises()
}
const query = { id: '1' }

describe('议事记录 · 目录、名片与表决', () => {
  it.each(['bento', 'neon', 'terminal'])('普通用户从参与进度展开头像，点开公开名片，关闭后仍保留名单 · %s', async theme => {
    uni.setStorageSync('ocap_theme', theme)
    respondWith(routes)
    const { wrapper } = await mountPage(List)
    expect(wrapper.find('.res-tabs').exists()).toBe(false)
    expect(wrapper.findAll('.res-mini')).toHaveLength(3)
    expect(requests().some(r => r.path.endsWith('/participants'))).toBe(false)
    await click(wrapper.get('.res-toggle'))
    expect(wrapper.findAll('.res-person')).toHaveLength(5)
    exportVisual('pages/resolutions/index', theme, wrapper.html(), 'resolution-roster')
    await click(wrapper.get('.res-person .res-face'))
    const card = wrapper.get('.res-business')
    expect(card.text()).toContain('陈委员业委会委员让小区更美好')
    expect(card.text()).not.toMatch(/13800000000|非公开姓名|DISAGREE/)
    expect(card.get('.res-sky').attributes('src')).toBe('/static/profile/' + theme + '.jpg')
    expect(card.get('.res-landscape .res-sky').attributes('mode')).toBe('widthFix')
    exportVisual('pages/resolutions/index', theme, wrapper.html(), 'resolution-card')
    await click(wrapper.get('.res-x'))
    expect(wrapper.find('.res-veil').exists()).toBe(false)
    expect(wrapper.get('.res-roster').text()).not.toContain('陈委员')
    expect(wrapper.get('.res-person').attributes('aria-label')).toContain('陈委员')
    expect(uni.navigateTo).not.toHaveBeenCalled()
    await click(wrapper.get('.res-toggle'))
    expect(wrapper.find('.res-roster').exists()).toBe(false)
    wrapper.unmount()
  })

  it('详情头像从受保护附件下载，外部图片不携带凭据，名片失败可重试', async () => {
    const avatar = '/api/v1/attachments/abc-123/download'
    uni.downloadFile = vi.fn(({ success }) => success({ statusCode: 200, tempFilePath: 'wxfile://avatar' }))
    try {
      const people = [{ ...participants[0], avatar_url: avatar }, { ...participants[1], avatar_url: 'https://example.com/a.png' }]
      respondWith({ ...routes, 'GET /resolutions/1/participants': { results: people }, 'GET /users/2/profile': undefined })
      const { wrapper } = await mountPage(Detail, { query })
      await click(wrapper.get('.res-toggle'))
      expect(uni.downloadFile.mock.calls.every(([o]) => o.url === avatar && o.header.Authorization === 'Bearer tok')).toBe(true)
      expect(wrapper.get('.res-person image').attributes('src')).toBe('wxfile://avatar')
      await click(wrapper.get('.res-person'))
      expect(wrapper.get('.res-sheet').text()).toContain('名片暂时无法查看')
      respondWith(routes)
      await click(wrapper.get('.res-sheet .wb-link'))
      expect(wrapper.get('.res-business').text()).toContain('陈委员')
      wrapper.unmount()
    } finally { delete uni.downloadFile }
  })

  it('服务器按来源、关键词、状态和年份组合筛选，下拉刷新保留条件，清除恢复目录', async () => {
    respondWith(routes)
    const { wrapper } = await mountPage(List)
    const tap = name => click(byText(wrapper, 'button', name))
    await tap('业委会议题')
    await wrapper.get('input').setValue(' 车库 ')
    await click(wrapper.get('.res-search .wb-link'))
    await tap('筛选')
    await tap('已通过')
    await tap('2025')
    await tap('确定')
    await triggerPageHook('pullDownRefresh')
    expect(requests().at(-1).data).toMatchObject({ source: 'COMMITTEE', q: '车库', status: 'APPROVED', year: 2025 })
    expect(uni.stopPullDownRefresh).toHaveBeenCalled()
    await click(wrapper.get('.wb-chips .wb-link'))
    expect(requests().at(-1).data).toEqual({ scope: 'public', discovery: 1, page: 1, page_size: 20 })
    await click(wrapper.findAll('.res-title')[1])
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/polls/detail?id=1' })
    wrapper.unmount()
  })

  it('截止后禁止表决，保留票数及本轮参与名单', async () => {
    respondWith({ ...routes, 'GET /me': user('MEMBER'),
      'GET /resolutions/1': { ...resolution, vote_deadline: '2020-01-01T00:00:00Z' } })
    const { wrapper } = await mountPage(Detail, { query })
    expect(wrapper.text()).toContain('结果统计中')
    expect(wrapper.find('.wb-dock').exists()).toBe(false)
    expect(wrapper.get('.vote-agree').attributes('style')).toContain('width: 80%')
    await click(wrapper.get('.res-toggle'))
    expect(wrapper.findAll('.res-person')).toHaveLength(5)
    wrapper.unmount()
  })

  it('确认前可返回修改，提交后已表决状态阻止重复提交', async () => {
    let voted = false
    respondWith({ ...routes, 'GET /me': user('MEMBER'),
      'GET /resolutions/1': () => ({ ...resolution, can_vote: !voted, has_voted: voted }),
      'POST /resolutions/1/votes': () => { voted = true; return {} } })
    const { wrapper } = await mountPage(Detail, { query })
    const tap = name => click(byText(wrapper, 'button', name))
    await tap('反对')
    await tap('返回修改')
    expect(voted).toBe(false)
    await tap('弃权')
    await tap('确认提交')
    expect(requests().filter(r => r.method === 'POST').map(r => r.data)).toEqual([{ choice: 'ABSTAIN', revision: 2 }])
    expect(wrapper.get('.wb-dock').text()).toContain('您已完成本轮表决')
    wrapper.unmount()
  })

  it('代表决议按题型展示公布结果，没有判定的题目不推断通过', async () => {
    respondWith({ 'GET /polls/1': { kind: 'REP_VOTE', status: 'CLOSED', title: '改造方案',
      results: { responses: 3, participants: 4, questions: [
        { id: 1, title: '方案', options: [{ value: '甲', count: 2, percentage: 66.7 }] },
        { id: 2, title: '是否同意', counts: { AGREE: 2, DISAGREE: 1, ABSTAIN: 0 }, denominator: 4, passed: false }
      ] } } })
    const { wrapper } = await mountPage(Poll, { query })
    expect(wrapper.text()).toContain('已参与 3 / 4')
    expect(wrapper.get('.res-option').text()).toContain('66.7%')
    expect(wrapper.findAll('.res-rule')).toHaveLength(1)
    expect(wrapper.get('.res-rule').text()).toContain('未通过')
    wrapper.unmount()
  })

  it('主任可预览、返回修改，空白标题不能发起，只有确认才提交', async () => {
    respondWith({ ...routes, 'GET /me': user('CHAIR'), 'GET /system/limits': {},
      'GET /approval/flows': [{ id: 8, mode: 'DESIGNATED', name: '指定审批' }], 'POST /resolutions': {} })
    const { wrapper } = await mountPage(List)
    const tap = name => click(byText(wrapper, 'button', name))
    await tap('我发起的')
    await tap('发起决议')
    uni.showToast.mockReturnValueOnce(Promise.resolve())
    await tap('提交决议')
    expect(uni.showModal).not.toHaveBeenCalled()
    await wrapper.get('input').setValue('新议案')
    await wrapper.get('textarea').setValue('议案正文')
    await tap('预览')
    expect(wrapper.get('.res-prose').text()).toBe('议案正文')
    await tap('返回修改')
    expect(wrapper.get('input').element.value).toBe('新议案')
    expect(requests().some(r => r.method === 'POST')).toBe(false)
    uni.showModal.mockImplementationOnce(({ success }) => success({ confirm: true }))
    await tap('提交决议')
    expect(requests().find(r => r.method === 'POST').data).toEqual({
      title: '新议案', content: '议案正文', approval_flow_id: 8, attachment_ids: []
    })
    wrapper.unmount()
  })
})
