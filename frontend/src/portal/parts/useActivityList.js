import { ref, watch, onBeforeUnmount } from 'vue'
import { errorText } from '@/shared/format'

export function useActivityList(params, fetchPage) {
  const rows = ref([])
  const meta = ref({})
  const total = ref(0)
  const loading = ref(false)
  const error = ref('')
  const now = ref(Date.now())
  let seq = 0
  let page = 0
  async function load(append = false) {
    if (append && loading.value) return
    const request = ++seq
    const target = append ? page + 1 : 1
    loading.value = true
    error.value = ''
    if (!append) {
      rows.value = []
      total.value = 0
      page = 0
    }
    try {
      const data = await fetchPage({ ...params.value, page:target, page_size:20 })
      if (request !== seq) return
      const batch = data.results || data
      const merged = new Map([...rows.value,...batch].map(row => [(row.source || '') + ':' + row.id, row]))
      const added = merged.size - rows.value.length
      rows.value = Array.from(merged.values())
      total.value = added ? data.count ?? rows.value.length : rows.value.length
      meta.value = data
      page = target
    } catch (e) {
      if (request === seq) error.value = errorText(e)
    } finally {
      if (request === seq) loading.value = false
    }
  }
  watch(params, () => load(), { immediate:true })
  const timer = setInterval(() => {
    const before = now.value
    now.value = Date.now()
    if (!loading.value && rows.value.some(r => {
      const end = Date.parse(r.deadline || r.vote_deadline)
      return end > before && end <= now.value
    })) load()
  }, 30000)
  onBeforeUnmount(() => { ++seq; clearInterval(timer) })
  return { rows, meta, total, loading, error, now, load }
}

export function remainingText(date, now) {
  const minutes = Math.ceil((Date.parse(date) - now) / 60000)
  if (!Number.isFinite(minutes)) return ''
  if (minutes <= 0) return '已截止'
  if (minutes >= 1440) return '剩余 ' + Math.floor(minutes / 1440) + ' 天'
  if (minutes >= 60) return '剩余 ' + Math.floor(minutes / 60) + ' 小时'
  return '剩余 ' + minutes + ' 分钟'
}
