// 管理后台界面一致性守护（与用户端共用面板变量；表格/表单/说明块走同一套结构类）。
// 层级：unit（读 CSS/Vue 源文件）。
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8').replace(/\r\n/g, '\n')

// 管理端一级页面（赛博三页沿用 .cyber-* 结构，登录/布局/菜单组件不在内）
const PAGES = [
  'AdminHome', 'AdminRegistry', 'AdminAppeals', 'AdminMemberships', 'AdminSeats', 'AdminFlows',
  'AdminFinance', 'AdminCategories', 'AdminAccounts', 'AdminUsers', 'AdminAudit',
  'AdminContentPosts', 'AdminContentEditor', 'AdminMedia', 'AdminStyleTemplates',
  'AdminAiServices', 'AdminPlatforms', 'AdminContentSettings'
]

describe('管理后台共享界面层', () => {
  it('admin.css 在 dashboard.css 之后加载（面板变量已就绪）', () => {
    const main = read('frontend/src/main.js')
    const admin = main.indexOf("'./admin/admin.css'")
    expect(admin).toBeGreaterThan(-1)
    expect(admin).toBeGreaterThan(main.indexOf("'./layout/dashboard.css'"))
  })

  it('内容列沿用用户端面板宽度变量，宽屏居中且两侧留出 gutter', () => {
    const css = read('frontend/src/admin/admin.css')
    const block = css.match(/html\[data-theme\] \.admin-shell \.layout-main > \.page \{([^}]*)\}/)
    expect(block).toBeTruthy()
    expect(block[1]).toMatch(/max-width:\s*var\(--panel-max\)/)
    expect(block[1]).toMatch(/margin-inline:\s*auto/)
    expect(block[1]).toMatch(/padding:[^;]*var\(--panel-gutter\)/)
    // 窄屏二级切换条与内容列同宽同边距
    expect(css).toMatch(/html\[data-theme\] \.admin-shell \.layout-main > \.sub-nav-bar \{[^}]*var\(--panel-gutter\)/)
  })

  it('管理端样式表不写颜色字面量（只用主题变量）', () => {
    expect(read('frontend/src/admin/admin.css')).not.toMatch(/#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/)
  })

  it('侧栏分组标题来自 SideNav 的 sections，抽屉与宽屏侧栏共用同一份分组', () => {
    const layout = read('frontend/src/admin/AdminLayout.vue')
    expect(layout.match(/:sections="ADMIN_SECTIONS"/g)).toHaveLength(2)
    const nav = read('frontend/src/layout/SideNav.vue')
    expect(nav).toContain('sectionLabel')
    expect(nav).toContain('class="side-section"')
  })

  it('窄屏二级切换条与用户端同款（管理端不再只靠抽屉）', () => {
    const layout = read('frontend/src/admin/AdminLayout.vue')
    expect(layout).toContain('<SubNavBar')
    expect(layout).toContain('business-page')
  })

  it('页面统一用 PageHead + 卡片；表格不再混用 size="small" 与 border；筛选区用 admin-filters', () => {
    const bad = []
    for (const name of PAGES) {
      const text = read(`frontend/src/admin/${name}.vue`)
      if (!text.includes('<PageHead')) bad.push(`${name}: 缺少 PageHead`)
      if (text.includes('<el-card')) bad.push(`${name}: 使用 el-card 而非 .card`)
      for (const tag of text.matchAll(/<el-table\b[^>]*>/g)) {
        if (/\bsize="small"|\bborder(?!-)/.test(tag[0])) bad.push(`${name}: ${tag[0].trim()}`)
      }
    }
    expect(bad).toEqual([])
  })

  it('说明性文字不再单独包一张卡片（改用 .page-note）', () => {
    for (const name of ['AdminAccounts', 'AdminFlows', 'AdminStyleTemplates', 'AdminFinance']) {
      expect(read(`frontend/src/admin/${name}.vue`), name).toContain('class="page-note"')
    }
  })

  it('弹窗表单带标签（label-position="top" + .admin-form）', () => {
    for (const name of ['AdminAccounts', 'AdminUsers', 'AdminRegistry', 'AdminSeats', 'AdminFlows', 'AdminStyleTemplates']) {
      const text = read(`frontend/src/admin/${name}.vue`)
      expect(text, name).toMatch(/<el-form label-position="top" class="admin-form"/)
    }
  })
})
