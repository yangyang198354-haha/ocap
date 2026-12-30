// PHASE_09 E2E（替代口径）：逐页自动化走查——真实 App + 真实路由 + 全部页面组件，三套风格下 data-theme 正确、
// 业务内容（文本）与风格无关、无残留内联颜色；底部标签栏点击跳转；管理端 9 页固定 B。
// 视觉观感由人工清单覆盖（本机无浏览器）。溯源：AC-081-01/02/03（可自动化部分）、AC-082-01/03、AC-084-01、AC-074-01
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)

import App from '@/App.vue'
import router from '@/router'
import { useThemeStore } from '@/theme/store'

const { http, adminHttp } = mocked
const html = () => document.documentElement
vi.setConfig({ testTimeout: 120000 })

let accountTheme = null
const PORTAL = ['/register', '/login/wechat', '/login', '/', '/cyber', '/me', '/units', '/resolutions', '/resolutions/1', '/tasks', '/claims', '/income', '/polls', '/polls/1', '/reports']
const PORTAL_TITLES = { '/claims': '报销与备用金', '/income': '收入管理', '/resolutions': '公开决议', '/polls': '意见收集' }
const ADMIN = ['/admin/login', '/admin/home', '/admin/registry', '/admin/appeals', '/admin/memberships', '/admin/seats', '/admin/flows', '/admin/finance', '/admin/users', '/admin/audit']

beforeEach(() => {
  vi.clearAllMocks()
  HTMLDialogElement.prototype.showModal ??= function () { this.open = true }
  HTMLDialogElement.prototype.close ??= function () { this.open = false }
  localStorage.clear()
  sessionStorage.clear()
  document.body.innerHTML = ''
  accountTheme = null
  html().removeAttribute('data-theme')
  const respond = async (url) => {
    if (url === '/cyber/capabilities') return { enabled: true, eligible: true }
    if (url === '/me/theme') return { theme: accountTheme }
    if (url === '/me') return { profile: { id: 1, nickname: '张三', phone: '138****0000' }, identities: { is_guest: false, units: [{ id: 1 }], committee: { position: 'CHAIR' }, labels: ['户主', '主任'] } }
    if (url === '/me/profile') return { nickname: '张三' }
    if (/^\/(resolutions|polls)\/\d+$/.test(url)) return { id: 1, title: '示例', status: 'OPEN', questions: [], flows: [] }
    return { results: [], count: 0 }
  }
  http.get.mockImplementation(respond)
  adminHttp.get.mockImplementation(respond)
  http.put.mockImplementation(async (u, b) => ({ theme: b.theme }))
})

