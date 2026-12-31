// GROUP_D：注册用户目录展示（TC-UNIT-410 ~ 411，US-132 ~ 136）
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)

import AdminUsers from '@/admin/AdminUsers.vue'
import { formatDateTime } from '@/shared/format'

const { adminHttp } = mocked

beforeAll(() => {
  if (!global.ResizeObserver) {
    global.ResizeObserver = class {
      observe() {}
      unobserve() {}
      disconnect() {}
    }
  }
})

beforeEach(() => vi.clearAllMocks())
afterEach(() => { document.body.innerHTML = '' })

describe('注册用户目录展示', () => {
  it('TC-UNIT-410：formatDateTime 输出 YYYY-MM-DD HH:mm，空值为空字符串', () => {
    expect(formatDateTime(null)).toBe('')
    expect(formatDateTime('')).toBe('')
    expect(formatDateTime('2026-11-10T09:05:00+08:00')).toBe('2026-11-10 09:05')
  })

  it('TC-UNIT-411：身份/认证/实名/上次登录四列与空值文案', async () => {
    adminHttp.get.mockImplementation(async (url) => {
      if (url === '/admin/admins') return []
      if (url === '/admin/users') {
        return {
          results: [
            {
              id: 1, account_no: '1000000001', phone: '138****0001', nickname: '甲',
              status: 'ACTIVE', identity_label: '户主', certified_units: 2,
              real_names: ['张三', '李四'], login_count: 7, last_login_client: 'miniapp', last_login_method: 'wechat',
              created_at: '2026-09-01T10:00:00+08:00', last_active_at: '2026-11-10T11:06:00+08:00',
              last_login_at: '2026-11-10T09:05:00+08:00'
            },
            {
              id: 2, account_no: '1000000002', phone: null, nickname: '乙',
              status: 'ACTIVE', identity_label: '游客', certified_units: 0,
              real_names: [], last_login_at: null, login_count: 0
            }
          ]
        }
      }
      throw new Error(`未预期的 GET ${url}`)
    })

    // 分区同步：注册用户目录已迁为 /admin/users/registered 二级页，需传 section（原：同页内默认显示）
    const wrapper = mount(AdminUsers, { props: { section: 'registered' }, global: { plugins: [ElementPlus] }, attachTo: document.body })
    await flushPromises()
    const text = wrapper.text().replace(/\s+/g, ' ')

    expect(text).toContain('身份')
    expect(text).toContain('户主')
    expect(text).toContain('已认证（2 套）')
    expect(text).toContain('张三、李四')
    expect(text).toContain('2026-11-10 09:05')
    expect(text).toContain('游客')
    expect(text).toContain('未认证')
    expect(text).toContain('—')
    expect(text).toContain('暂无记录')
    expect(text).not.toContain('从未登录')
    expect(text).toContain('累计登录 7 次')
    expect(text).toContain('累计登录 0 次')
    expect(text).not.toMatch(/约\s*\d+\s*次|会话估算|次数可能不完整/)
    expect(text).toContain('小程序 · 微信')
    expect(text).toContain('2026-09-01 10:00')
    expect(text).toContain('2026-11-10 11:06')
    expect(adminHttp.get.mock.calls.at(-1)[1].params.status).toBe('ACTIVE')
    const select = wrapper.findComponent({ name: 'ElSelect' })
    select.vm.$emit('update:modelValue', 'CANCELLED')
    select.vm.$emit('change', 'CANCELLED')
    await flushPromises()
    expect(adminHttp.get.mock.calls.at(-1)[1].params).toMatchObject({ status: 'CANCELLED', page: 1 })
    wrapper.unmount()
  })
})
