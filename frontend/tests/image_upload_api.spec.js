import { beforeEach, expect, it, vi } from 'vitest'
const mocked = await vi.hoisted(async () => {
  const { createHttpMock } = await import('./http.mock.js')
  return createHttpMock()
})
vi.mock('@/shared/http', () => mocked)
vi.mock('@/shared/imageCompression', () => ({ compressImage: vi.fn() }))
import { compressImage } from '@/shared/imageCompression'
import { admin, attachmentApi } from '@/shared/api'

beforeEach(() => { vi.clearAllMocks(); mocked.http.post.mockResolvedValue({ id: 1 }); mocked.adminHttp.post.mockResolvedValue({ id: 2 }) })

it('头像以优化后的文件上传，通用证明附件保持原始文件', async () => {
  const original = new File(['source'], 'source.png')
  const optimized = new File(['smaller'], 'source.jpg', { type: 'image/jpeg' })
  compressImage.mockResolvedValue(optimized)
  await attachmentApi.upload(original, 'AVATAR')
  expect(compressImage).toHaveBeenCalledWith(original, { profile: 'avatar' })
  expect(mocked.http.post.mock.calls[0][1].get('file').name).toBe('source.jpg')
  compressImage.mockClear()
  await attachmentApi.upload(original, 'APPEAL')
  expect(compressImage).not.toHaveBeenCalled()
  expect(mocked.http.post.mock.calls[1][1].get('file').name).toBe('source.png')
})

it('原始头像较大但压缩后小于限制可以上传；处理后仍超限则不发请求', async () => {
  const original = new File([new Uint8Array(6 * 1024 * 1024)], 'large.png')
  compressImage.mockResolvedValueOnce(new File(['optimized'], 'avatar.jpg'))
  await attachmentApi.upload(original, 'AVATAR')
  expect(mocked.http.post).toHaveBeenCalledTimes(1)
  compressImage.mockResolvedValueOnce(original)
  await expect(attachmentApi.upload(original, 'AVATAR')).rejects.toThrow('头像处理后仍超过 5 MB')
  expect(mocked.http.post).toHaveBeenCalledTimes(1)
})

it('素材保留原图选项传给预处理器；优化后上传保持 3 分钟时限', async () => {
  const original = new File(['source'], 'text.png')
  compressImage.mockResolvedValue(original)
  await admin.uploadMedia(original, '公告', { preserveOriginal: true })
  expect(compressImage).toHaveBeenCalledWith(original, { preserveOriginal: true })
  expect(mocked.adminHttp.post).toHaveBeenCalledWith('/admin/content/media', expect.any(FormData), expect.objectContaining({ timeout: 180000 }))
})
