// 登录令牌只用于内存比较。磁盘只保存通过服务端版本校验后才可复用的资讯。
const keys = ['ocap_sync_home', 'ocap_sync_feed', 'ocap_sync_articles']
const inflight = new Map()
const modules = new Map()
const cleaners = new Set()
let generation = 0
export const revision = () => generation
export function onCacheClear(fn) { cleaners.add(fn) }
export function invalidate(path = '') {
  generation++
  inflight.clear()
  // 资讯互动不影响首页的余额、决议和投票。列表会单独校验用户互动状态。
  if (/^\/info\/posts\/\d+\/(read|like|comments)(\/|$)/.test(path)) return
  if (/^\/polls\/\d+\/responses$/.test(path)) {
    modules.delete('polls')
    return
  }
  modules.clear()
}
export function clearSession() {
  invalidate()
  for (const key of [...keys, 'ocap_sync_scope']) {
    try { uni.removeStorageSync(key) } catch {}
  }
  for (const fn of cleaners) {
    try { fn() } catch { /* 清理失败不能阻断注销 */ }
  }
}
export function acceptScope(scope) {
  if (!scope) return
  try {
    const last = uni.getStorageSync('ocap_sync_scope')
    if (last && last !== scope) clearSession()
    if (last !== scope) uni.setStorageSync('ocap_sync_scope', scope)
  } catch { clearSession() }
}

export function singleFlight(key, load) {
  if (inflight.has(key)) return inflight.get(key)
  const promise = load().finally(() => {
    if (inflight.get(key) === promise) inflight.delete(key)
  })
  inflight.set(key, promise)
  return promise
}

// 仅服务器确认相同身份和版本后复用。时间上限用于到期状态和跨模块依赖。
export async function homeModule(name, sync, seconds, load) {
  const version = sync?.[name]
  if (!version) return load()
  const key = sync.permissions + ':' + version
  const cached = modules.get(name)
  const now = Date.now()
  if (cached?.key === key && now >= cached.at && now < cached.until) return cached.value
  const start = generation
  const value = await load()
  if (generation === start && !value?.failed) {
    const ttl = Math.min(seconds, value?.valid_for ?? seconds)
    modules.set(name, { key, at: now, until: now + ttl * 1000, value })
  }
  return value
}
