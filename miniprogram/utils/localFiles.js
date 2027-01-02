import { onCacheClear } from './sessionCache'

let sequence = 0
const owned = new Set()
const root = () => typeof wx !== 'undefined' && wx.env?.USER_DATA_PATH

export function temporaryPath(kind, ext) {
  if (!root() || !/^(upload|poster)$/.test(kind) || !/^(jpe?g|png|pdf|docx|xlsx)$/.test(ext)) {
    throw new Error('当前环境无法处理文件，请更新微信')
  }
  const path = root() + '/ocap-' + kind + '-' + Date.now() + '-' + (++sequence) + '.' + ext
  owned.add(path)
  return path
}

function unlink(path) {
  try { uni.getFileSystemManager().unlinkSync(path) } catch { /* 中断或占用的文件在下次启动时重试 */ }
}

export function releaseFile(path) {
  if (owned.delete(path)) unlink(path)
}

// 换号后异步写入可能才结束。写完再次检查归属，不允许旧文件继续预览或上传。
export function finishWrite(path) {
  if (owned.has(path)) return true
  unlink(path)
  return false
}

onCacheClear(() => {
  for (const path of owned) releaseFile(path)
})

// 仅在冷启动处理旧版头像、海报和异常退出留下的副本，不触碰用户选取的文件。
export function cleanLocalCopies() {
  if (!root()) return
  try {
    const fs = uni.getFileSystemManager()
    for (const name of fs.readdirSync(root())) {
      if (/^ocap-(?:(?:avatar-\d+|invite)\.(?:jpg|png)|(?:upload|poster)-\d+-\d+\.(?:jpe?g|png|pdf|docx|xlsx))$/.test(name)) {
        try { fs.unlinkSync(root() + '/' + name) } catch { /* 文件可能已被移除 */ }
      }
    }
  } catch { /* 不影响启动 */ }
}

export function extensionOf(path) {
  return /\.([a-z0-9]+)$/i.exec(String(path || '').split(/[?#]/)[0])?.[1].toLowerCase() || ''
}

// 微信临时路径有时附带查询参数，部分文件系统接口只接受本地路径。
async function readLocal(path, operation) {
  try { return await operation(path) }
  catch (error) {
    const clean = path.split(/[?#]/)[0]
    if (clean === path) throw error
    return operation(clean)
  }
}

export async function imageExtension(path) {
  const ext = extensionOf(path)
  let type = ext
  if (typeof uni.getImageInfo === 'function') {
    const info = await readLocal(path, src => new Promise((success, fail) => uni.getImageInfo({ src, success, fail })))
      .catch(() => { throw new Error('无法读取所选图片，请重新选择') })
    type = info?.type?.toLowerCase() || ext
  }
  if (!/^(jpe?g|png)$/.test(type)) throw new Error('仅支持 JPG 或 PNG 图片')
  return type === 'jpeg' ? 'jpg' : type
}

// 原路径用于预览，只在上传期间为缺少正确后缀的临时文件创建副本。
export async function withUploadPath(path, ext, send) {
  const suffix = extensionOf(path)
  if (!ext || (!/[?#]/.test(path) && (suffix === ext || (suffix === 'jpeg' && ext === 'jpg')))) {
    return send(path)
  }
  const target = temporaryPath('upload', ext)
  try {
    await readLocal(path, srcPath => new Promise((success, fail) => uni.getFileSystemManager().copyFile({
      srcPath, destPath: target, success, fail
    }))).catch(() => { throw new Error('文件处理失败，请检查剩余空间并重新选择') })
    if (!finishWrite(target)) throw new Error('登录状态已变化，请重新选择')
    return await send(target)
  } finally {
    releaseFile(target)
  }
}
