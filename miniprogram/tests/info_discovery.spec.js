import { afterEach, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, respondWith, byText, requests } from './helpers'
import Info from '../pages/info/index.vue'

const article = { id: 10, title: '公共收益公告', summary: '公共收益公示', read_count: 8, comment_count: 3, like_count: 1 }
const result = { results: [article], count: 1, next_cursor: null, categories: ['财务公示', '社区生活'] }
const last = () => requests().filter(r => r.path === '/info/posts').at(-1).data
let wrapper
async function start(data = result) {
  respondWith({ 'GET /info/posts': data })
  wrapper = (await mountPage(Info)).wrapper
}
afterEach(() => {
  wrapper?.unmount()
  delete uni.$on
  delete uni.$off
  vi.useRealTimers()
})

it('独立展示置顶与精选，分类和关键词组合时高亮标题及正文', async () => {
  await start(params => params.category ? result : { ...result, results: [
    { ...article, id: 12, placement: 'pin', publication: { pin_until: '2027-01-01' } },
    { ...article, id: 11, placement: 'feature', publication: { cover_url: '/cover' } },
    article
  ] })
  expect(wrapper.findAll('.spotlight')).toHaveLength(2)
  expect(wrapper.findAll('.info-record')).toHaveLength(1)
  expect(wrapper.get('.feature-image').attributes('src')).toBe('/api/v1/cover')
  await byText(wrapper, '.category', '财务公示').trigger('click')
  await flushPromises()
  await wrapper.get('input').setValue(' 公共收益 ')
  await wrapper.get('.search-action').trigger('click')
  await flushPromises()
  expect(last()).toMatchObject({ discovery: 1, page: 1, category: '财务公示', q: '公共收益' })
  expect(wrapper.findAll('.hit').map(el => el.text())).toEqual(['公共收益', '公共收益'])
  expect(wrapper.find('.spotlight').exists()).toBe(false)
})

it('关闭互动后普通和精选文章都隐藏赞与留言计数，并移除评论排序', async () => {
  await start({ ...result, interaction_enabled: false, results: [
    { ...article, id: 11, placement: 'feature', publication: {} }, article
  ] })
  for (const row of wrapper.findAll('.spotlight, .info-record')) {
    expect(row.text()).toContain('阅读 8')
    expect(row.text()).not.toMatch(/赞|留言/)
  }
  await wrapper.get('.filter-button').trigger('click')
  expect(wrapper.text()).not.toContain('评论最多')
})

it('筛选草稿可取消、预览数量、应用后按未读与留言数检索', async () => {
  await start(params => params.count_only ? { count: 7 } : result)
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
  await wrapper.get('.filter-button').trigger('click')
  await byText(wrapper, '.pill-option', '自定义').trigger('click')
  expect(wrapper.get('.filter-actions .btn:last-child').attributes('disabled')).toBeDefined()
  await wrapper.get('.sheet-backdrop').trigger('click')
  expect(requests()).toHaveLength(1)
  await wrapper.get('.filter-button').trigger('click')
  for (const text of ['近 7 天', '评论最多', '未读']) await byText(wrapper, '.pill-option', text).trigger('click')
  await vi.advanceTimersByTimeAsync(350)
  expect(wrapper.get('.filter-actions').text()).toContain('7 篇')
  await wrapper.get('.filter-actions .btn:last-child').trigger('click')
  await flushPromises()
  expect(last()).toMatchObject({ sort: 'comment_count', read: 'unread' })
  expect(Date.parse(last().end) - Date.parse(last().start)).toBe(6 * 86400000)
  expect(wrapper.findAll('.facet')).toHaveLength(3)
})

it('阅读后列表更新统计，未读筛选移除刚读文章，并释放监听', async () => {
  uni.$on = vi.fn()
  uni.$off = vi.fn()
  await start(() => ({ ...result, results: [{ ...article }] }))
  const update = uni.$on.mock.calls[0][1]
  update({ id: '10', stats: { read_count: 9 } })
  await flushPromises()
  expect(wrapper.get('.info-record.seen').text()).toContain('阅读 9')
  await wrapper.get('.filter-button').trigger('click')
  await byText(wrapper, '.pill-option', '未读').trigger('click')
  await wrapper.get('.filter-actions .btn:last-child').trigger('click')
  await flushPromises()
  update({ id: '10', stats: { read_count: 10 } })
  await flushPromises()
  expect(wrapper.find('.info-record').exists()).toBe(false)
  expect(wrapper.get('.info-empty').text()).toContain('未找到相关文章')
  wrapper.unmount()
  wrapper = null
  expect(uni.$off).toHaveBeenCalledWith('info:read', update)
})
