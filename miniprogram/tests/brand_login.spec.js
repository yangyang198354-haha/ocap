// ocap_brand_layout GROUP_D（MOD-131）：小程序品牌更名与登录页三版配图（MOD-129 / IFC-329，US-208、US-228）。
// 层级：integration（真实登录页 + 真实 store/api/http，uni.request 由带表的替身应答；样式文件做静态断言）。TC-UNIT-881 起。
// 限制：WXSS 在微信开发者工具/真机的实际渲染（渐变、多重阴影）jsdom 无法验证，见 e2e_test_report 人工验证清单。
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { mountPage, requests, respondWith } from './helpers.js'
import Login from '../pages/login/index.vue'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8')
import { registeredPages } from './registeredPages'
const pagesJson = JSON.parse(read('miniprogram/pages.json'))
const KEYS = ['neon', 'bento', 'terminal']

beforeEach(() => {
  respondWith({})
  uni.reLaunch.mockClear()
  uni.showToast.mockClear()
})

describe('登录页品牌区适配', () => {
  it('小屏模式只压缩操作区，不重置品牌区位置或枫叶尺寸', () => {
    const css = read('miniprogram/pages/login/login-aligned.css')
    expect(css).toMatch(/\.login-leaf\s*\{[^}]*width:\s*clamp\([^;]+vh/)
    expect(css).toMatch(/\.login-hero\s*\{[^}]*padding-top:\s*clamp\([^;]+vh/)
    const compact = css.split(/@media\s*\(max-height:\s*740px\)/)[1].split('@media')[0]
    expect(compact).toContain('.login-tabs')
    expect(compact).not.toMatch(/\.login-(hero|leaf|wordmark|heading)\b/)
  })
})

describe('pages.json 标题（US-208）', () => {
  it('TC-UNIT-881 首页标题与底部导航一致，全局默认标题保留品牌名', () => {
    expect(pagesJson.pages[0].path).toBe('pages/index/index')
    expect(pagesJson.pages[0].style.navigationBarTitleText).toBe('首页')
    expect(pagesJson.globalStyle.navigationBarTitleText).toBe('赛博红枫')
  })

  it('TC-UNIT-882 / AC-208-02：tabBar 文案与功能页标题同步', () => {
    expect(pagesJson.tabBar.list.map((t) => t.text)).toEqual(['首页', '信息公开', '财务公开', '我的'])
    const pages = registeredPages(pagesJson)
    const titleOf = (p) => pages.find((x) => x.path === p).style.navigationBarTitleText
    for (const tab of pagesJson.tabBar.list) expect(titleOf(tab.pagePath)).toBe(tab.text)
    expect(titleOf('pages/login/index')).toBe('登录')
    expect(titleOf('pages/resolutions/index')).toBe('议事记录')
    expect(titleOf('pages/polls/index')).toBe('意见收集')
    expect(titleOf('pages/polls/detail')).toBe('意见收集详情')
    expect(titleOf('pages/claims/index')).toBe('报销与备用金')
    expect(titleOf('pages/units/index')).toBe('我的房屋')
    expect(titleOf('pages/privacy/index')).toBe('隐私保护')
    expect(titleOf('pages/me/index')).toBe('我的')
    expect(titleOf('pages/invite/index')).toBe('邀请加入')
    expect(pages).toHaveLength(27)
    const branded = pages.filter((p) => p.style.navigationBarTitleText.includes('赛博红枫'))
    expect(branded).toEqual([])
  })

  it('TC-UNIT-883 / REQ-NFUNC-041、AC-223-02：小程序源码用户可见处无旧产品名"业主委员会 · 登录"/"业主委员会"标题，项目描述明确个人备案', () => {
    expect(JSON.stringify(pagesJson)).not.toMatch(/业主委员会/)
    expect(read('miniprogram/pages/login/index.vue')).not.toContain('业主委员会')
    const { description } = JSON.parse(read('miniprogram/manifest.json'))
    expect(description).toContain('个人备案')
    expect(description).not.toContain('业主委员会')
  })
})

describe('登录页品牌头与配图（US-208、US-228）', () => {
  it('TC-UNIT-884：三种风格保留品牌头和登录主按钮，去掉重复副标题', async () => {
    for (const key of KEYS) {
      uni.setStorageSync('ocap_theme', key)
      const { wrapper } = await mountPage(Login, { token: '' })
      expect(wrapper.find('.auth-brand-name').text(), key).toBe('赛博红枫')
      expect(wrapper.find('.auth-brand-sub').exists(), key).toBe(false)
      expect(wrapper.text(), key).not.toContain('业主委员会')
      expect(wrapper.find('.login-leaf').exists(), key).toBe(true)
      wrapper.unmount()
    }
  })

  it('TC-UNIT-885 / AC-228-01：三种风格各渲染在对应 theme-<key> 根容器下，配图使用与 Web 同源的场景、枫叶和字标', async () => {
    for (const key of KEYS) {
      uni.setStorageSync('ocap_theme', key)
      const { wrapper } = await mountPage(Login, { token: '' })
      const root = wrapper.find('.theme-root')
      expect(root.classes(), key).toContain(`theme-${key}`)
      expect(root.find('.auth-art').exists(), key).toBe(false)
      const art = root.find('.login-brand-art')
      expect(art.exists(), key).toBe(true)
      expect(art.attributes('aria-hidden')).toBe('true')
      expect(art.get('.login-leaf .maple-image').attributes('src')).toBe(`/static/login/${key}-maple.png`)
      expect(art.findAll('.maple-pulse')).toHaveLength(8)
      expect(wrapper.find('.login-cursor').exists()).toBe(key === 'terminal')
      expect(wrapper.find('.login-land').exists()).toBe(key !== 'terminal')
      const rain = wrapper.findAll('.login-binary-column')
      expect(rain.length).toBe(key === 'terminal' ? 24 : 0)
      if (key === 'terminal') {
        expect(wrapper.get('.login-cursor').text()).toBe('_')
        expect(rain.every(c => /^[01]+$/.test(c.text()))).toBe(true)
        expect(new Set(rain.map(c => c.element.style.animationDuration)).size).toBeGreaterThan(1)
        expect(read('miniprogram/theme/components.css')).toMatch(/\.login-cursor,[^{]*\{\s*animation: terminal-cursor 1s steps/)
      }
      expect(art.find('.login-wordmark').attributes('src')).toBe(`/static/login/${key}-wordmark.png`)
      expect(wrapper.find('.login-scene').attributes('src')).toBe(`/static/login/${key}-portrait.jpg`)
      expect(wrapper.find('.login-title').text()).toBe(key === 'terminal' ? '欢迎接入' : '欢迎回家')
      wrapper.unmount()
    }
  })

  it('TC-UNIT-886 / AC-228-02：无风格记忆（或记忆已下线）显示 bento 版；登录页没有风格入口', async () => {
    let { wrapper } = await mountPage(Login, { token: '' })
    expect(wrapper.find('.theme-root').classes()).toContain('theme-bento')
    expect(wrapper.find('.theme-option').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('界面风格')
    wrapper.unmount()
    uni.setStorageSync('ocap_theme', 'retired-d')
    ;({ wrapper } = await mountPage(Login, { token: '' }))
    expect(wrapper.find('.theme-root').classes()).toContain('theme-bento')
    expect(wrapper.find('[data-theme-key]').exists()).toBe(false)
  })

  it('TC-UNIT-887 / AC-228-01：登录页模板与样式无颜色字面量（颜色全取 CSS 变量）、无内联颜色、无远程字体/资源', () => {
    const src = read('miniprogram/pages/login/index.vue')
    expect(src).not.toMatch(/#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/)
    expect(src).not.toMatch(/style="[^"]*(color|background|border-color|box-shadow)/i)
    expect(src).not.toMatch(/@font-face|url\(|https?:\/\//)
  })

  it('TC-UNIT-888 / AC-208-01、AC-228-03：验证码登录、密码登录、微信一键登录三个入口仍在', async () => {
    const { wrapper } = await mountPage(Login, { token: '' })
    const buttons = wrapper.findAll('button')
    expect(buttons[0].text()).toBe('微信一键登录')
    expect(wrapper.find('input').exists()).toBe(false)
    await wrapper.get('#login-tab-code').trigger('click')
    expect(wrapper.get('.login-sheet-title').text()).toContain('手机验证码登录')
    expect(wrapper.get('.login-submit').text()).toBe('登录')
    await wrapper.get('.login-footer .link').trigger('click')
    expect(wrapper.find('input[placeholder="手机号或红枫号"]').exists()).toBe(true)
    expect(wrapper.find('input[placeholder="密码"]').exists()).toBe(true)
  })

  it('数字键盘保留前导零，密码默认隐藏，提交期间不重复登录', async () => {
    const { wrapper } = await mountPage(Login, { token: '' })
    await wrapper.get('#login-tab-code').trigger('click')
    const [phone, code] = wrapper.findAll('input')
    expect(phone.attributes('type')).toBe('number')
    expect(code.attributes('type')).toBe('number')
    await code.setValue('012345')
    expect(wrapper.vm.code).toBe('012345')
    await wrapper.get('.login-footer .link').trigger('click')
    expect(wrapper.get('button[aria-label="显示密码"]').attributes('aria-pressed')).toBe('false')
    const hiddenIcon = wrapper.get('.login-eye').attributes('style')
    await wrapper.get('.login-field .login-action').trigger('click')
    expect(wrapper.get('button[aria-label="隐藏密码"]').attributes('aria-pressed')).toBe('true')
    expect(wrapper.get('.login-eye').attributes('style')).not.toBe(hiddenIcon)
    wrapper.vm.privacyAgreed = true
    respondWith({ 'POST /auth/login/password': { token: 'T' }, 'GET /me': { profile: {} }, 'GET /me/theme': { theme: null } })
    const pending = wrapper.vm.loginPassword()
    expect(wrapper.vm.formBusy).toBe(true)
    await wrapper.vm.loginPassword()
    await wrapper.vm.loginWechat()
    await pending
    expect(requests().filter(r => r.path.startsWith('/auth/'))).toHaveLength(1)
    expect(wrapper.vm.formBusy).toBe(false)
    wrapper.unmount()
  })

  it('TC-UNIT-889 / AC-208-03：登录页提供注册与找回密码', async () => {
    const { wrapper } = await mountPage(Login, { token: '' })
    expect(wrapper.text()).toContain('用户注册')
    await wrapper.get('#login-tab-password').trigger('click')
    expect(wrapper.text()).toContain('忘记密码')
  })

  it('TC-UNIT-890 / AC-228-03：登录请求路径与字段不变——验证码 POST /auth/login/code {phone,code,client}、密码 POST /auth/login/password {identifier,password,client}、微信 POST /auth/wechat/miniapp {code}', async () => {
    respondWith({
      'POST /auth/login/code': { token: 'T1', is_new: false },
      'POST /auth/login/password': { token: 'T2', is_new: false },
      'POST /auth/wechat/miniapp': { token: 'T3', is_new: false },
      'GET /me': { profile: { id: 1, nickname: 'u' }, identities: { labels: ['游客'] } },
      'GET /me/theme': { theme: null }
    })
    const { wrapper } = await mountPage(Login, { token: '' })
    wrapper.vm.phone = '13800000000'
    wrapper.vm.code = '123456'
    wrapper.vm.privacyAgreed = true
    await wrapper.vm.loginCode()
    wrapper.vm.identifier = 'alice'
    wrapper.vm.password = 'Ocap2026pass'
    wrapper.vm.privacyAgreed = true
    await wrapper.vm.loginPassword()
    uni.login = vi.fn(({ success }) => success({ code: 'WXCODE' }))
    wrapper.vm.privacyAgreed = true
    wrapper.vm.loginWechat()
    await flushPromises()
    const posts = requests().filter((r) => r.method === 'POST')
    expect(posts.find((r) => r.path === '/auth/login/code').data).toEqual({ phone: '13800000000', code: '123456', client: 'miniapp', remember_me: false, privacy_agreed: true, privacy_version: '2026-12-02' })
    expect(posts.find((r) => r.path === '/auth/login/password').data).toEqual({ identifier: 'alice', password: 'Ocap2026pass', client: 'miniapp', remember_me: false, privacy_agreed: true, privacy_version: '2026-12-02' })
    expect(posts.find((r) => r.path === '/auth/wechat/miniapp').data).toEqual({ code: 'WXCODE', client: 'miniapp', remember_me: false, privacy_agreed: true, privacy_version: '2026-12-02' })
    expect(uni.reLaunch).toHaveBeenCalledWith({ url: '/pages/index/index' })
  })

  it('TC-UNIT-891 / AC-228-03：登录失败（密码错误）显示服务端文案，不进入首页', async () => {
    uni.request.mockImplementation(({ url, success }) => {
      if (url.endsWith('/auth/login/password')) return success({ statusCode: 401, data: { code: 'LOGIN_FAILED', message: '账号或密码错误' } })
      return success({ statusCode: 404, data: { message: url } })
    })
    const { wrapper } = await mountPage(Login, { token: '' })
    wrapper.vm.identifier = 'alice'
    wrapper.vm.password = 'bad'
    wrapper.vm.privacyAgreed = true
    await wrapper.vm.loginPassword()
    await flushPromises()
    expect(uni.showToast).toHaveBeenCalledWith(expect.objectContaining({ title: '账号或密码错误' }))
    // 登录接口的 401 保留当前表单并显示错误，不重建登录页。
    expect(uni.reLaunch).not.toHaveBeenCalledWith(expect.objectContaining({ url: '/pages/login/index' }))
    expect(uni.reLaunch).not.toHaveBeenCalledWith({ url: '/pages/index/index' })
    expect(uni.reLaunch).not.toHaveBeenCalledWith({ url: '/pages/profile-setup/index' })
  })
})

describe('三版 CSS 配图（themes/*.mp.css 与生成的 themes.scss）', () => {
  const SCSS = read('miniprogram/theme/generated/themes.scss')

  it('TC-UNIT-892 / AC-228-01：每套风格的 .mp.css 都定义 .auth-art 与 .art-a~.art-d，选择器均以 .theme-<key> 开头，并已进入生成物 themes.scss', () => {
    for (const key of KEYS) {
      const css = read(`themes/${key}.mp.css`)
      for (const part of ['.auth-art', '.auth-art .art-a', '.auth-art .art-b', '.auth-art .art-c', '.auth-art .art-d']) {
        expect(css, `${key} ${part}`).toContain(`.theme-${key} ${part}`)
        expect(SCSS, `scss ${key} ${part}`).toContain(`.theme-${key} ${part}`)
      }
      const selectors = css.replace(/\/\*[\s\S]*?\*\//g, '').split('}').map((r) => r.split('{')[0].trim()).filter((s) => s.includes('.auth-art'))
      for (const s of selectors) expect(s.startsWith(`.theme-${key}`), s).toBe(true)
    }
  })

  it('TC-UNIT-893 / ADR-032、AC-228-01：配图只用 CSS（渐变/边框/阴影/定位）——不用 backdrop-filter、SVG/url() 背景、循环动画与远程资源', () => {
    for (const key of KEYS) {
      const rules = read(`themes/${key}.mp.css`).replace(/\/\*[\s\S]*?\*\//g, '').split('}').filter((r) => r.includes('.auth-art'))
      expect(rules.length, key).toBeGreaterThanOrEqual(5)
      for (const r of rules) {
        expect(r, key).not.toMatch(/backdrop-filter/)
        expect(r, key).not.toMatch(/url\(/)
        expect(r, key).not.toMatch(/animation|@keyframes/)
        expect(r, key).not.toMatch(/https?:\/\//)
      }
    }
  })

  it('TC-UNIT-894 / AC-209-05(1)（小程序侧）：三版各含至少 1 类科技视觉元素——neon 网格+发光描边、bento 光晕/点阵、terminal 扫描线+发光边框+等宽字形', () => {
    const css = (key) => read(`themes/${key}.mp.css`)
    expect(css('neon')).toMatch(/linear-gradient\(var\(--accent\) 1px/) // 网格线条
    expect(css('neon')).toMatch(/box-shadow:\s*0 0 \d+rpx var\(--accent-2\)/) // 发光描边
    expect(css('bento')).toMatch(/radial-gradient\(/) // 点阵/光晕
    expect(css('terminal')).toMatch(/repeating-linear-gradient\(/) // 扫描线
    expect(css('terminal')).toMatch(/font-family:\s*var\(--mono\)/) // 等宽字形装饰
    expect(css('terminal')).toMatch(/box-shadow:/)
  })

  it('TC-UNIT-895 / AC-228-01：三版配图互不相同（构图不同）', () => {
    const art = (key) => read(`themes/${key}.mp.css`).split('\n').filter((l) => l.includes('.auth-art')).map((l) => l.replace(`.theme-${key}`, '')).join('\n')
    expect(new Set(KEYS.map(art)).size).toBe(3)
  })

  it('霓虹主题只为主按钮提供发光，次要、危险及禁用状态使用各自配色', () => {
    const neon = read('themes/neon.mp.css')
    const app = read('miniprogram/App.vue')
    expect(neon).toMatch(/\.theme-neon\s*\{[^}]*--mp-button-primary-shadow:/)
    expect(neon).not.toMatch(/\.theme-neon\s+\.btn\s*\{/)
    expect(app).toMatch(/\.btn--secondary, \.btn--danger, \.btn\[disabled\]\s*\{\s*box-shadow: none;/)
  })
})
