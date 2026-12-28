const PAGE_SIZE = 32

export function newRoster() {
  return { rows: [], total: null, count: null, buildings: [], selected: '', loading: false, failed: false, more: false }
}

function label(value) {
  return /^\d+$/.test(value) ? value + '栋' : value || '其他'
}

export function unitGroups(state) {
  const groups = new Map()
  const counts = new Map(state.buildings.map(b => [b.value, b.count]))
  for (const unit of state.rows) {
    const key = unit.building
    if (!groups.has(key)) groups.set(key, { label: label(key), count: counts.get(key), rows: [] })
    groups.get(key).rows.push(unit)
  }
  return Array.from(groups.values())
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
    const building = state.selected
    state.loading = true
    state.failed = false
    try {
      let rows, count, buildings
      if (!local) {
        const response = await fetchPage({ page, page_size: PAGE_SIZE, ...(building ? { building } : {}) })
        if (request !== version) return
        rows = response.results || response
        count = response.count
        buildings = response.buildings
        // 升级期间旧接口会一次返回全部数据，仍按批次渲染、下载头像。
        if (!response.page_size) {
          local = rows
          const totals = new Map()
          for (const u of rows) {
            if (u.building) totals.set(u.building, (totals.get(u.building) || 0) + 1)
          }
          buildings = Array.from(totals, ([value, count]) => ({ value, count }))
        }
      }
      if (local) {
        const matching = building ? local.filter(u => u.building === building) : local
        rows = matching.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)
        count = matching.length
      }
      if (!building && page === 1) {
        state.total = count
        state.buildings = (buildings || []).map(b => ({ ...b, label: label(b.value) }))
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

  function select(building) {
    if (state.selected === building) return
    version++
    page = 1
    Object.assign(state, { selected: building, rows: [], count: null, more: false, loading: false })
    return load()
  }

  return { load, select, reset }
}
