// 全部已注册页面 × 三套风格逐页走查；真实页面 + 真实 store/api/http，uni 为桩
// 视觉/真机行为见人工验证清单。溯源：AC-083-01/04、AC-087-03（自动化部分）、AC-074-01
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mountPage } from './helpers.js'
import { exportVisual } from './visual-export.js'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const pagesJson = JSON.parse(fs.readFileSync(path.join(ROOT, 'pages.json'), 'utf8'))
const modules = import.meta.glob('../pages/**/*.vue')

const ME = { profile: { id: 1, nickname: '林小枫', phone: '138****0000' }, identities: { labels: ['产权业主'], committee: { position: 'CHAIR' }, units: [{ unit_id: 1, role: 'OWNER', role_label: '产权业主', specific_part: '3 栋 2 单元 1206 室', unit_type_label: '住宅', area_display: '98.6 m²' }] } }
const daily = Array.from({ length: 30 }, (_, i) => ({
  date: new Date(Date.UTC(2026, 10, 19 + i)).toISOString().slice(0, 10), balance: (300000 + 1000 * i + Math.sin(i * 1.6) * 2000).toFixed(2)
}))
afterEach(() => vi.unstubAllGlobals())

beforeEach(() => {
  const deadline = new Date(Date.now() + 36000000).toISOString()
  uni.request.mockImplementation(({ url, success }) => {
    const p = url.replace(/^\/api\/v1/, '')
    if (p.startsWith('https://api.open-meteo.com/')) return success({ statusCode: 200, data: { current: { temperature_2m: 16, weather_code: 0 } } })
    if (p === '/ledger/accounts/summary') return success({ statusCode: 200, data: {
      total_balance: '328560.82', accounts: [
        { id: 11, name: '基本账户', balance: '200000.00', recent_entries: [
          { id: 31, occurred_on: '2026-12-12', amount: '2380.50', summary: '照明维修', direction: 'EXPENSE' }] },
        { id: 12, name: '公共收益', balance: '98560.82', recent_entries: [
          { id: 33, occurred_on: '2026-12-15', amount: '8640.00', summary: '公共收益入账', direction: 'INCOME' }] },
        { id: 13, name: '备用金', balance: '30000.00' }
      ],
      trend: { month_income: '28640.00', month_expense: '12380.50', daily }
    } })
    if (p === '/polls') return success({ statusCode: 200, data: { results: [
      { id: 1, title: '儿童活动区改造意见收集', status: 'OPEN', kind: 'SURVEY', can_respond: true,
        responded: false, deadline }
    ] } })
    if (p === '/approval/tasks') return success({ statusCode: 200, data: { count: 3, results: [
      { instance_id: 1, subject_title: '公共区域照明维修报销' }, { instance_id: 2, subject_title: '绿化养护备用金申请' }
    ] } })
    if (p === '/info/posts') return success({ statusCode: 200, data: { count: 3, results:
      ['【重要】地下车库照明改造施工通知', '红枫岭冬季绿化养护工作安排', '2026 年 11 月公共收益收支情况公示'].map((title, i) => ({
        title, id: i + 1, published_at: '2026-12-11T12:04:00',
        publication: { author: '红枫岭业委会', cover_thumbnail_url: '/static/login/' + ['bento', 'neon', 'terminal'][i] + '-scene.jpg' }
      })) } })
    if (p === '/me') return success({ statusCode: 200, data: {
      ...ME, identities: { ...ME.identities, summary: { code: 'CHAIR', label: '业委会主任' } }
    } })
    if (p === '/me/housing') return success({ statusCode: 200, data: { units: ME.identities.units, pending_review_count: 1 } })
    if (p === '/me/profile') return success({ statusCode: 200, data: { ...ME.profile, can_show_real_name: true } })
    if (p === '/me/theme') return success({ statusCode: 200, data: { theme: null } })
    if (/^\/(resolutions|polls)\/\d+$/.test(p)) return success({ statusCode: 200, data: { id: 1, title: '示例', status: 'OPEN', questions: [], options: [] } })
    return success({ statusCode: 200, data: { results: [], count: 0 } })
  })
})

describe('TC-E2E-202 小程序注册页面 × 三套风格逐页走查（AC-083-01/04 自动化部分）', () => {
  it('pages.json 的注册页面都套 ThemeRoot：theme-<key> 类、CSS 变量、文本与风格无关、无内联颜色', async () => {
    const pages = pagesJson.pages.map((p) => p.path)
    expect(pages).toHaveLength(26)
    const bad = []
    const texts = {}
    for (const page of pages) {
      vi.stubGlobal('getCurrentPages', () => [{ route: page }])
      const mod = modules[`../${page}.vue`]
      expect(mod, page).toBeTruthy()
      const component = (await mod()).default
      texts[page] = {}
      for (const key of ['neon', 'bento', 'terminal']) {
        uni.setStorageSync('ocap_theme', key)
        const { wrapper } = await mountPage(component, { query: { id: '1' } })
        const root = wrapper.find('.theme-root')
        expect(wrapper.find('.portal-tabs').exists(), page).toBe(page !== 'pages/account/user' && !root.classes().includes('theme-root--auth'))
        if (!root.exists() || !root.classes().includes(`theme-${key}`)) bad.push(`${page} ${key}: 缺少 theme-${key}`)
        else if (!root.attributes('style')?.includes('--bg:')) bad.push(`${page} ${key}: 未注入 CSS 变量`)
        const html = wrapper.html()
        exportVisual(page, key, html)
        const inline = [...html.matchAll(/style="([^"]*)"/g)].map((m) => m[1]).filter((s) => /#[0-9a-fA-F]{3,8}\b|rgba?\(/.test(s) && !s.startsWith('--bg:'))
        // 风格选择器色块（系统设置页；旧版在“我的”页）是数据驱动的内联背景，豁免
        const nonSwatch = page.includes('/me/') || page.includes('/settings/') ? [] : inline
        if (nonSwatch.length) bad.push(`${page} ${key}: 内联颜色 ${nonSwatch.join('|')}`)
        const clone = wrapper.element.cloneNode(true)
        clone.querySelectorAll('.theme-option, .current-style').forEach((n) => n.remove())
        texts[page][key] = clone.textContent.replace(/\s+/g, ' ').trim()
        wrapper.unmount()
      }
    }
    expect(bad).toEqual([])
    expect(pages.filter((p) => new Set(Object.values(texts[p])).size !== 1)).toEqual(['pages/login/index'])
    expect(pages.filter((p) => texts[p].bento.length === 0)).toEqual([])
  })
})
