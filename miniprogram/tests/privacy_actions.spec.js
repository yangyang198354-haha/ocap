import { afterEach, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { byText, mountPage, respondWith } from './helpers'
import { cleanLocalCopies, temporaryPath } from '@/utils/localFiles'
import { copyText, showFailure } from '@/utils/permissions'
import { upload, setToken } from '@/utils/http'
import { PRIVACY_SECTIONS, PRIVACY_URL } from '@/utils/privacy'
import Invite from '@/pages/invite/index.vue'
import Auth from '@/pages/auth/index.vue'
import WorkFiles from '@/components/WorkFiles.vue'

afterEach(() => {
  vi.unstubAllGlobals()
  for (const key of ['setClipboardData', 'openSetting', 'chooseMessageFile', 'getImageInfo',
    'getFileSystemManager', 'hideShareMenu', 'saveImageToPhotosAlbum']) delete uni[key]
})

function fileSystem() {
  vi.stubGlobal('wx', { env: { USER_DATA_PATH: '/owned' } })
  const fs = {
    unlinkSync: vi.fn(), copyFile: vi.fn(({ success }) => success()),
    writeFile: vi.fn(({ success }) => success()), readdirSync: vi.fn()
  }
  uni.getFileSystemManager = () => fs
  return fs
}
const messages = () => uni.showToast.mock.calls.map(([options]) => options.title)

it('复制区分未声明、拒绝隐私授权、取消和普通失败', () => {
  uni.setClipboardData = vi.fn()
  copyText('测试')
  const { fail } = uni.setClipboardData.mock.calls[0][0]
  fail({ errno: '112' })
  fail({ errMsg: 'privacy permission is not authorized' })
  fail({ errMsg: 'fail cancel' })
  fail({ errMsg: 'fail' })
  expect(messages()).toEqual(['剪贴板相关的隐私保护配置未生效，请联系管理员', '请先在微信弹窗中同意隐私授权后再试', '复制失败，请重试'])
})

it('拒绝相册写入后，只在用户确认时进入设置', () => {
  uni.openSetting = vi.fn()
  showFailure({ errMsg: 'auth deny' }, 'save', '保存失败')
  const { success } = uni.showModal.mock.calls[0][0]
  success({ confirm: false })
  expect(uni.openSetting).not.toHaveBeenCalled()
  success({ confirm: true })
  expect(uni.openSetting).toHaveBeenCalledOnce()
})

it('选择微信文件失败不会回退拍照或误传，选中后上传并释放忙状态', async () => {
  const w = mount(WorkFiles, { props: { files: [], purpose: 'POLL' } })
  const pick = byText(w, 'button', '微信文件')
  await pick.trigger('click')
  expect(messages()[0]).toContain('不支持选择文件')
  expect(uni.chooseMedia).not.toHaveBeenCalled()
  uni.chooseMessageFile = vi.fn(({ fail }) => fail({ errno: 112 }))
  await pick.trigger('click')
  expect(messages()[1]).toContain('文件相关的隐私保护配置未生效')
  expect(uni.uploadFile).not.toHaveBeenCalled()
  uni.chooseMessageFile.mockImplementation(({ success }) => success({ tempFiles: [{ path: '/tmp/doc.docx' }] }))
  uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: '{"id":7}' }))
  await pick.trigger('click')
  await flushPromises()
  expect(w.emitted('add')[0][0]).toMatchObject({ id: 7, tempPath: '/tmp/doc.docx' })
  expect(w.emitted('busy')).toEqual([[true], [false]])
  w.unmount()
})

it('附件只选择图片，未声明或文件过大时不上传', async () => {
  const w = mount(WorkFiles, { props: { files: [], purpose: 'INVOICE' } })
  uni.chooseMedia.mockRejectedValueOnce({ errno: 112 })
    .mockResolvedValueOnce({ tempFiles: [{ tempFilePath: 'large.jpg', size: 10485761 }] })
  const button = byText(w, 'button', '拍照')
  await button.trigger('click')
  await button.trigger('click')
  await flushPromises()
  expect(uni.chooseMedia).toHaveBeenCalledWith(expect.objectContaining({ mediaType: ['image'], sourceType: ['camera', 'album'] }))
  expect(messages()).toEqual(['图片相关的隐私保护配置未生效，请联系管理员', '图片不能超过 10 MB'])
  expect(uni.uploadFile).not.toHaveBeenCalled()
  w.unmount()
})

