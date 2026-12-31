import { resolution, feed, participants } from './resolutionFixtures.js'
// 全部已注册页面 × 三套风格逐页走查；真实页面 + 真实 store/api/http，uni 为桩
// 视觉/真机行为见人工验证清单。溯源：AC-083-01/04、AC-087-03（自动化部分）、AC-074-01
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mountPage } from './helpers.js'
import { exportVisual } from './visual-export.js'
import { registeredPages } from './registeredPages'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const pagesJson = JSON.parse(fs.readFileSync(path.join(ROOT, 'pages.json'), 'utf8'))
const modules = import.meta.glob('../pages/**/*.vue')

const ME = { profile: { id: 1, nickname: '林小枫', phone: '138****0000' }, identities: { labels: ['产权业主'], committee: { position: 'CHAIR' }, units: [{ unit_id: 1, role: 'OWNER', role_label: '产权业主', specific_part: '3 栋 2 单元 1206 室', unit_type_label: '住宅', area_display: '98.6 m²' }] } }
const daily = Array.from({ length: 30 }, (_, i) => ({
  date: new Date(Date.UTC(2026, 10, 19 + i)).toISOString().slice(0, 10), balance: (300000 + 1000 * i + Math.sin(i * 1.6) * 2000).toFixed(2)
}))
afterEach(() => vi.unstubAllGlobals())

