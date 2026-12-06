// 与微信公众号封面首图一致（2.35:1）
export const COVER_ASPECT = 2.35

export function isValidCrop(crop) {
  return crop && ['x', 'y', 'width', 'height'].every(key => typeof crop[key] === 'number' && Number.isFinite(crop[key]))
    && crop.x >= 0 && crop.y >= 0 && crop.width > 0 && crop.height > 0
    && crop.x + crop.width <= 1 + 1e-8 && crop.y + crop.height <= 1 + 1e-8
}

export function fitCrop(imageWidth, imageHeight) {
  const width = Math.min(1, COVER_ASPECT * imageHeight / imageWidth)
  const height = width * imageWidth / imageHeight / COVER_ASPECT
  return { x: (1 - width) / 2, y: (1 - height) / 2, width, height }
}

export function moveCrop(crop, dx, dy) {
  return { ...crop, x: Math.max(0, Math.min(1 - crop.width, crop.x + dx)), y: Math.max(0, Math.min(1 - crop.height, crop.y + dy)) }
}

export function resizeCrop(crop, corner, dx, dy, imageWidth, imageHeight) {
  const sx = corner.includes('e') ? 1 : -1
  const sy = corner.includes('s') ? 1 : -1
  const anchorX = sx === 1 ? crop.x : crop.x + crop.width
  const anchorY = sy === 1 ? crop.y : crop.y + crop.height
  const maxWidth = Math.min((sx === 1 ? 1 - anchorX : anchorX) * imageWidth,
    (sy === 1 ? 1 - anchorY : anchorY) * imageHeight * COVER_ASPECT)
  const changeX = dx * imageWidth
  const changeY = dy * imageHeight * COVER_ASPECT
  const change = Math.abs(changeX) > Math.abs(changeY) ? sx * changeX : sy * changeY
  const widthPx = Math.max(Math.min(32, maxWidth), Math.min(maxWidth, crop.width * imageWidth + change))
  const width = widthPx / imageWidth
  const height = widthPx / COVER_ASPECT / imageHeight
  return { x: sx === 1 ? anchorX : anchorX - width, y: sy === 1 ? anchorY : anchorY - height, width, height }
}

export function scaleCrop(crop, factor, imageWidth, imageHeight) {
  const fit = fitCrop(imageWidth, imageHeight)
  const width = Math.min(fit.width, Math.max(Math.min(32 / imageWidth, fit.width), crop.width * factor))
  const height = width * imageWidth / imageHeight / COVER_ASPECT
  return moveCrop({ x: crop.x + (crop.width - width) / 2, y: crop.y + (crop.height - height) / 2, width, height }, 0, 0)
}