it('头像上传失败只删除临时副本，保留微信原图并提示域名异常', async () => {
  const fs = fileSystem()
  uni.getImageInfo = ({ success }) => success({ type: 'jpeg' })
  uni.uploadFile.mockImplementation(({ fail }) => fail({ errMsg: 'uploadFile:fail url not in domain list' }))
  await expect(upload('wxfile://tmp/abc', 'AVATAR')).rejects.toThrow('上传域名未配置')
  const path = uni.uploadFile.mock.calls[0][0].filePath
  expect(path.endsWith('.jpg')).toBe(true)
  expect(fs.unlinkSync.mock.calls).toEqual([[path]])
})

it('文件系统不接受查询串时，改用本地路径读取和复制', async () => {
  const fs = fileSystem()
  uni.getImageInfo = ({ src, success, fail }) => src.includes('?') ? fail({}) : success({ type: 'png' })
  fs.copyFile.mockImplementation(({ srcPath, fail, success }) => srcPath.includes('?') ? fail({}) : success())
  uni.uploadFile.mockImplementation(({ success }) => success({ statusCode: 201, data: '{"id":5}' }))
  await expect(upload('/tmp/image?foo=1', 'AVATAR')).resolves.toEqual({ id: 5 })
  expect(fs.copyFile.mock.calls.at(-1)[0].srcPath).toBe('/tmp/image')
  expect(fs.unlinkSync).toHaveBeenCalledOnce()
})

it('复制副本期间切换账号不会继续上传', async () => {
  const fs = fileSystem()
  fs.copyFile.mockImplementation(({ success }) => { setToken('other'); success() })
  await expect(upload('/tmp/image', 'APPEAL_PROOF', 'png')).rejects.toThrow('登录状态已变化')
  expect(uni.uploadFile).not.toHaveBeenCalled()
  expect(fs.unlinkSync.mock.calls.at(-1)[0]).toBe(fs.copyFile.mock.calls[0][0].destPath)
})

it('冷启动清理限定文件名，换号时删除当前海报', () => {
  const fs = fileSystem()
  fs.readdirSync.mockReturnValue(['ocap-invite.png', 'ocap-avatar-123.jpg', 'ocap-img-77-1.jpg', 'user.png', 'ocap-invite-other.png'])
  cleanLocalCopies()
  const poster = temporaryPath('poster', 'png')
  setToken('other')
  expect(fs.unlinkSync.mock.calls).toEqual([['/owned/ocap-invite.png'], ['/owned/ocap-avatar-123.jpg'], [poster]])
})

it('保存海报失败区分隐私声明并清理，预览文件保留至离开页面', async () => {
  const fs = fileSystem()
  uni.hideShareMenu = vi.fn()
  uni.saveImageToPhotosAlbum = vi.fn(({ fail, complete }) => { fail({ errno: 112 }); complete() })
  respondWith({ 'POST /invitations': { token: 'abc', poster: 'data:image/jpeg;base64,abc' } })
  const { wrapper } = await mountPage(Invite)
  await byText(wrapper, 'button', '保存邀请海报').trigger('click')
  expect(messages()).toContain('相册写入相关的隐私保护配置未生效，请联系管理员')
  expect(fs.unlinkSync).toHaveBeenCalledWith(uni.saveImageToPhotosAlbum.mock.calls[0][0].filePath)
  await wrapper.get('.ticket image').trigger('click')
  const preview = uni.previewImage.mock.calls[0][0].urls[0]
  expect(fs.unlinkSync).not.toHaveBeenCalledWith(preview)
  wrapper.unmount()
  expect(fs.unlinkSync).toHaveBeenCalledWith(preview)
})

it('找回密码页支持未登录阅读用途，未发送验证码', async () => {
  const { wrapper } = await mountPage(Auth, { token: '', query: { mode: 'reset' } })
  await byText(wrapper, 'text', '阅读《隐私保护》').trigger('click')
  expect(uni.navigateTo).toHaveBeenCalledWith({ url: PRIVACY_URL })
  expect(uni.request).not.toHaveBeenCalled()
  const text = PRIVACY_SECTIONS.map(s => s.text).join('')
  for (const word of ['手写签字', '剪贴板', 'Open-Meteo', '预检', '忘记密码', '实名展示', '相册写入']) expect(text).toContain(word)
  wrapper.unmount()
})