beforeEach(() => {
  uni.hideShareMenu = vi.fn()
  const deadline = new Date(Date.now() + 36000000).toISOString()
  uni.request.mockImplementation(({ url, data, success }) => {
    const p = url.replace(/^\/api\/v1/, '')
    if (p.startsWith('https://api.open-meteo.com/')) return success({ statusCode: 200, data: { current: { temperature_2m: 16, weather_code: 0 } } })
    if (p === '/ledger/accounts/summary') return success({ statusCode: 200, data: {
      as_of:'2026-12-18', total_balance: '328560.82', accounts: [
        { id: 11, name: '基本账户', month_income:'20000',month_expense:'12380.50', balance: '200000.00', recent_entries: [
          { id: 31, occurred_on: '2026-12-12', amount: '2380.50', summary: '照明维修', direction: 'EXPENSE' }] },
        { id: 12, name: '公共收益', month_income:'8640',month_expense:'0',balance: '98560.82', recent_entries: [
          { id: 33, occurred_on: '2026-12-15', amount: '8640.00', summary: '公共收益入账', direction: 'INCOME' }] },
        { id: 13, name: '备用金', month_income:'0',month_expense:'0',balance: '30000.00' }
      ],
      trend: { month_income: '28640.00', month_expense: '12380.50', daily }
    } })
    const report={ id:1,year:2026,period_type:'QUARTER',quarter:3,opening_balance:'230000',closing_balance:'238640',total_income:'8640',total_expense:'0' }
    if (p === '/ledger/reports') return success({statusCode:200,data:{results:[report],count:1}})
    if (p === '/ledger/reports/1') return success({statusCode:200,data:{...report,detail:[
      {direction:'INCOME',entry_type:'停车费',amount:'8640',occurred_on:'2026-09-18',summary:'公共停车位收入'}]}})
    if (p === '/polls/1') return success({statusCode:200,data:{id:1,title:'儿童活动区改造意见收集',status:'OPEN',kind:'SURVEY',deadline,can_respond:true,
      questions:[{id:1,title:'您希望优先改善哪一项设施？',qtype:'SINGLE',required:true,options:['安全地垫','休息座椅','夜间照明']},
      {id:2,title:'请为现有活动区打分',qtype:'SCORE',required:false}]}})
    if (p === '/polls') return success({ statusCode: 200, data: { pending_count:1, results: [
      { id: 1, title: '儿童活动区改造意见收集', status: 'OPEN', kind: 'SURVEY', can_respond: true,
        responded: false, question_count:2, deadline }
    ] } })
    const sample = { account_id: 11, account_name: '基本账户', created_at: '2026-12-17T15:20:00' }
    if (p === '/claims') {
      const claims = [
        { ...sample, id: 1, type: 'ADVANCE', reason: '冬季便民活动采购', expected_settle_on: '2026-12-25', amount: '1000.00', status: 'APPROVED' },
        { ...sample, id: 2, type: 'REIMBURSEMENT', reason: '单元门闭门器维修', amount: '368.00', status: 'PENDING' }
      ]
      return success({ statusCode: 200, data: { results: claims.filter(c => !data.type || c.type === data.type && c.status === data.status) } })
    }
    if (p === '/admin/ledger/historical-expenses/batches') return success({ statusCode: 200, data: { results: [
      { ...sample, id: 3, file_name: '公共区域维修支出.xlsx', imported_by_label: '陈委员',
        status: 'PENDING', total_amount: '2650.00', imported_rows: 12, skipped_rows: 2, failed_rows: 1 }
    ] } })
    if (p === '/admin/income/sheets') return success({ statusCode: 200, data: {
      summary: { amount: '8600.00', pending: 1, drafts: 0 },
      results: [{ ...sample, id: 1, title: '停车场收入', total_amount: '8600.00', source: 'IMPORT', status: 'EFFECTIVE' },
        { ...sample, id: 2, title: '快递柜租金', total_amount: '3800.00', status: 'PENDING' }]
    } })
    if (p === '/approval/tasks') return success({ statusCode: 200, data: { count: 2, results: [
      { ...sample, instance_id: 1, subject_title: '公共区域照明维修报销', subject_type: 'claim', claim_type: 'REIMBURSEMENT', step_name: '财务复核', step_order: 2, step_count: 3, submitter_label: '张委员', submitted_at: sample.created_at, amount: '1280.00' },
      { ...sample, instance_id: 2, subject_title: '绿化养护备用金申请', subject_type: 'claim', claim_type: 'ADVANCE', step_name: '初审', step_order: 1, step_count: 2, submitter_label: '陈委员', submitted_at: sample.created_at, amount: '2000.00' }
    ] } })
    if (p === '/info/posts' && data?.discovery) return success({ statusCode: 200, data: {
      categories: ['通知公告', '小区事务', '业委会动态', '财务公示', '政策法规', '社区生活'],
      tags: ['财务公开', '业主大会', '来往函件'], count: 4, next_cursor: null,
      results: [
        { id: 8, title: '关于物业服务合同草案的公示', placement: 'pin', publication: { pin_until: '2026-12-25' } },
        { id: 7, title: '小区年度工作报告', placement: 'feature', publication: { cover_url: '/static/login/bento-scene.jpg', author: '业委会' } },
        { id: 6, title: '地下车库照明改造施工通知', summary: '分区施工期间请留意车库入口的临时导行标识。', publication: { cover_thumbnail_url: '/static/login/neon-scene.jpg' } },
        { id: 5, title: '公共收益收支情况公示', summary: '收入与支出明细已完成核对。', is_read: true }
      ].map(item => ({ published_at: '2026-12-18T10:00:00+08:00', read_count: 326, like_count: 28, comment_count: 5, ...item }))
    } })
    if (p === '/info/posts/1') return success({ statusCode: 200, data: {
      title: '关于物业服务合同草案的公示', publication: { author: '业委会', category: '通知公告', location: '成都' },
      published_at: '2026-12-18T10:00:00+08:00', pages: [{ blocks: [
        { type: 'paragraph', inlines: [{ text: '各位业主，物业服务合同草案现向全体业主公示，欢迎提出意见。' }] },
        { type: 'paragraph', inlines: [{ text: '本次草案列明了公共区域保洁频次、设备巡查周期及费用公开安排。' }] }
      ] }]
    } })
    if (p === '/info/posts/1/read') return success({ statusCode: 200, data: { read_count: 326, like_count: 28, comment_count: 0 } })
    if (p === '/info/posts') return success({ statusCode: 200, data: { count: 3, results:
      ['【重要】地下车库照明改造施工通知', '小区冬季绿化养护工作安排', '2026 年 11 月公共收益收支情况公示'].map((title, i) => ({
        title, id: i + 1, published_at: '2026-12-11T12:04:00',
        publication: { author: '业委会', cover_thumbnail_url: '/static/login/' + ['bento', 'neon', 'terminal'][i] + '-scene.jpg' }
      })) } })
    if (p === '/me') return success({ statusCode: 200, data: {
      ...ME, identities: { ...ME.identities, summary: { code: 'CHAIR', label: '业委会主任' } }
    } })
    if (p === '/me/housing') return success({ statusCode: 200, data: { units: ME.identities.units, pending_review_count: 1 } })
    if (p === '/users/1/profile') return success({statusCode:200,data:{id:1,nickname:'林小枫',summary:{label:'产权业主'},is_self:true}})
    if (p === '/approval/instances/1') return success({statusCode:200,data:{instance_id:1,subject_title:'公区照明维修',revision:1,status:'PENDING',created_at:'2026-12-18T08:00:00',steps:[]}})
    if (p === '/me/profile') return success({ statusCode: 200, data: { ...ME.profile, can_show_real_name: true } })
    if (p === '/me/theme') return success({ statusCode: 200, data: { theme: null } })
    if (p === '/resolutions') return success({ statusCode: 200, data: {
      ...feed, results: feed.results.map(r => ({ ...r, can_handle: r.status === 'PENDING' }))
    } })
    if (p === '/resolutions/1') return success({ statusCode: 200, data: resolution })
    if (p === '/resolutions/1/participants') return success({ statusCode: 200, data: participants })
    if (/^\/(resolutions|polls)\/\d+$/.test(p)) return success({ statusCode: 200, data: { id: 1, title: '示例', status: 'OPEN', questions: [], options: [] } })
    return success({ statusCode: 200, data: { results: [], count: 0 } })
  })
})

