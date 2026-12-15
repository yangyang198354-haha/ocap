import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import TerminalLoginArt from '@/brand/art/TerminalLoginArt.vue'

let wrapper, media, change, hidden
beforeEach(() => {
  vi.useFakeTimers()
  hidden = false
  vi.spyOn(document, 'hidden', 'get').mockImplementation(() => hidden)
  media = { matches: false, addEventListener: vi.fn((name, listener) => { change = listener }), removeEventListener: vi.fn() }
  vi.stubGlobal('matchMedia', vi.fn(() => media))
  document.documentElement.removeAttribute('data-perf')
})
afterEach(() => { wrapper?.unmount(); vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals(); document.documentElement.removeAttribute('data-perf') })

it('品牌使用用户图片与字形 alpha 遮罩，可选电路高光延后加载', async () => {
  wrapper = mount(TerminalLoginArt)
  expect(wrapper.get('.terminal-wordmark').attributes('viewBox')).toBe('0 0 436 170')
  expect(wrapper.get('text').text()).toBe('CYBER MAPLE')
  expect(wrapper.get('title').text()).toBe('赛博红枫')
  const maskId = wrapper.get('mask').attributes('id')
  expect(wrapper.get('g[mask]').attributes('mask')).toBe(`url(#${maskId})`)
  expect(wrapper.get('.brand-mark').attributes('src')).toContain('neon-maple.png')
  const columns = wrapper.findAll('.terminal-matrix-column')
  expect(columns.length).toBeGreaterThan(0)
  for (const column of columns) expect(column.element.textContent).toMatch(/^[01](\n[01])+$/)
  expect(wrapper.find('.terminal-nebula').exists()).toBe(false)
  await vi.advanceTimersByTimeAsync(1600)
  expect(wrapper.find('.terminal-nebula').exists()).toBe(true)
})

it.each(['reduced', 'low'])('尊重 %s 模式，不请求额外电路高光', async mode => {
  if (mode === 'reduced') media.matches = true
  else document.documentElement.dataset.perf = 'low'
  wrapper = mount(TerminalLoginArt)
  await vi.advanceTimersByTimeAsync(5000)
  expect(wrapper.attributes('data-motion')).toBe('off')
  expect(wrapper.find('.terminal-nebula').exists()).toBe(false)
})

it('切出页面取消延后加载并暂停动效，恢复后可加载，卸载清理监听和计时器', async () => {
  wrapper = mount(TerminalLoginArt)
  hidden = true
  document.dispatchEvent(new Event('visibilitychange'))
  await vi.advanceTimersByTimeAsync(3000)
  expect(wrapper.attributes('data-motion')).toBe('off')
  expect(wrapper.find('.terminal-nebula').exists()).toBe(false)
  hidden = false
  document.dispatchEvent(new Event('visibilitychange'))
  await vi.advanceTimersByTimeAsync(1600)
  expect(wrapper.attributes('data-motion')).toBe('on')
  expect(wrapper.find('.terminal-nebula').exists()).toBe(true)
  media.matches = true; change()
  await wrapper.vm.$nextTick()
  expect(wrapper.attributes('data-motion')).toBe('off')
  wrapper.unmount(); wrapper = null
  expect(media.removeEventListener).toHaveBeenCalledWith('change', expect.any(Function))
  expect(vi.getTimerCount()).toBe(0)
})
