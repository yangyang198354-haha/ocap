import { ref, watch, onBeforeUnmount } from 'vue'
import { errorText } from '@/shared/format'

export function useWorkRows(params, fetchPage) {
  const rows = ref([])
  const total = ref(0)
  const summary = ref(null)
  const loading = ref(false)
  const error = ref('')
  let page = 0, version = 0
  async function load(append=false) {
    if (append && loading.value) return
    const seq = ++version
    const target = append ? page+1 : 1
    error.value = ''
    loading.value = true
    if (!append) {
      summary.value = null
      rows.value = []
      total.value = 0
      page = 0
    }
    try {
      const data = await fetchPage({...params.value,page:target,page_size:20})
      if (seq!==version) return
      const batch = data.results || data
      const merged = new Map([...rows.value,...batch].map(r=>[r.instance_id ?? r.id,r]))
      total.value = merged.size===rows.value.length ? merged.size : data.count ?? merged.size
      rows.value = [...merged.values()]
      summary.value = data.summary || null
      page = target
    } catch (e) {
      if (seq===version) error.value = errorText(e)
    } finally { if (seq===version) loading.value=false }
  }
  watch(params,()=>load(),{immediate:true})
  onBeforeUnmount(()=>{ ++version })
  return { rows,total,summary,loading,error,load }
}