describe('TC-E2E-202 小程序注册页面 × 三套风格逐页走查（AC-083-01/04 自动化部分）', () => {
  it.each(['bento', 'neon', 'terminal'])('历史支出共用收入路由，独立展示导入记录和入口 · %s', async key => {
    const page = 'pages/finance/index'
    vi.stubGlobal('getCurrentPages', () => [{ route: page }])
    uni.setStorageSync('ocap_theme', key)
    const { wrapper } = await mountPage((await modules['../pages/finance/index.vue']()).default, { query: { kind: 'history' } })
    expect(wrapper.find('.theme-root').classes()).toContain('theme-' + key)
    expect(wrapper.text()).toContain('选择文件导入')
    expect(wrapper.text()).toContain('公共区域维修支出.xlsx')
    expect(wrapper.text()).not.toContain('新增收入')
    exportVisual(page, key, wrapper.html(), 'history')
    wrapper.unmount()
  })

  const pages = registeredPages(pagesJson).map(p => p.path)
  it('pages.json 注册了含邀请页在内的 27 个页面', () => {
    expect(pages).toHaveLength(27)
    expect(pages).toContain('pages/invite/index')
  })

  it.each(pages)('%s 三主题的类名、CSS 变量、文本和内联颜色', async page => {
    const bad = []
    const texts = {}
    vi.stubGlobal('getCurrentPages', () => [{ route: page }])
    const mod = modules[`../${page}.vue`]
    expect(mod, page).toBeTruthy()
    const component = (await mod()).default
    for (const key of ['neon', 'bento', 'terminal']) {
      uni.setStorageSync('ocap_theme', key)
      const { wrapper } = await mountPage(component, { query: { id:'1', ...(page==='pages/account/index'?{tab:'security'}:{}) } })
      const root = wrapper.find('.theme-root')
      expect(wrapper.find('.portal-tabs').exists(), page).toBe(pagesJson.tabBar.list.some(tab => tab.pagePath === page))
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
      if (page === 'pages/me/index') {
        // 空签名使用主题专属提示，单独校验后再比较其余文案。
        const hint = clone.querySelector('.nameplate .bio-empty')
        expect(hint.textContent.replace(/\s+/g, '')).toBe(key === 'terminal' ? '>添加个性签名_' : '写一句个性签名吧')
        hint.remove()
      }
      texts[key] = clone.textContent.replace(/\s+/g, ' ').trim()
      wrapper.unmount()
    }
    expect(bad).toEqual([])
    expect(texts.bento.length).toBeGreaterThan(0)
    const sameText = new Set(Object.values(texts)).size === 1
    expect(sameText).toBe(page !== 'pages/login/index')
  })
})
