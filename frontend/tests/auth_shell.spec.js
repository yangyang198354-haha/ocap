// ocap_brand_layout GROUP_D（MOD-131）：登录/注册/管理端登录品牌外壳 AuthShell 与三套配图（IFC-327）。
// 层级：integration（真实页面 + 真实风格 store + 真实 api.js，仅 mock HTTP 层）。TC-INT-861 起。
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { ElMessage } from 'element-plus'

const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)

import { mountPage } from './helpers.js'
import Login from '@/portal/Login.vue'
import Register from '@/portal/Register.vue'
import AdminLogin from '@/admin/AdminLogin.vue'
import NeonArt from '@/brand/art/NeonArt.vue'
import BentoArt from '@/brand/art/BentoArt.vue'
import TerminalArt from '@/brand/art/TerminalArt.vue'
import { artFor } from '@/brand/art'
import { THEMES } from '@/theme/generated/registry'
import { useThemeStore } from '@/theme/store'
import { useAdminThemeStore } from '@/theme/adminStore'
import { ADMIN_NAME_KEY } from '@/admin/adminSession'

const { http, adminHttp } = mocked
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8')
const flush = async () => { await flushPromises(); await new Promise((r) => setTimeout(r, 0)); await flushPromises() }
const artClass = (wrapper) => {
  const art = wrapper.get('.auth-art svg, .login-art')
  return art.classes().find(c => c.startsWith('login-art--')) || art.classes()[0] || 'bento-art'
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.restoreAllMocks()
  for (const c of [http, adminHttp]) for (const m of Object.values(c)) m.mockReset()
  localStorage.clear()
  document.body.innerHTML = ''
  document.documentElement.removeAttribute('data-theme')
})

describe('artFor 配图注册表（IFC-327）', () => {
  it('TC-INT-861 / AC-209-01：neon/bento/terminal 返回三个互不相同的组件', () => {
    expect(artFor('neon')).toBe(NeonArt)
    expect(artFor('bento')).toBe(BentoArt)
    expect(artFor('terminal')).toBe(TerminalArt)
    expect(new Set([artFor('neon'), artFor('bento'), artFor('terminal')]).size).toBe(3)
  })

  it('TC-INT-862 / AC-209-02：未知、缺失、非字符串的 key 回退 bento（与 DEFAULT_THEME 一致）', () => {
    for (const bad of ['retired-d', '', undefined, null, 42, {}]) expect(artFor(bad), String(bad)).toBe(BentoArt)
  })

  // IFC-327 契约"其他/缺失 → BentoArt"：原型链上的键名（__proto__、constructor、toString）不得被当成配图组件。
  // 现行实现 ARTS[themeKey] 会返回 Object.prototype / Object 函数（DEF-001，MINOR；经 AuthShell 取到的 key 已由 resolveKey 白名单过滤，当前不可达，但契约函数本身不满足）。
  it('TC-INT-874 / AC-209-02、IFC-327：原型链键名（__proto__、constructor、toString、hasOwnProperty）回退 bento', () => {
    for (const bad of ['__proto__', 'constructor', 'toString', 'hasOwnProperty']) expect(artFor(bad), bad).toBe(BentoArt)
  })
})

