import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { byText, mountPage, requests, respondWith } from './helpers'
import Account from '../pages/account/index.vue'
import Login from '../pages/login/index.vue'

const profile = { id: 1, maple_id: 'hf_test12', phone: '138****0000', has_password: false }
const click = async (page, text, selector = 'button') => {
  await byText(page, selector, text).trigger('click')
  await flushPromises()
}
const next = { maple_id: 'bear_2026', maple_edit_after: '2099-03-21T00:00:00Z' }
async function security(phone) {
  respondWith({
    'GET /me/profile': { ...profile, phone },
    'GET /me/maple-id': ({ maple_id }) => ({ available: maple_id !== 'taken_id' }),
    'POST /me/codes': {},
    'PUT /me/maple-id': next
  })
  const { wrapper } = await mountPage(Account, { query: { tab: 'security' } })
  await click(wrapper, '修改', '.maple-row .link')
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
  return wrapper
}
afterEach(() => vi.useRealTimers())

describe('红枫号', () => {
  it('密码登录拒绝内部编号，微信失败后可选择手机验证码登录', async () => {
    const { wrapper } = await mountPage(Login, { token: '' })
    wrapper.vm.privacyAgreed = true
    await click(wrapper, '密码登录')
    await wrapper.get('[placeholder="手机号或红枫号"]').setValue('1234567890')
    await wrapper.get('.login-submit').trigger('click')
    expect(requests()).toHaveLength(0)
    expect(uni.showToast).toHaveBeenCalledWith(expect.objectContaining({ title: '请输入手机号或红枫号' }))
    await wrapper.get('[aria-label="关闭"]').trigger('click')
    uni.login.mockImplementationOnce(({ fail }) => fail())
    await click(wrapper, '微信一键登录')
    uni.showModal.mock.calls.at(-1)[0].success({ confirm: true })
    await flushPromises()
    expect(wrapper.get('.login-sheet-title').text()).toContain('手机验证码登录')
    wrapper.unmount()
  })

  it('注册需要同意，成功后可直接设置密码，不显示内部编号', async () => {
    respondWith({
      'POST /auth/register': { token: 'fresh', user: { ...profile, account_no: '1234567890' } },
      'GET /me': { profile }, 'GET /me/theme': { theme: 'bento' }, 'PUT /me/password': {}
    })
    const { wrapper } = await mountPage(Login, { token: '' })
    await click(wrapper, '新用户注册')
    await wrapper.get('[placeholder="手机号"]').setValue('13800000000')
    await wrapper.get('[placeholder="验证码"]').setValue('012345')
    await click(wrapper, '注册并登录')
    await click(wrapper, '暂不同意')
    expect(requests()).toHaveLength(0)
    await click(wrapper, '注册并登录')
    await click(wrapper, '同意并注册')
    expect(wrapper.text()).toContain('hf_test12')
    expect(wrapper.text()).not.toContain('1234567890')
    expect(uni.reLaunch).not.toHaveBeenCalled()
    await click(wrapper, '设置登录密码')
    const fields = wrapper.findAll('input')
    expect(fields).toHaveLength(2)
    await fields[0].setValue('Maple2026')
    await click(wrapper, '保存密码')
    expect(wrapper.text()).toContain('不一致')
    expect(requests().some(r => r.path === '/me/password')).toBe(false)
    await fields[1].setValue('Maple2026')
    await click(wrapper, '保存密码')
    expect(requests().at(-1).data).toEqual({ password: 'Maple2026', password_confirm: 'Maple2026' })
    expect(uni.reLaunch).toHaveBeenCalledWith({ url: '/pages/index/index' })
    wrapper.unmount()
  })

  it('拒绝纯数字，合并快速输入查重，短信验证只发往本人手机，修改成功展示冷却期', async () => {
    const page = await security(profile.phone)
    const field = page.get('.editor input')
    await field.setValue('1234567890')
    await vi.advanceTimersByTimeAsync(600)
    expect(requests().filter(r => r.path === '/me/maple-id')).toHaveLength(0)
    await field.setValue('taken_id')
    await vi.advanceTimersByTimeAsync(500)
    expect(page.text()).toContain('不可用')
    await field.setValue('Bear_202')
    await field.setValue('Bear_2026')
    await vi.advanceTimersByTimeAsync(500)
    expect(requests().filter(r => r.path === '/me/maple-id')).toHaveLength(2)
    expect(requests().at(-1).data).toEqual({ maple_id: 'bear_2026' })
    await click(page, '获取验证码')
    expect(requests().at(-1).data).toEqual({ purpose: 'MAPLE_CHANGE' })
    await page.get('input[placeholder="短信验证码"]').setValue('012345')
    uni.showModal.mockImplementationOnce(({ success }) => success({ confirm: true }))
    await click(page, '确认修改')
    expect(requests().at(-1)).toMatchObject({ method: 'PUT', data: { maple_id: 'bear_2026', code: '012345' } })
    expect(page.text()).toContain('2099-03-21')
    expect(page.text()).not.toContain('hf_test12')
    expect(page.findAll('.maple-row .link')).toHaveLength(1)
    expect(uni.login).not.toHaveBeenCalled()
    page.unmount()
  })

  it('未绑手机时取消不取码，确认后使用微信验证', async () => {
    const page = await security(null)
    await page.get('.editor input').setValue('bear_2026')
    await vi.advanceTimersByTimeAsync(500)
    uni.showModal.mockImplementationOnce(({ success }) => success({ confirm: false }))
    await click(page, '确认修改')
    expect(uni.login).not.toHaveBeenCalled()
    uni.login.mockImplementationOnce(({ success }) => success({ code: 'proof' }))
    uni.showModal.mockImplementationOnce(({ success }) => success({ confirm: true }))
    await click(page, '确认修改')
    expect(requests().at(-1)).toMatchObject({ method: 'PUT', data: { maple_id: 'bear_2026', wx_code: 'proof' } })
    page.unmount()
  })
})
