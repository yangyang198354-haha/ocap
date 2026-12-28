import { computed, ref } from 'vue'
import { apiUrl, getToken } from './http'

export const toast = title => uni.showToast({ title, icon: 'none' })
export const statusText = {
  DRAFT: '草稿', PENDING: '审批中', APPROVED: '已通过', REJECTED: '已驳回',
  WITHDRAWN: '已撤回', VOID: '已作废', VOIDED: '已作废', IMPORTED: '已入账', EFFECTIVE: '已入账'
}
export function cash(value) {
  if (value == null || value === '') return '—'
  const [integer, decimal] = String(value).split('.')
  return '¥' + integer.replace(/\B(?=(\d{3})+(?!\d))/g, ',') + '.' + ((decimal || '') + '00').slice(0, 2)
}
export function cents(value) {
  return Math.round(Number(value || 0) * 100)
}
export function localDate(offset = 0) {
  const date = new Date()
  date.setDate(date.getDate() + offset)
  return [date.getFullYear(), date.getMonth() + 1, date.getDate()].map(x => String(x).padStart(2, '0')).join('-')
}

export function previewFile(file) {
  const fail = () => toast('附件暂时无法打开，请检查权限或稍后重试')
  const open = filePath => {
    const fileType = /\.(pdf|docx|xlsx)$/i.exec(file.name || '')?.[1].toLowerCase() ||
      (file.content_type === 'application/pdf' ? 'pdf' : '')
    if (fileType) {
      uni.openDocument({ filePath, fileType, showMenu: true, fail })
    } else uni.previewImage({ urls: [filePath], fail })
  }
  if (file.tempPath) return open(file.tempPath)
  uni.downloadFile({
    url: apiUrl('/attachments/' + encodeURIComponent(file.id) + '/download'),
    header: { Authorization: 'Bearer ' + getToken() },
    success: res => res.statusCode === 200 ? open(res.tempFilePath) : fail(),
    fail
  })
}

export function useWorkList(fetch) {
  const items = ref([]), total = ref(0), loading = ref(false), error = ref(''), summary = ref(null)
  const hasMore = computed(() => items.value.length < total.value)
  let current = 0, version = 0
  async function load(append = false) {
    if (append && (loading.value || !hasMore.value)) return
    const seq = ++version, page = append ? current + 1 : 1
    loading.value = true
    error.value = ''
    if (!append) { items.value = []; total.value = 0; summary.value = null }
    try {
      const data = await fetch({ page, page_size: 20 })
      if (seq !== version) return
      const rows = Array.isArray(data) ? data : data.results || []
      items.value = append ? [...items.value, ...rows] : rows
      total.value = rows.length ? data.count ?? items.value.length : items.value.length
      current = page
      if (!append) summary.value = data.summary || null
    } catch (e) {
      if (seq === version) error.value = e.message || '加载失败'
    } finally {
      if (seq === version) loading.value = false
    }
  }
  return { items, total, loading, error, hasMore, load, summary }
}
