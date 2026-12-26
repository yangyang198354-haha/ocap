const PAGE_SIZE = 20

export function newInfoFeedState() {
  return { items: [], loading: false, error: '', hasMore: true }
}

export function createInfoFeed(state, fetch, onPage) {
  let version = 0
  let nextCursor
  let page = 1
  let useCursor = true
  const seen = new Set()
  let firstIds = []
  let firstCount

  async function loadMore() {
    if (state.loading || !state.hasMore) return
    const request = version
    state.loading = true
    state.error = ''
    try {
      const params = { page_size: PAGE_SIZE, page }
      if (useCursor) {
        params.feed = 1
        if (nextCursor) params.cursor = nextCursor
      }
      const data = await fetch(params)
      if (request !== version) return
      onPage?.(data, page)
      if (page === 1) {
        firstIds = data.results.map(row => row.id)
        firstCount = data.count
      }
      const appended = []
      for (const item of data.results) {
        if (seen.has(item.id)) continue
        seen.add(item.id)
        appended.push(item)
      }
      state.items.push(...appended)
      useCursor = data.next_cursor !== undefined
      if (useCursor) {
        state.hasMore = Boolean(data.next_cursor && data.next_cursor !== nextCursor)
        nextCursor = data.next_cursor
      } else {
        state.hasMore = data.results.length > 0 && page * PAGE_SIZE < data.count
      }
      page += 1
    } catch (error) {
      if (request === version) state.error = error?.message || '暂时无法加载信息'
    } finally {
      if (request === version) state.loading = false
    }
  }

  function reset() {
    version += 1
    page = 1
    nextCursor = undefined
    useCursor = true
    seen.clear()
    Object.assign(state, newInfoFeedState())
    return loadMore()
  }

  // 保留首屏和滚动位置，只有排序边界改变时才丢弃失效的后续游标。
  async function refreshHead() {
    if (state.loading || state.error) return
    const request = ++version
    const currentPage = page
    try {
      const data = await fetch({ page_size: PAGE_SIZE, page: 1, feed: 1 })
      if (request !== version || state.loading || page !== currentPage) return
      const ids = data.results.map(row => row.id)
      const same = firstCount === data.count && ids.length === firstIds.length && ids.every((id, i) => firstIds[i] === id)
      if (!same || page <= 2) {
        seen.clear()
        ids.forEach(id => seen.add(id))
        page = 2
        useCursor = data.next_cursor !== undefined
        nextCursor = data.next_cursor
        state.hasMore = useCursor ? Boolean(nextCursor) : data.count > PAGE_SIZE
      }
      state.items.splice(0, same ? firstIds.length : state.items.length, ...data.results)
      firstIds = ids
      firstCount = data.count
      onPage?.(data, 1)
    } catch (error) {
      if (version === request && [401, 403].includes(error?.status)) {
        Object.assign(state, newInfoFeedState(), { hasMore: false, error: error.message })
      }
      // 网络故障保留当前已展示的窗口。
    }
  }

  return { loadMore, reset, refreshHead }
}
