const PROFILES = {
  avatar: { edge: 512, small: 100 * 1024, quality: .8 },
  photo: { edge: 1600, small: 200 * 1024, quality: .82 }
}

export async function compressImage(file, { profile = 'photo', preserveOriginal = false } = {}) {
  if (preserveOriginal || !/\.(jpe?g|png)$/i.test(file.name || '')) return file
  const policy = PROFILES[profile]
  if (!policy) throw new Error('不支持的图片处理方式')
  let image
  let objectUrl
  try {
    if (typeof createImageBitmap === 'function') {
      image = await createImageBitmap(file, { imageOrientation: 'from-image' })
    } else {
      objectUrl = URL.createObjectURL(file)
      image = await new Promise((resolve, reject) => {
        const element = new Image()
        element.onload = () => resolve(element)
        element.onerror = () => reject(new Error('图片无法读取，请选择有效的 JPG 或 PNG 图片'))
        element.src = objectUrl
      })
    }
    const width = image.naturalWidth || image.width
    const height = image.naturalHeight || image.height
    if (!width || !height) throw new Error('图片尺寸不合法')
    const ratio = Math.min(1, policy.edge / Math.max(width, height))
    if (ratio === 1 && file.size <= policy.small) return file
    const canvas = document.createElement('canvas')
    canvas.width = Math.max(1, Math.round(width * ratio))
    canvas.height = Math.max(1, Math.round(height * ratio))
    const context = canvas.getContext('2d', { willReadFrequently: true })
    if (!context) throw new Error('当前浏览器无法处理图片')
    context.drawImage(image, 0, 0, canvas.width, canvas.height)
    // 透明图片继续使用 PNG，避免透明区域变黑或丢失。
    let transparent = false
    if (/\.png$/i.test(file.name)) {
      const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data
      for (let i = 3; i < pixels.length; i += 4) {
        if (pixels[i] !== 255) { transparent = true; break }
      }
    }
    const type = transparent ? 'image/png' : 'image/jpeg'
    const blob = await new Promise((resolve, reject) => {
      canvas.toBlob(value => value ? resolve(value) : reject(new Error('图片压缩失败，请重试')), type, policy.quality)
    })
    if (blob.size >= file.size) return file
    const outputType = blob.type || type
    if (!['image/jpeg', 'image/png'].includes(outputType)) return file
    const name = file.name.replace(/\.(jpe?g|png)$/i, outputType === 'image/png' ? '.png' : '.jpg')
    return new File([blob], name, { type: outputType, lastModified: file.lastModified })
  } catch (error) {
    if (error instanceof Error && /图片|浏览器/.test(error.message)) throw error
    throw new Error('图片处理失败，请重新选择图片，或对文字类素材勾选“保留原图”')
  } finally {
    image?.close?.()
    if (objectUrl) URL.revokeObjectURL(objectUrl)
  }
}
