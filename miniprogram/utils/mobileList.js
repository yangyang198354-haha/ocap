import { computed, ref } from 'vue'

// 一个筛选条件对应一条请求序列，更新筛选时丢弃旧请求的迟到响应。
export function useMobileList(fetch, size = 20) {
  const meta = ref({})
  const items = ref([]), total = ref(0), loading = ref(false), error = ref('')
  let sequence = 0, page = 0, failedAppend = false
  const more = computed(() => items.value.length < total.value)
  async function load(append = false) {
    if (append && (loading.value || !more.value)) return
    const current = ++sequence
    if (!append) { page = total.value = 0; items.value = []; meta.value = {} }
    loading.value = true
    error.value = ''
    try {
      const data = await fetch({ page: page + 1, page_size: size })
      if (current !== sequence) return
      const rows = Array.isArray(data) ? data : data.results || []
      if (!append) meta.value = { net: data.net, pending: data.pending_count }
      const merged = new Map(items.value.map(r => [r.id,r]))
      for (const row of rows) merged.set(row.id,row)
      items.value = [...merged.values()]
      total.value = rows.length ? data.count ?? merged.size : merged.size
      page++
    } catch (e) {
      if (current === sequence) {
        error.value = e.message || '加载失败'
        failedAppend = append
      }
    } finally { if (current === sequence) loading.value = false }
  }
  return { meta, items, total, loading, error, more, reset: () => load(), next: () => load(true), retry: () => load(failedAppend) }
}
