import { afterEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, nextTick } from 'vue'
import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { resetLifecycle, triggerPageHook } from './stubs/uni-app'
import ThemeRoot from '../components/ThemeRoot.vue'
import { MP_BOTTOM_TABS, navigatePortal } from '../utils/menu'
import { usePortalMotion } from '../utils/portalMotion'

const mounted = []
function page(index, ...children) {
  const path = MP_BOTTOM_TABS[index].path
  vi.stubGlobal('getCurrentPages', () => [path.slice(1), ...children].map(route => ({ route })))
  uni.setStorageSync('ocap_token', 'tok')
  const wrapper = mount(defineComponent({
    components: { ThemeRoot },
    setup: () => ({ motion: children.length ? null : usePortalMotion(path) }),
    template: '<ThemeRoot :motion="motion"><view class="marker" /></ThemeRoot>'
  }), { global: { plugins: [createPinia()] } })
  mounted.push(wrapper)
  return wrapper
}

afterEach(() => {
  mounted.splice(0).forEach(w => w.unmount())
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('主导航换页动效', () => {
  it.each([[0, 3], [3, 2], [2, 3], [3, 1], [0, 2], [2, 1], [0, 1], [1, 0], [1, 2], [2, 0]])('从 %i 切到 %i 时正文按方向移动，底栏独立滑动', async (from, to) => {
    vi.useFakeTimers()
    const source = page(from)
    await triggerPageHook('show')
    expect(source.get('.portal-content').classes()).toEqual(['portal-content'])
    await source.findAll('.portal-tab')[to].trigger('click')
    expect(uni.switchTab).toHaveBeenCalledWith({ url: MP_BOTTOM_TABS[to].path })
    expect(source.get('.portal-content').classes()).toContain(to > from ? 'portal-leave-left' : 'portal-leave-right')
    await triggerPageHook('hide')
    resetLifecycle()
    const target = page(to)
    await triggerPageHook('show')
    const content = target.get('.portal-content')
    expect(content.classes()).toContain(to > from ? 'portal-enter-right' : 'portal-enter-left')
    expect(content.find('.portal-tabs').exists()).toBe(false)
    const indicator = target.get('.portal-indicator')
    expect(indicator.classes()).toContain('is-moving')
    expect(indicator.element.style.getPropertyValue('--tab-from')).toBe(from * 100 + '%')
    expect(indicator.element.style.transform).toBe('translateX(' + to * 100 + '%)')
    await vi.advanceTimersByTimeAsync(400)
    expect(indicator.classes()).not.toContain('is-moving')
    await target.get('.is-active').trigger('click')
    expect(content.classes()).toEqual(['portal-content'])
  })

  it('从一级页推入详情并原路返回，不重建内容或误播切栏动画', async () => {
    const source = page(1)
    await triggerPageHook('show')
    const marker = source.get('.marker').element
    navigatePortal('/pages/info/detail?id=9')
    await nextTick()
    expect(uni.navigateTo).toHaveBeenCalledWith({ url: '/pages/info/detail?id=9' })
    expect(source.find('.portal-recede').exists()).toBe(true)
    await triggerPageHook('hide')
    const detail = page(1, 'pages/info/detail')
    expect(detail.find('.portal-push').exists()).toBe(true)
    expect(detail.find('.portal-tabs').exists()).toBe(false)
    expect(page(1, 'pages/info/detail', 'pages/account/user').find('.portal-push').exists()).toBe(false)
    await triggerPageHook('show')
    expect(source.get('.marker').element).toBe(marker)
    expect(source.find('.portal-restore').exists()).toBe(true)
    expect(source.find('.is-moving').exists()).toBe(false)
  })

  it('导航未完成时撤销离场样式，切换后台不触发返回动效', async () => {
    vi.useFakeTimers()
    const source = page(0)
    await triggerPageHook('show')
    navigatePortal('/pages/reports/index')
    await vi.advanceTimersByTimeAsync(400)
    expect(source.get('.portal-content').classes()).toEqual(['portal-content'])
    await triggerPageHook('hide')
    await triggerPageHook('show')
    expect(source.get('.portal-content').classes()).toEqual(['portal-content'])
  })
})
