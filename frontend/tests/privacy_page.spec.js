// REQ-FUNC-418、REQ-FUNC-419、REQ-NFUNC-093：Web 隐私保护入口、路由与只读内容。
import { describe, expect, it } from 'vitest'
import { createPinia } from 'pinia'
import { mount } from '@vue/test-utils'
import { PORTAL_USER_MENU } from '@/layout/menus'
import MePrivacy from '@/portal/me/MePrivacy.vue'
import { PRIVACY_SECTIONS, PRIVACY_VERSION } from '@/portal/me/privacyContent'
import { PRIVACY_SECTIONS as miniSections, PRIVACY_VERSION as miniVersion } from '../../miniprogram/utils/privacy.js'
import { errorText } from '@/shared/format'
import router from '@/router'

const SECTION_TITLES = [
  '一、账号与登录',
  '二、您主动提供的信息',
  '三、设备权限与第三方服务',
  '四、登录状态与本地存储',
  '五、查看、更正与注销',
  '六、隐私保护更新与反馈'
]

describe('隐私保护（REQ-FUNC-418、419）', () => {
  it('入口紧跟系统设置，指向 /me/privacy', () => {
    const labels = PORTAL_USER_MENU.map((i) => i.label)
    expect(PORTAL_USER_MENU.find((i) => i.key === 'me.privacy')).toMatchObject({ label: '隐私保护', to: '/me/privacy' })
    expect(labels.indexOf('隐私保护')).toBe(labels.indexOf('系统设置') + 1)
  })

  it('/me/privacy 为受保护路由（未标记 public）', () => {
    const record = router.resolve('/me/privacy').matched.at(-1)
    expect(record.path).toBe('/me/privacy')
    expect(record.meta.public).toBeUndefined()
  })

  it('版本号与 6 个小节与小程序一致', () => {
    expect(PRIVACY_VERSION).toBe('2027-01-02')
    expect(PRIVACY_SECTIONS.map((s) => s.title)).toEqual(SECTION_TITLES)
    for (const s of PRIVACY_SECTIONS) expect(s.text.length).toBeGreaterThan(0)
    expect(PRIVACY_SECTIONS[0].text).not.toContain('个人名义备案')
    expect(PRIVACY_SECTIONS[0].text).not.toContain('平台不代表业委会')
    expect(PRIVACY_SECTIONS[0].text).not.toContain('转载资料')
    expect(PRIVACY_SECTIONS[2].text).toContain('赛博宇宙')
    expect(PRIVACY_SECTIONS[2].text).not.toContain('AI 问答')
    expect(PRIVACY_SECTIONS[2].text).not.toContain('模型服务')
    expect(PRIVACY_SECTIONS[3].text).toContain('浏览器')
    expect(PRIVACY_SECTIONS[5].text).toContain('cyber_hongfengling@163.com')
  })

  it('三端正文共用同一版本、标题、业务说明及反馈路径，专有权限分开展示', () => {
    expect(PRIVACY_VERSION).toBe(miniVersion)
    expect(miniSections.map(s => s.title)).toEqual(SECTION_TITLES)
    for (const index of [0, 1, 4, 5]) expect(PRIVACY_SECTIONS[index]).toEqual(miniSections[index])
    for (const sections of [PRIVACY_SECTIONS, miniSections]) {
      const content = sections.map(s => s.text).join('')
      expect(content).not.toMatch(/隐私政策|隐私保护说明|指引|本说明/)
      for (const term of ['手写签字', '实名展示', '预检', 'Open-Meteo', '我的 → 隐私保护']) expect(content).toContain(term)
    }
    expect(miniSections[2].text).not.toMatch(/麦克风|赛博宇宙/)
    expect(PRIVACY_SECTIONS[2].text).not.toContain('相册写入权限')
    expect(errorText({ code: 'PRIVACY_CONSENT_REQUIRED', message: '旧提示' })).toBe('请先阅读并同意《隐私保护》')
  })

  it('页面只读展示标题、版本与 6 个小节', () => {
    const wrapper = mount(MePrivacy, { global: { plugins: [createPinia(), router] } })
    expect(wrapper.get('.personal-nav a.chosen').text()).toBe('系统设置')
    expect(wrapper.find('h1').text()).toBe('隐私保护')
    expect(wrapper.text()).toContain('2027-01-02')
    expect(wrapper.findAll('.privacy-title').map((n) => n.text())).toEqual(SECTION_TITLES)
    expect(wrapper.find('input').exists()).toBe(false)
    expect(wrapper.find('textarea').exists()).toBe(false)
    expect(wrapper.find('button').exists()).toBe(false)
  })
})
