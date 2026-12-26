import { api } from './api'
import { getToken } from './http'
import { onCacheClear, revision } from './sessionCache'

const ARTICLES = 'ocap_sync_articles'
// 作答及统计仅在当前账号内存中短暂保留，进行中投票始终使用实时结果。
const closed = new Map()
onCacheClear(() => closed.clear())
export async function pollDetail(id) {
  const token = getToken(), start = revision(), now = Date.now()
  const hit = closed.get(id)
  const known = fresh(hit, now) && hit.data.revision
  const data = await api.poll(id, { sync: 1, ...(known ? { known } : {}) })
  if (token !== getToken()) throw new Error('账号已切换')
  if (known && data.unchanged && known === data.revision) return hit.data
  if (data.status === 'CLOSED' && data.revision && current(token, start)) {
    closed.set(id, { data, at: now, until: now + 86400000 })
    if (closed.size > 8) closed.delete(closed.keys().next().value)
  }
  return data
}
const LIMIT = 160000 // 限制同步存储的序列化开销，过大的正文照常在线读取。
function read(key) {
  try { return uni.getStorageSync(key) } catch { return null }
}
function write(key, data) {
  try {
    if (JSON.stringify(data).length <= LIMIT) uni.setStorageSync(key, data)
    else uni.removeStorageSync(key)
  } catch { /* 空间不足不影响本次展示 */ }
}
function fresh(item, now) { return item && item.at <= now && now < item.until }
function current(token, start) { return token && token === getToken() && start === revision() }

// 每个签名按首次获得的时刻独立计时，命中版本不会延长旧链接寿命。
export async function newsWindow(name, params, force = false, version = null) {
  const token = getToken(), start = revision(), now = Date.now()
  const key = 'ocap_sync_' + name
  const stored = force || !token ? null : read(key)
  const items = Array.isArray(stored?.items) ? stored.items.filter(item => fresh(item, now) && item.row?.revision) : []
  if (name === 'home' && version && stored?.version === version && items.length === stored.items.length) {
    return { results: items.map(item => item.row), valid_for: items.reduce((ttl, item) =>
      Math.min(ttl, (item.until - now) / 1000), 300) }
  }
  const previous = new Map(items.map(item => [item.row.revision, item]))
  const known = [...previous.keys()].join(',')
  const data = await api.infoPosts({ ...params, sync: 1, ...(known ? { known } : {}) })
  if (!Array.isArray(data.order)) return data
  const ttl = Math.min(name === 'home' ? 300 : 600, data.valid_for)
  for (const row of data.results) previous.set(row.revision, { row, at: now, until: now + ttl * 1000 })
  const next = data.order.map(id => previous.get(id))
  if (next.some(item => !item)) {
    if (!force && current(token, start)) return newsWindow(name, params, true, version)
    throw new Error('资讯已更新，请刷新')
  }
  if (current(token, start)) write(key, { version, items: next })
  return { ...data, results: next.map(item => item.row),
    valid_for: next.reduce((min, item) => Math.min(min, (item.until - now) / 1000), ttl) }
}

export async function article(id) {
  const token = getToken(), start = revision(), now = Date.now()
  const stored = token && read(ARTICLES)
  const entries = Array.isArray(stored) ? stored.filter(item => fresh(item, now) && item.data?.revision) : []
  const hit = entries.find(item => String(item.data.id) === String(id))
  try {
    const data = await api.infoPost(id, { sync: 1, ...(hit ? { known: hit.data.revision } : {}) })
    if (data.unchanged && hit && hit.data.revision === data.revision) return hit.data
    if (data.revision && !data.unchanged && current(token, start)) {
      const ttl = Math.min(7 * 86400, data.valid_for)
      const next = [{ data, at: now, until: now + ttl * 1000 }, ...entries.filter(item => item !== hit)].slice(0, 8)
      while (next.length > 1 && JSON.stringify(next).length > LIMIT) next.pop()
      write(ARTICLES, next)
    }
    return data
  } catch (error) {
    if (current(token, start) && [403, 404].includes(error.status)) write(ARTICLES, entries.filter(item => item !== hit))
    throw error
  }
}
