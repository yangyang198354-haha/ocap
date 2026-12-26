import { getToken, mediaUrl } from './http'
import { onCacheClear } from './sessionCache'

const INDEX = 'ocap_image_index_v1'
const LIMIT = 50 * 1024 * 1024
const AGE = 30 * 86400000
const pending = new Map()
const queue = []
let active = 0, epoch = 0, serial = 0, files
function root() { return typeof wx !== 'undefined' && wx.env?.USER_DATA_PATH }
function fs() { return uni.getFileSystemManager?.() }
function index() {
  if (!files) {
    try { files = uni.getStorageSync(INDEX) || {} } catch { files = {} }
  }
  return files
}
function persist() {
  try { uni.setStorageSync(INDEX, files) } catch { return false }
  return true
}
function path(name) {
  if (!root() || !/^ocap-img-\d+-\d+\.\w+$/.test(name)) return ''
  return root() + '/' + name
}
function unlink(name) {
  const filePath = path(name)
  if (filePath) {
    try { fs()?.unlinkSync(filePath) } catch {}
  }
}
function discard(key) {
  unlink(index()[key]?.name)
  delete files[key]
}
onCacheClear(() => {
  epoch++
  pending.clear()
  for (const key of Object.keys(index())) discard(key)
  files = {}
  try { uni.removeStorageSync(INDEX) } catch {}
})

function evict(size) {
  let used = size, count = 0
  for (const [key, file] of Object.entries(index()).sort((a,b) => b[1].last - a[1].last)) {
    if (Date.now() - file.created > AGE || used + file.size > LIMIT || count >= 499) discard(key)
    else { used += file.size; count++ }
  }
}
function local(key) {
  const entry = index()[key]
  if (!entry) return ''
  try {
    const file = path(entry.name)
    if (file && Date.now() - entry.created < AGE && fs().statSync(file).size === entry.size) {
      const now = Date.now()
      const flush = now - entry.last > 60000
      entry.last = now
      if (flush) persist()
      return file
    }
  } catch {}
  discard(key)
  persist()
  return ''
}
async function save(key, tmp, current) {
  const manager = fs()
  if (!root() || !manager?.copyFile || !manager.statSync) return tmp
  const size = manager.statSync(tmp).size
  if (!(size > 0 && size <= LIMIT)) return tmp
  const ext = /\.(png|jpg|jpeg|webp|gif)$/i.exec(tmp)?.[1] || 'jpg'
  const name = 'ocap-img-' + Date.now() + '-' + (++serial) + '.' + ext
  evict(size)
  try {
    await new Promise((resolve, reject) => manager.copyFile({
      srcPath: tmp, destPath: path(name), success: resolve, fail: reject
    }))
  } catch {
    unlink(name)
    persist()
    return current() ? tmp : ''
  }
  if (!current()) { unlink(name); return '' }
  // 并发拷贝期间其他文件可能已经落盘。
  evict(size)
  files[key] = { name, size, created: Date.now(), last: Date.now() }
  if (!persist()) { discard(key); return tmp }
  return path(name)
}

function drain() {
  while (active < 4 && queue.length) {
    const job = queue.shift()
    active++
    job.run().then(job.resolve, job.reject).finally(() => { active--; drain() })
  }
}
function download(url, header) {
  return new Promise((resolve, reject) => uni.downloadFile({
    url, header, timeout: 12000,
    success: r => r.statusCode === 200 && r.tempFilePath ? resolve(r.tempFilePath) : reject(new Error('图片不可用')),
    fail: reject
  }))
}

// 只有经过服务端确认的内容版本或不可变头像附件编号才能作为缓存键。
export function cachedImage(url, key, avatar = false) {
  const token = getToken()
  if (!token || !url || !key || !uni.downloadFile) return Promise.resolve(avatar ? '' : url)
  const generation = epoch
  const current = () => token === getToken() && generation === epoch
  const hit = local(key)
  if (hit) return Promise.resolve(hit)
  if (pending.has(key)) return pending.get(key)
  async function run() {
    if (!current()) return ''
    const header = avatar ? { Authorization: 'Bearer ' + token } : {}
    let tmp
    try { tmp = await download(url, header) }
    catch {
      if (!current()) return ''
      tmp = await download(url, header)
    }
    if (!current()) return ''
    try { return await save(key, tmp, current) } catch { return current() ? tmp : '' }
  }
  const job = new Promise((resolve, reject) => {
    const job = { run, resolve, reject }
    if (avatar) queue.unshift(job)
    else queue.push(job)
    drain()
  }).finally(() => { if (pending.get(key) === job) pending.delete(key) })
  pending.set(key, job)
  return job
}

export function avatarFile(src) {
  if (/^https?:\/\//i.test(src)) return Promise.resolve(src)
  if (!/^\/(?:api\/v1\/)?attachments\/[\w-]+\/download$/.test(src)) return Promise.resolve('')
  return cachedImage(mediaUrl(src), 'avatar:' + src, true).catch(() => '')
}
