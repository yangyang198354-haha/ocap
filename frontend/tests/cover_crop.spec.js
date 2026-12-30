import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { createMemoryHistory, createRouter } from 'vue-router'
import InfoList from '@/portal/InfoList.vue'
import InfoDetail from '@/portal/InfoDetail.vue'
import { infoApi } from '@/shared/api'
import CoverCropper from '@/admin/editor/CoverCropper.vue'
import CoverImage from '@/shared/CoverImage.vue'
import { COVER_ASPECT, fitCrop, isValidCrop, moveCrop, resizeCrop, scaleCrop } from '@/shared/coverCrop'

vi.mock('@/shared/api', () => ({ infoApi: {
  detail: vi.fn(), list: vi.fn(),
  read: vi.fn().mockResolvedValue({ read_count: 1, like_count: 0, comment_count: 0, liked: false }),
  comments: vi.fn().mockResolvedValue({ count: 0, results: [] })
} }))

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); document.body.innerHTML = '' })

function assertCrop(crop, width, height) {
  expect(isValidCrop(crop)).toBeTruthy()
  expect(crop.width * width / (crop.height * height)).toBeCloseTo(COVER_ASPECT, 8)
}

describe('封面选区几何', () => {
  it.each([[1600, 1000], [3000, 1000], [1000, 3000], [10, 10]])('原图 %s×%s 初始化、移动及四角极限缩放始终保持比例和边界', (width, height) => {
    const crop = fitCrop(width, height)
    assertCrop(crop, width, height)
    expect(moveCrop(crop, -100, -100).x).toBe(0)
    expect(moveCrop(crop, 100, 100).y).toBeCloseTo(1 - crop.height)
    for (const corner of ['nw', 'ne', 'sw', 'se']) {
      for (const [dx, dy] of [[100, 100], [-100, -100], [100, -100], [-100, 100]]) {
        assertCrop(resizeCrop(crop, corner, dx, dy, width, height), width, height)
      }
    }
    for (const factor of [.01, .5, 2, 100]) assertCrop(scaleCrop(crop, factor, width, height), width, height)
  })

  it('非法或缺失选区使用旧封面兼容展示；有效选区按精确比例定位', () => {
    const wrapper = mount(CoverImage, { props: { src: '/original.jpg', crop: { x: .25, y: .1, width: .5, height: .5 } } })
    expect(wrapper.get('img').attributes('style')).toContain('width: 200%')
    expect(wrapper.get('img').attributes('style')).toContain('left: -50%')
    expect(wrapper.get('img').attributes('style')).toContain('top: -20%')
    wrapper.unmount()
    expect(isValidCrop({ x: 0, y: 0, width: 0, height: 1 })).toBeFalsy()
    expect(isValidCrop({ x: 0, y: 0, width: NaN, height: 1 })).toBeFalsy()
  })
})

it('裁剪框等待图片加载，支持拖动、四角缩放、键盘与确认；取消不提交选区', async () => {
  const wrapper = mount(CoverCropper, { global: { plugins: [ElementPlus] }, attachTo: document.body })
  wrapper.vm.open({ kind: 'image', mediaId: 'original', url: '/original.jpg' })
  await flushPromises()
  expect(document.querySelector('.crop-selection')).toBeNull()
  const image = document.querySelector('.crop-stage > img')
  Object.defineProperties(image, { naturalWidth: { value: 1600 }, naturalHeight: { value: 1600 } })
  image.dispatchEvent(new Event('load'))
  await flushPromises()
  const selection = document.querySelector('.crop-selection')
  const stage = document.querySelector('.crop-stage')
  vi.spyOn(stage, 'getBoundingClientRect').mockReturnValue({ left: 0, top: 0, width: 400, height: 400 })
  const pointer = (type, x, y) => new MouseEvent(type, { clientX: x, clientY: y, button: 0, bubbles: true })
  document.querySelector('.crop-handle-se').dispatchEvent(pointer('pointerdown', 400, 325))
  window.dispatchEvent(pointer('pointermove', 200, 325))
  window.dispatchEvent(pointer('pointerup', 200, 200))
  selection.dispatchEvent(pointer('pointerdown', 50, 100))
  window.dispatchEvent(pointer('pointermove', 90, 100))
  window.dispatchEvent(pointer('pointerup', 90, 100))
  selection.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }))
  await flushPromises()
  const buttons = () => [...document.querySelectorAll('button')]
  buttons().find(button => button.textContent.includes('使用此选区')).click()
  await flushPromises()
  const selected = wrapper.emitted('selected')[0][0]
  expect(selected.mediaId).toBe('original')
  assertCrop(selected.crop, 1600, 1600)
  expect(selected.crop.width).toBeCloseTo(.5)
  expect(selected.crop.x).toBeCloseTo(.1)
  wrapper.vm.open({ kind: 'image', mediaId: 'original', url: '/original.jpg' }, selected.crop)
  await flushPromises()
  buttons().find(button => button.textContent.includes('取消')).click()
  await flushPromises()
  expect(wrapper.emitted('selected')).toHaveLength(1)
  wrapper.unmount()
})

