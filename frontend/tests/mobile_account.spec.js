import { afterEach, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage } from './helpers'
import MobileThemes from '@/portal/me/MobileThemes.vue'
import MobileSecurity from '@/portal/me/MobileSecurity.vue'
import { useThemeStore } from '@/theme/store'
import { meApi } from '@/shared/api'

vi.mock('@/shared/api', () => ({ meApi:{ profile:vi.fn(), setTheme:vi.fn() } }))
let wrapper
afterEach(()=>{
  wrapper?.unmount()
  vi.clearAllMocks()
  localStorage.clear()
})

it('预览三种主题，切换后可撤销，保存失败恢复原主题',async()=>{
  const page=await mountPage(MobileThemes)
  wrapper=page.wrapper
  const store=useThemeStore(page.pinia)
  const before=store.current
  expect(wrapper.findAll('.choice')).toHaveLength(3)
  const other=wrapper.get('.choice[aria-pressed=false]')
  await other.trigger('click')
  await flushPromises()
  expect(store.current).toBe(other.attributes('data-theme-key'))
  await wrapper.get('.el-button').trigger('click')
  await flushPromises()
  expect(store.current).toBe(before)
  meApi.setTheme.mockRejectedValueOnce(new Error('offline'))
  await other.trigger('click')
  await flushPromises()
  expect(store.current).toBe(before)
  expect(wrapper.text()).not.toContain('撤销切换')
})

it('账号加载失败可重试，绑定状态和注销入口按小程序顺序显示',async()=>{
  meApi.profile.mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce({
    phone:'13812340000', email:'', has_password:false
  })
  wrapper=(await mountPage(MobileSecurity)).wrapper
  expect(wrapper.findAll('a')).toHaveLength(0)
  await wrapper.get('[role=alert] button').trigger('click')
  await flushPromises()
  expect(wrapper.text()).toContain('138****0000')
  expect(wrapper.text()).toContain('未设置')
  expect(wrapper.text()).toContain('未填写')
  expect(wrapper.findAll('a').map(a=>a.attributes('href'))).toEqual([
    '/me/phone','/me/password','/me/email','/me/cancel'
  ])
})
