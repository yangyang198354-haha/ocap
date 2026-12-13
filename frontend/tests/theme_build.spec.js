// MOD-027：风格构建与对比度守护（REQ-NFUNC-005；AC-088-01、AC-080-03）
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { checkScopedCss, loadThemeFiles, run } from '../../scripts/themes/build.mjs'
import { THEMES as WEB_THEMES } from '../src/theme/generated/registry.js'
import { THEMES as MINI_THEMES } from '../../miniprogram/theme/generated/registry.js'
import { contrastRatio } from '../../scripts/themes/schema.mjs'
import { validateTheme } from '../../scripts/themes/schema.mjs'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const entries = loadThemeFiles(path.join(ROOT, 'themes'))

describe('风格生成物与源一致', () => {
  it('小程序发布主题的前景色满足共用色板的对比度阈值', () => {
    for (const { def } of entries) {
      const palette = { ...def.tokens, ...def.webTokens, ...def.mpTokens }
      for (const { fg, bg, min } of def.mpContrast ?? def.webContrast ?? def.contrast) {
        expect(contrastRatio(palette[fg] ?? fg, palette[bg] ?? bg), `${def.key} ${fg}`).toBeGreaterThanOrEqual(min)
      }
    }
  })
  it('拒绝未知的小程序覆盖令牌和不可读的色板', () => {
    const def = structuredClone(entries[0].def)
    def.mpTokens = { ...def.mpTokens, unknownColor: '#FFFFFF' }
    expect(validateTheme(def, `${def.key}.theme.json`).join('\n')).toContain('mpTokens.unknownColor')
    delete def.mpTokens.unknownColor
    def.mpTokens.text = def.mpTokens.surface
    expect(validateTheme(def, `${def.key}.theme.json`).join('\n')).toContain('mpContrast')
  })
  it('Web 与小程序的主题选择器和主色使用同一份有效配置', () => {
    for (const { def } of entries.filter(({ def }) => def.webTokens)) {
      expect(WEB_THEMES.find(({ key }) => key === def.key).swatch).toEqual(def.webSwatch)
      expect(MINI_THEMES.find(({ key }) => key === def.key).swatch).toEqual(def.webSwatch)
      expect(MINI_THEMES.find(({ key }) => key === def.key).tokens['--accent']).toBe(def.webTokens.accent ?? def.tokens.accent)
      for (const { fg, bg, min } of def.webContrast) {
        expect(contrastRatio(def.webTokens[fg] ?? def.tokens[fg] ?? fg, bg)).toBeGreaterThanOrEqual(min)
      }
    }
  })
  it('也检查容器查询中的主题作用域', () => {
    const prefixes = ['html[data-theme="bento"]']
    expect(checkScopedCss('@container home (max-width: 680px) { .card { padding: 16px } }', prefixes, 'test')).toHaveLength(1)
    expect(checkScopedCss('@container home (max-width: 680px) { html[data-theme="bento"] .card { padding: 16px } }', prefixes, 'test')).toEqual([])
  })
  it('themes/ 三份定义全部合规，且已提交的生成物与重新生成的内容一致', () => {
    const { outputs, errors, fatal } = run(path.join(ROOT, 'themes'))
    expect(fatal).toBeNull()
    expect(errors).toEqual([])
    for (const [rel, content] of Object.entries(outputs)) {
      // 生成物为 LF；Windows 检出（core.autocrlf=true）会把工作区文件转成 CRLF，比较前统一换行符
      const actual = fs.readFileSync(path.join(ROOT, rel), 'utf8').replace(/\r\n/g, '\n')
      expect(actual, rel).toBe(content)
    }
  })
})

// design_spec §5 表内数值（A 的渐变取最暗端 5.13）
const FLOOR = {
  neon: { '正文 / 玻璃卡片（最坏情况）': 12.92, '次要文字 / 玻璃卡片': 6.41, '强调文字 / 玻璃卡片': 6.04, '主按钮白字 / 渐变最暗端': 5.13 },
  bento: { '正文 / 白卡': 18.66, '次要文字 / 白卡': 5.95, '强调色 / 白卡': 6.29, 'Hero 白字 / 渐变亮端': 4.6 },
  terminal: { '正文 / 面板': 16.83, '次要文字 / 面板': 6.67, '荧光绿 / 面板': 15.96, '按钮黑字 / 荧光绿': 16.75 }
}

describe('对比度（AC-088-01）', () => {
  for (const { def } of entries) {
    it(`${def.key}：每个组合实测不低于声明阈值，且 ≥ 4.5`, () => {
      for (const c of def.contrast) {
        const ratio = contrastRatio(def.tokens[c.fg] || c.fg, c.bg)
        expect(ratio, c.label).toBeGreaterThanOrEqual(c.min)
        expect(c.min).toBeGreaterThanOrEqual(4.5)
      }
    })
    it(`${def.key}：design_spec §5 的 4 个组合不低于表内值（四舍五入到两位）`, () => {
      for (const [label, floor] of Object.entries(FLOOR[def.key])) {
        const c = def.contrast.find((x) => x.label === label)
        expect(c, label).toBeTruthy()
        const ratio = contrastRatio(def.tokens[c.fg] || c.fg, c.bg)
        expect(Math.round(ratio * 100) / 100, label).toBeGreaterThanOrEqual(floor)
      }
    })
  }
})