async function visit(wrapper, p) {
  await router.push(p)
  await flushPromises()
  await flushPromises()
  if (p === '/register') {
    expect(router.currentRoute.value.path).toBe('/login')
    expect(router.currentRoute.value.query.mode).toBe('register')
    expect(wrapper.get('dialog.login-fields').element.open).toBe(true)
  } else expect(router.currentRoute.value.path, `未能进入 ${p}`).toBe(p)
  if (p === '/cyber') expect(wrapper.findAll('.query-grid button')).toHaveLength(3)
  // 风格选择器与登录页左侧品牌文案随风格变化；只比较表单等业务文本
  const clone = wrapper.element.cloneNode(true)
  clone.querySelector('.phone-me .current-theme')?.remove()
  if (p === '/me') {
    const bio = clone.querySelector('.phone-me .bio')
    bio.querySelectorAll('[aria-hidden]').forEach(icon => icon.remove())
    expect(bio.textContent.trim()).toBe(accountTheme === 'terminal' ? '添加个性签名' : '写一句个性签名吧')
    bio.textContent = '个性签名'
  }
  clone.querySelectorAll('.theme-picker, .auth-art, .login-art, .login-content > header, .neon-login-intro, .aurora-login-intro, .terminal-login-intro').forEach((n) => n.remove())
  return clone.textContent.replace(/\s+/g, ' ').trim()
}
function mountApp() {
  const pinia = createPinia()
  setActivePinia(pinia)
  return mount(App, { global: { plugins: [pinia, router, ElementPlus] }, attachTo: document.body })
}
// 内联样式里不得出现颜色字面量（风格选择器色块是数据驱动的，豁免）
function inlineColors() {
  return [...document.querySelectorAll('[style]')]
    .filter((el) => !el.closest('.theme-swatch'))
    .map((el) => el.getAttribute('style'))
    .filter((s) => /#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(/.test(s))
}

describe('TC-E2E-104 用户端 15 页 × 三套风格逐页走查（AC-081-01/02/03 自动化部分）', () => {
  it('每页在 neon / bento / terminal 下 data-theme 正确、文本内容一致、无内联颜色', async () => {
    localStorage.setItem('ocap_token', 'tok')
    expect(PORTAL).toHaveLength(15)
    const wrapper = mountApp()
    const texts = {}
    const bad = []
    for (const key of ['neon', 'bento', 'terminal']) {
      accountTheme = key // 账号偏好与设备记忆一致（对账不改变风格）
      localStorage.setItem('ocap_theme', key)
      useThemeStore().resetSession()
      useThemeStore().initFromDevice()
      for (const p of PORTAL) {
        // 已登录访问 /login 等公开页同样可达
        texts[p] = texts[p] || {}
        texts[p][key] = await visit(wrapper, p)
        if (PORTAL_TITLES[p]) {
          const title = ['/resolutions','/polls','/income','/claims'].includes(p) ? '.phone-header strong' : 'h1.page-title'
          expect(wrapper.get(title).text()).toBe(PORTAL_TITLES[p])
        }
        if (html().getAttribute('data-theme') !== key) bad.push(`${key} ${p}: data-theme=${html().getAttribute('data-theme')}`)
        const colors = inlineColors()
        if (colors.length) bad.push(`${key} ${p}: 内联颜色 ${colors.join('|')}`)
      }
    }
    expect(bad).toEqual([])
    const empty = PORTAL.filter((p) => !texts[p].bento)
    expect(empty, '页面渲染为空').toEqual([])
    const diff = PORTAL.filter((p) => new Set(Object.values(texts[p])).size !== 1)
    expect(diff, `风格间文本不一致的页面`).toEqual([])
    wrapper.unmount()
  })
})

describe('TC-E2E-105 管理端页面风格入口与取色（AC-139-01、AC-142-01）', () => {
  it('普通用户记忆 terminal 时，10 个管理端页面使用管理端独立偏好，且有顶栏风格入口', async () => {
    localStorage.setItem('ocap_theme', 'terminal')
    localStorage.setItem('ocap_admin_token', 'adm')
    expect(ADMIN).toHaveLength(10)
    const wrapper = mountApp()
    const bad = []
    for (const p of ADMIN) {
      await visit(wrapper, p)
      if (html().getAttribute('data-theme') !== 'bento') bad.push(`${p}: ${html().getAttribute('data-theme')}`)
      if (document.querySelector('[role=radio], .theme-picker, .theme-option')) bad.push(`${p}: 出现用户端风格选择器`)
      const trigger = document.querySelector('.admin-theme-trigger')
      if (p === '/admin/login') {
        if (trigger) bad.push(`${p}: 登录页不应有风格入口`)
      } else if (!trigger) {
        bad.push(`${p}: 缺少管理端风格入口`)
      }
      const colors = inlineColors()
      if (colors.length) bad.push(`${p}: 内联颜色 ${colors.join('|')}`)
    }
    expect(bad).toEqual([])
    expect(localStorage.getItem('ocap_theme')).toBe('terminal')
    wrapper.unmount()
  })
})

describe('TC-E2E-106 底部标签栏点击进入各页（AC-084-01）', () => {
  it('点击 首页、信息公开、赛博宇宙、我的依次进入 /、/info、/cyber、/me，且当前项高亮唯一', async () => {
    localStorage.setItem('ocap_token', 'tok')
    const wrapper = mountApp()
    await visit(wrapper, '/info')
    const tabs = () => wrapper.findAll('.tabbar a')
    expect(tabs().map((a) => a.text())).toEqual(['首页', '信息公开', '赛博宇宙', '我的'])
    const expected = ['/', '/info', '/cyber', '/me']
    for (let i = 0; i < expected.length; i++) {
      await tabs()[i].trigger('click')
      await vi.waitFor(() => {
        expect(router.currentRoute.value.path).toBe(expected[i])
        expect(wrapper.findAll('.tabbar a.is-active').map((a) => a.text())).toEqual([tabs()[i].text()])
      }, { timeout: 5000 })
    }
    wrapper.unmount()
  })
})
