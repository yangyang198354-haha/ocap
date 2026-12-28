import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { KeepAlive, h } from 'vue'
import { RouterView, createMemoryHistory, createRouter } from 'vue-router'
import ElementPlus from 'element-plus'
import InfoList from '@/portal/InfoList.vue'
import { infoApi } from '@/shared/api'

vi.mock('@/shared/api', () => ({ infoApi: { list: vi.fn(), detail: vi.fn(), read: vi.fn(), comments: vi.fn() } }))

const first = { id: 2, title: '最新公告' }
const older = { id: 1, title: '较早公告' }
let wrapper

afterEach(() => {
  wrapper?.unmount()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  infoApi.list.mockReset()
})

async function openFeed() {
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/info', component: InfoList },
    { path: '/info/:id', component: { render: () => h('p', '公告详情') } }
  ] })
  await router.push('/info')
  const host = { render: () => h(RouterView, {}, {
    default: ({ Component }) => h(KeepAlive, { include: 'InfoList' }, () => Component)
  }) }
  wrapper = mount(host, { global: { plugins: [router, ElementPlus] } })
  await flushPromises()
  return router
}

describe('居民端信息公开滚动加载', () => {
  it('分类按配置顺序展示，切换清空旧游标，后续页保留分类', async () => {
    const categories = ['社区活动', '财务公示']
    infoApi.list.mockResolvedValueOnce({ categories, results:[first], next_cursor:'old' })
      .mockResolvedValueOnce({ categories, results:[older], next_cursor:'filtered' })
      .mockResolvedValueOnce({ categories, results:[], next_cursor:null })
    await openFeed()
    const tabs = wrapper.findAll('.category-tab')
    expect(tabs.map(tab => tab.text())).toEqual(['全部', ...categories])
    await wrapper.get('.category-expand').trigger('click')
    expect(wrapper.get('.category-strip').classes()).toContain('expanded')
    await tabs[2].trigger('click')
    await flushPromises()
    expect(wrapper.get('.category-expand').attributes('aria-expanded')).toBe('false')
    expect(infoApi.list).toHaveBeenLastCalledWith({ discovery:1, category:'财务公示', page_size:20, page:1, feed:1 })
    expect(wrapper.text()).not.toContain(first.title)
    await wrapper.get('.info-list-footer button').trigger('click')
    await flushPromises()
    expect(infoApi.list).toHaveBeenLastCalledWith(expect.objectContaining({ category:'财务公示', cursor:'filtered' }))
  })

  it('接近底部时只发出一次请求，追加并去重，详情返回后保留列表和位置', async () => {
    const observers = []
    vi.stubGlobal('IntersectionObserver', class {
      constructor(callback) {
        this.callback = callback
        observers.push(this)
      }
      observe() {}
      disconnect() {}
    })
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
    let finish
    infoApi.list.mockResolvedValueOnce({ results: [first], next_cursor: 'older' })
      .mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    const router = await openFeed()
    observers[0].callback([{ isIntersecting: true }])
    observers[0].callback([{ isIntersecting: true }])
    expect(infoApi.list).toHaveBeenCalledTimes(2)
    expect(infoApi.list).toHaveBeenLastCalledWith({ discovery: 1, category: '', feed: 1, page: 2, page_size: 20, cursor: 'older' })
    finish({ results: [first, older], next_cursor: null })
    await flushPromises()
    expect(wrapper.findAll('.info-record-title').map(row => row.text())).toEqual(['最新公告', '较早公告'])
    expect(wrapper.text()).toContain('已显示全部')

    vi.stubGlobal('scrollY', 395)
    await router.push('/info/1')
    await flushPromises()
    expect(wrapper.text()).toContain('公告详情')
    vi.stubGlobal('scrollY', 0)
    await router.push('/info')
    await flushPromises()
    expect(scrollTo).toHaveBeenCalledWith(0, 395)
    expect(wrapper.text()).toContain('较早公告')
    expect(infoApi.list).toHaveBeenCalledTimes(2)
  })

  it('加载失败保留旧列表并用同一游标重试，结束后不再提供加载入口', async () => {
    infoApi.list.mockResolvedValueOnce({ results: [first], next_cursor: 'older' })
      .mockRejectedValueOnce(new Error('网络异常'))
      .mockResolvedValueOnce({ results: [older], next_cursor: null })
    await openFeed()
    await wrapper.findAll('button').find(button => button.text() === '加载更多').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('最新公告')
    expect(wrapper.text()).toContain('网络异常')
    await wrapper.findAll('button').find(button => button.text() === '重试').trigger('click')
    await flushPromises()
    expect(infoApi.list.mock.calls[2]).toEqual(infoApi.list.mock.calls[1])
    expect(wrapper.text()).toContain('较早公告')
    expect(wrapper.text()).toContain('已显示全部')
    expect(wrapper.text()).not.toContain('加载更多')
  })
})

it('宽屏选中公告在右栏阅读、收藏与筛选，保留独立链接', async () => {
  vi.stubGlobal('matchMedia', () => ({ matches: true }))
  infoApi.list.mockResolvedValueOnce({ results: [first, older], next_cursor: null })
  infoApi.detail.mockImplementation(async id => ({ title: '文章' + id, pages: [{ html: '<p>正文</p>' }] }))
  infoApi.comments.mockResolvedValue({ results: [], count: 0 })
  infoApi.read.mockResolvedValue({})
  const router = await openFeed()
  await wrapper.findAll('.info-record-title a')[1].trigger('click', { button: 0 })
  await flushPromises()
  expect(router.currentRoute.value.path).toBe('/info')
  expect(wrapper.get('.reader-pane h2').text()).toBe('文章1')
  expect(wrapper.get('.reader-actions a').attributes('href')).toBe('/info/1')
  await wrapper.get('.reader-actions button').trigger('click')
  await wrapper.findAll('.page-actions .filter')[1].trigger('click')
  expect(wrapper.findAll('.info-record')).toHaveLength(1)
  await wrapper.get('input[type=search]').setValue('不存在')
  expect(wrapper.find('.reader-pane').exists()).toBe(false)
})
