import { afterEach, describe, expect, it, vi } from 'vitest'
import { compressImage } from '@/shared/imageCompression'

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals() })

function imaging({ width = 4000, height = 3000, size = 100000, alpha = 255 } = {}) {
  const image = { width, height, close: vi.fn() }
  vi.stubGlobal('createImageBitmap', vi.fn().mockResolvedValue(image))
  const context = { drawImage: vi.fn(), getImageData: vi.fn(() => ({ data: new Uint8ClampedArray([10, 20, 30, alpha]) })) }
  const canvas = { width: 0, height: 0, getContext: vi.fn(() => context),
    toBlob: vi.fn((done, type) => done(new Blob([new Uint8Array(size)], { type }))) }
  const original = document.createElement.bind(document)
  vi.spyOn(document, 'createElement').mockImplementation((name, ...args) => name === 'canvas' ? canvas : original(name, ...args))
  return { canvas, image, context }
}
const file = (name = 'photo.jpg', size = 1000000) => new File([new Uint8Array(size)], name, { type: name.endsWith('.png') ? 'image/png' : 'image/jpeg' })

describe('上传前图片优化', () => {
  it.each([['avatar', 512, 384, .8], ['photo', 1600, 1200, .82]])('%s 按最长边等比缩小且只上传更小的结果', async (profile, width, height, quality) => {
    const { canvas, image } = imaging()
    const original = file()
    const output = await compressImage(original, { profile })
    expect([canvas.width, canvas.height]).toEqual([width, height])
    expect(canvas.toBlob).toHaveBeenCalledWith(expect.any(Function), 'image/jpeg', quality)
    expect(output.size).toBeLessThan(original.size)
    expect(image.close).toHaveBeenCalled()
  })

  it('尺寸及体积已小的图片不重新编码，也不放大', async () => {
    const { canvas, image } = imaging({ width: 320, height: 200 })
    const original = file('small.jpg', 50000)
    expect(await compressImage(original, { profile: 'avatar' })).toBe(original)
    expect(canvas.toBlob).not.toHaveBeenCalled()
    expect(image.close).toHaveBeenCalled()
  })

  it('即使文件很小，像素超标也尝试缩小；若结果更大则原样保留', async () => {
    const { canvas } = imaging({ size: 100000 })
    const original = file('small.jpg', 1000)
    expect(await compressImage(original, { profile: 'avatar' })).toBe(original)
    expect(canvas.width).toBe(512)
  })

  it('保留原图和视频完全跳过解码、缩放与重新编码', async () => {
    imaging()
    const original = file()
    expect(await compressImage(original, { preserveOriginal: true })).toBe(original)
    const video = file('video.mp4')
    expect(await compressImage(video)).toBe(video)
    expect(createImageBitmap).not.toHaveBeenCalled()
  })

  it('透明 PNG 保留透明度，不转成 JPEG', async () => {
    const { canvas } = imaging({ alpha: 0 })
    const output = await compressImage(file('logo.png'))
    expect(output.type).toBe('image/png')
    expect(output.name).toBe('logo.png')
    expect(canvas.toBlob).toHaveBeenCalledWith(expect.any(Function), 'image/png', .82)
  })

  it('不透明 PNG 可以生成 JPEG，扩展名和类型随实际编码同步改变', async () => {
    imaging()
    const output = await compressImage(file('photo.png'))
    expect(output.type).toBe('image/jpeg')
    expect(output.name).toBe('photo.jpg')
  })

  it('解码失败给出中文提示，不继续上传损坏的优化结果', async () => {
    imaging()
    createImageBitmap.mockRejectedValue(new Error('decode failed'))
    await expect(compressImage(file())).rejects.toThrow('图片处理失败')
  })
})