describe('三套风格各一版（AC-209-01、AC-209-02、AC-227-01）', () => {
  it('TC-INT-863 / AC-209-01：设备记忆分别为 neon/bento/terminal——/login 与 /register 共 6 个版本都含品牌名 h1 与 1 张配图，且 3 套配图结构互不相同', async () => {
    const seen = {}
    for (const key of ['neon', 'bento', 'terminal']) {
      for (const [name, page] of [['login', Login], ['register', Register]]) {
        document.body.innerHTML = ''
        localStorage.setItem('ocap_theme', key)
        const mounted = await mountPage(page)
        useThemeStore(mounted.pinia).initFromDevice()
        await flush()
        const w = mounted.wrapper
        expect(w.find('h1.auth-brand').text(), `${key}/${name}`).toBe('赛博红枫')
        expect(w.findAll('.auth-art svg, .login-art picture'), `${key}/${name}`).toHaveLength(1)
        expect(w.find('.auth-art, .login-art').attributes('aria-hidden')).toBe('true')
        expect(w.find('.auth-brand').classes()).toContain('brand-wordmark')
        expect(w.get('h1 svg').attributes('aria-label')).toBe('赛博红枫')
        if (name === 'login') expect(w.find('.auth-sub').exists()).toBe(false)
        else {
          expect(w.find('.auth-sub').text()).toBe('手机号注册')
          expect(w.find('.login-art--terminal').exists()).toBe(false)
        }
        ;(seen[key] ||= new Set()).add(artClass(w))
        seen[key].html = w.find('.auth-art, .login-art').html()
        w.unmount()
      }
    }
    expect(artClass).toBeTruthy()
    const htmls = ['neon', 'bento', 'terminal'].map((k) => seen[k].html)
    expect(new Set(htmls).size).toBe(3)
    expect([...seen.neon]).toEqual(['login-art--neon', 'neon-art']) // 登录页使用分层字标，注册页保留原配图。
    expect([...seen.terminal]).toEqual(['login-art--terminal', 'terminal-art'])
  })

  it('TC-INT-864 / AC-209-02：无风格记忆或记忆值不在注册表中——/login 显示 bento 版；页面没有 [role=radio] 与"界面风格"入口', async () => {
    for (const saved of [null, 'retired-d']) {
      document.body.innerHTML = ''
      localStorage.clear()
      if (saved) localStorage.setItem('ocap_theme', saved)
      const mounted = await mountPage(Login)
      useThemeStore(mounted.pinia).initFromDevice()
      await flush()
      expect(useThemeStore(mounted.pinia).current).toBe('bento')
      expect(mounted.wrapper.get('.login-art source').attributes('srcset')).toContain('bento.jpg')
      expect(mounted.wrapper.get('.landscape').attributes('src')).toContain('bento-portrait.jpg')
      expect(mounted.wrapper.find('[role=radio]').exists()).toBe(false)
      expect(mounted.wrapper.text()).not.toContain('界面风格')
      expect(mounted.wrapper.find('.theme-picker, [data-theme-key]').exists()).toBe(false)
      mounted.wrapper.unmount()
    }
  })

  it('TC-INT-865 / AC-227-01、AC-227-02：管理端登录页读 ocap_admin_theme，不读 ocap_theme；无管理端记忆为 bento；无风格入口', async () => {
    localStorage.setItem('ocap_theme', 'terminal')
    localStorage.setItem('ocap_admin_theme', 'neon')
    let m = await mountPage(AdminLogin)
    useThemeStore(m.pinia).initFromDevice()
    useAdminThemeStore(m.pinia).initFromDevice()
    await flush()
    expect(m.wrapper.find('.admin-login-shell').attributes('data-theme')).toBe('neon')
    expect(m.wrapper.get('.wordmark').attributes('alt')).toBe('赛博红枫 CYBER MAPLE')
    expect(m.wrapper.get('.wordmark').attributes('src')).toContain('neon-wordmark.png')
    expect(m.wrapper.find('#admin-login-heading').text()).toBe('管理后台登录')
    expect(m.wrapper.find('[role=radio]').exists()).toBe(false)
    m.wrapper.unmount()
    document.body.innerHTML = ''
    localStorage.removeItem('ocap_admin_theme')
    m = await mountPage(AdminLogin)
    useThemeStore(m.pinia).initFromDevice()
    useAdminThemeStore(m.pinia).initFromDevice()
    await flush()
    expect(m.wrapper.find('.admin-login-shell').attributes('data-theme')).toBe('bento') // 用户端记忆 terminal 不外溢
    expect(m.wrapper.get('.wordmark').attributes('alt')).toBe('赛博红枫 CYBER MAPLE')
    expect(m.wrapper.get('.wordmark').attributes('src')).toContain('bento-wordmark.png')
    expect(localStorage.getItem('ocap_theme')).toBe('terminal')
    m.wrapper.unmount()
  })

  it('TC-INT-866 / AC-209-01：三套风格的页面背景与 Web 注册表色板第 3 色一致', () => {
    const swatchBg = Object.fromEntries(THEMES.map((t) => [t.key, t.swatch[2]]))
    expect(swatchBg).toEqual({ neon: '#0B101C', bento: '#F3F4FA', terminal: '#0C0F0D' })
    const css = read('frontend/src/theme/generated/themes.css')
    for (const [key, bg] of Object.entries(swatchBg)) {
      const block = css.match(new RegExp(`html\\[data-theme="${key}"\\]\\s*\\{([^}]*)\\}`))
      expect(block, key).toBeTruthy()
      expect(block[1], key).toMatch(new RegExp(`--bg:\\s*${bg}`, 'i'))
    }
    // AuthShell 背景取 --bg（语义变量，不写死颜色）
    expect(read('frontend/src/shared/style.css')).toMatch(/\.auth-shell\s*\{[^}]*background:\s*var\(--bg\)/)
  })

  it('TC-INT-867 / ADR-029：三个配图组件、AuthShell 与 BrandMark 的 .vue 内无颜色字面量，配图 <svg> 不含文本节点（装饰字符走 CSS）', () => {
    for (const f of ['NeonArt', 'BentoArt', 'TerminalArt']) {
      const src = read(`frontend/src/brand/art/${f}.vue`)
      expect(src, f).not.toMatch(/#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/)
      expect(src.split('<script')[0], f).not.toMatch(/<text[\s>]/)
    }
    for (const f of ['AuthShell.vue', 'BrandMark.vue']) {
      expect(read(`frontend/src/brand/${f}`), f).not.toMatch(/#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/)
    }
  })

  it('TC-INT-868：三套登录页的分层品牌区各包含一枚枫叶', async () => {
    const orders = []
    for (const key of ['neon', 'bento', 'terminal']) {
      document.body.innerHTML = ''
      localStorage.setItem('ocap_theme', key)
      const m = await mountPage(Login)
      useThemeStore(m.pinia).initFromDevice()
      await flush()
      const shell = m.wrapper.find('.maple-login')
      orders.push([...shell.element.children].map((c) => c.className.split(' ')[0]))
      expect(shell.findAll('img.maple-image'), key).toHaveLength(1)
      const brandArea = '.login-art'
      expect(shell.find(`${brandArea} img.maple-image`).exists(), key).toBe(true)
      expect(shell.get('.wordmark').attributes('src')).toContain(key + '-wordmark.png')
      expect(shell.findAll('.maple-pulse')).toHaveLength(8)
      expect(m.wrapper.find('.login-panel h1').text(), key).toBe('赛博红枫')
      m.wrapper.unmount()
    }
    expect(orders).toEqual([['login-art', 'login-panel'], ['login-art', 'login-panel'], ['login-art', 'login-panel']])
  })
})

describe('表单字段与流程不变（AC-207-01、AC-207-02、AC-209-06、AC-227-03）', () => {
  it.each(['bento', 'neon', 'terminal'])('后台 %s 使用对应品牌素材，密码显隐不提交登录', async (key) => {
    const { wrapper, pinia } = await mountPage(AdminLogin)
    useAdminThemeStore(pinia)._apply(key)
    await flush()
    expect(wrapper.get('.landscape').attributes('src')).toContain(key + '-portrait.jpg')
    expect(wrapper.get('.wordmark').attributes('alt')).toBe('赛博红枫 CYBER MAPLE')
    expect(wrapper.get('.leaf img').attributes('src')).toContain(key + '-maple.png')
    expect(wrapper.find('.switcher').exists()).toBe(false)
    expect(wrapper.get('.portal-link').attributes('href')).toBe('/')
    const password = wrapper.get('#admin-login-password')
    await password.setValue('typed-password')
    await wrapper.get('.reveal').trigger('click')
    expect(password.attributes('type')).toBe('text')
    expect(password.element.value).toBe('typed-password')
    await wrapper.get('.reveal').trigger('click')
    expect(password.attributes('type')).toBe('password')
    expect(adminHttp.post).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('后台正在登录时禁止重复请求，失败后恢复可提交状态', async () => {
    let reject
    adminHttp.post.mockImplementation(() => new Promise((_, fail) => { reject = fail }))
    vi.spyOn(ElMessage, 'error').mockImplementation(() => {})
    const { wrapper } = await mountPage(AdminLogin)
    await wrapper.get('#admin-login-username').setValue('admin01')
    await wrapper.get('#admin-login-password').setValue('bad')
    const form = wrapper.get('#admin-password-login')
    await form.trigger('submit')
    expect(form.get('button[type="submit"]').element.disabled).toBe(true)
    await form.trigger('submit')
    expect(adminHttp.post).toHaveBeenCalledTimes(1)
    reject({ code: 'LOGIN_FAILED', message: '账号或密码错误' })
    await flush()
    expect(form.get('button[type="submit"]').element.disabled).toBe(false)
    wrapper.unmount()
  })

  it('TC-INT-869：/login 含验证码、密码登录和「用户注册」入口，无重复登录标题', async () => {
    const { wrapper } = await mountPage(Login)
    await flush()
    const tabs = wrapper.findAll('.el-tabs__item').map((t) => t.text())
    expect(tabs).toEqual(['验证码', '密码'])
    expect(wrapper.findAll('a').find((a) => a.text().includes('用户注册')).attributes('href')).toBe('/register')
    expect(wrapper.find('.auth-sub').exists()).toBe(false)
    expect(wrapper.text()).toContain('赛博红枫')
    expect(wrapper.text()).not.toContain('业主委员会')
  })

  it('TC-INT-870 / AC-207-02：/register 含品牌名，"注册并登录"按钮与"返回登录"链接仍存在', async () => {
    const { wrapper } = await mountPage(Register)
    expect(wrapper.text()).toContain('赛博红枫')
    expect(wrapper.findAll('button').some((b) => b.text().includes('注册并登录'))).toBe(true)
    expect(wrapper.findAll('a').find((a) => a.text() === '返回登录').attributes('href')).toBe('/login')
  })

  it('TC-INT-871 / AC-209-06：密码登录请求路径/方法/字段与改动前一致（POST /auth/login/password {identifier,password,remember_me}）', async () => {
    http.post.mockRejectedValue({ code: 'LOGIN_FAILED', message: '账号或密码错误' })
    vi.spyOn(ElMessage, 'error').mockImplementation(() => {})
    const { wrapper } = await mountPage(Login)
    wrapper.vm.form.identifier = 'alice'
    wrapper.vm.form.password = 'Ocap2026pass'
    wrapper.vm.agreed = true
    await wrapper.vm.loginPassword()
    await flush()
    expect(http.post).toHaveBeenCalledWith('/auth/login/password', { identifier: 'alice', password: 'Ocap2026pass', remember_me: false })
    expect(ElMessage.error).toHaveBeenCalledWith('账号或密码错误')
  })

  it('TC-INT-872 / AC-227-03：管理端登录错误密码——保持服务端错误提示，不保存令牌与账号名；提供记住我 15 天', async () => {
    adminHttp.post.mockRejectedValue({ code: 'LOGIN_FAILED', message: '账号或密码错误' })
    const error = vi.spyOn(ElMessage, 'error').mockImplementation(() => {})
    const { wrapper } = await mountPage(AdminLogin)
    expect(wrapper.find('input[name="remember_me"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('记住登录状态 15 天')
    await wrapper.get('#admin-login-username').setValue('admin01')
    await wrapper.get('#admin-login-password').setValue('bad')
    await wrapper.get('#admin-password-login').trigger('submit')
    await flush()
    expect(adminHttp.post).toHaveBeenCalledWith('/admin/auth/login', { username: 'admin01', password: 'bad', remember_me: false })
    expect(error).toHaveBeenCalledWith('账号或密码错误')
    expect(localStorage.getItem('ocap_admin_token')).toBeNull()
    expect(localStorage.getItem(ADMIN_NAME_KEY)).toBeNull()
  })

  it('TC-INT-873 / AC-226-01：管理端登录成功——保存令牌与账号名（admin.username），并按管理员账号偏好对账', async () => {
    adminHttp.post.mockResolvedValue({ token: 'atok', admin: { username: 'admin01' } })
    adminHttp.get.mockResolvedValue({ theme: 'terminal' })
    vi.spyOn(ElMessage, 'success').mockImplementation(() => {})
    const { wrapper, router } = await mountPage(AdminLogin)
    const form = wrapper.get('#admin-password-login')
    form.get('input[autocomplete="username"]').element.value = 'admin01'
    form.get('input[autocomplete="current-password"]').element.value = 'Ocap2026pass'
    await form.get('button[type="submit"]').trigger('click')
    await flush()
    expect(adminHttp.post).toHaveBeenCalledWith('/admin/auth/login', { username: 'admin01', password: 'Ocap2026pass', remember_me: false })
    expect(localStorage.getItem('ocap_admin_token')).toBe('atok')
    expect(localStorage.getItem(ADMIN_NAME_KEY)).toBe('admin01')
    expect(localStorage.getItem('ocap_admin_theme')).toBe('terminal')
    expect(localStorage.getItem('ocap_token')).toBeNull() // 用户端令牌不受影响（C-69）
    expect(router.currentRoute.value.path).toBe('/admin')
  })
})
