const PAGE_SIZE = 32

export function newRoster() {
  return { rows: [], count: null, loading: false, failed: false, more: false }
}

export function createRoster(state, fetchPage) {
  let version = 0
  let page = 1
  let local = null

  function reset() {
    version++
    page = 1
    local = null
    Object.assign(state, newRoster())
  }

  async function load() {
    if (state.loading || (state.count !== null && !state.more)) return
    const request = version
    state.loading = true
    state.failed = false
    try {
      let rows, count
      if (!local) {
        const response = await fetchPage({ page, page_size: PAGE_SIZE })
        if (request !== version) return
        rows = response.results || response
        count = response.count
        // 升级期间旧接口会一次返回全部数据，仍按批次渲染、下载头像。
        if (!response.page_size) {
          local = rows
        }
      }
      if (local) {
        rows = local.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)
        count = local.length
      }
      state.rows.push(...rows)
      state.count = count
      state.more = rows.length > 0 && state.rows.length < count
      page++
    } catch {
      if (request === version) state.failed = true
    } finally {
      if (request === version) state.loading = false
    }
  }

  return { load, reset }
}
