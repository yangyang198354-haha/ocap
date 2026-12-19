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

  return { loadMore, reset }
}