it('封面按保存的选区展示在列表，文章详情只保留作者等信息及正文图片', async () => {
  const crop = { x: .1, y: .2, width: .8, height: .5 }
  const publication = { author: '业委会', location: '成都', cover_url: '/cover.jpg', cover_crop: crop }
  infoApi.list.mockResolvedValue({ count: 1, results: [{ id: 1, title: '公告', publication }] })
  infoApi.detail.mockResolvedValue({ title: '公告', publication, pages: [
    { html: '<p>正文</p><img src="/body.jpg" alt="正文配图">' },
    { html: '<p>正文第二页</p>' }
  ] })
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/info/:id', component: { template: '<i />' } },
    { path: '/info', component: { template: '<p>信息公开列表</p>' } }
  ] })
  await router.push('/info/1')
  await router.isReady()
  const list = mount(InfoList, { global: { plugins: [router, ElementPlus] } })
  await flushPromises()
  expect(list.findComponent(CoverImage).props('crop')).toEqual(crop)
  expect(list.get('img').attributes('src')).toBe('/cover.jpg')
  list.unmount()
  infoApi.list.mockResolvedValue({ count: 1, results: [{ id: 1, title: '公告', publication: { ...publication, cover_thumbnail_url: '/thumbnail.jpg' } }] })
  const optimizedList = mount(InfoList, { global: { plugins: [router, ElementPlus] } })
  await flushPromises()
  expect(optimizedList.get('img').attributes('src')).toBe('/thumbnail.jpg')
  expect(optimizedList.find('img[src="/cover.jpg"]').exists()).toBe(false)
  expect(optimizedList.findComponent(CoverImage).props('crop')).toBeUndefined()
  optimizedList.unmount()
  await router.push('/info/1')
  const phone = mount(InfoDetail, { global: { plugins: [router, ElementPlus] } })
  await flushPromises()
  expect(phone.get('article h1').text()).toBe('公告')
  expect(phone.get('.article-heading .info-detail-meta').text()).toContain('业委会')
  expect(phone.get('.ask-about-post').attributes('href')).toBe('/cyber')
  expect(phone.find('textarea').exists()).toBe(false)
  expect(phone.get('.compose').text()).toContain('写留言')
  phone.unmount()
  await router.push('/info/1')
  vi.stubGlobal('matchMedia', () => ({ matches:true }))
  const detail = mount(InfoDetail, { global: { plugins: [router, ElementPlus] } })
  await flushPromises()
  expect(detail.find('img[src="/cover.jpg"]').exists()).toBe(false)
  expect(detail.get('img[src="/body.jpg"]').exists()).toBe(true)
  expect(detail.text()).toContain('作者：业委会')
  expect(detail.get('.page > .page-head h1').text()).toBe('公告')
  expect(detail.get('article + .pager-panel .pager-total').text()).toBe('共 2 页')
  await detail.get('.pager-panel .btn-next').trigger('click')
  expect(detail.get('.info-reading-body').text()).toBe('正文第二页')
  expect(detail.findAll('a.info-reading-back')).toHaveLength(1)
  await detail.get('a.info-reading-back').trigger('click')
  await flushPromises()
  expect(router.currentRoute.value.path).toBe('/info')
  detail.unmount()
})
