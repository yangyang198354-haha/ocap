import { computed, ref, watch, onMounted, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { accountApi, ledgerApi } from '@/shared/api'
import { byDate, cash } from './financeMobile'

export function useMobileFinance() {
  const route = useRoute()
  const router = useRouter()
  const query = computed(() => route.query)
  const view = computed(() => ['ledger','reports'].includes(query.value.view) ? query.value.view : 'overview')
  const ledger = computed(() => view.value === 'ledger')
  const reportId = computed(() => query.value.report_id)
  const masked = ref(query.value.masked === '1')
  const money = value => cash(value, masked.value)
  const month = computed(() => query.value.month || '')
  const direction = computed(() => query.value.direction || '')
  const period = computed(() => query.value.period || '')
  const summary = ref(null)
  const failure = ref('')
  const accounts = computed(() => summary.value?.accounts?.filter(a => a.status !== 'DISABLED') || [])
  const selected = computed(() => accounts.value.find(a => String(a.id) === query.value.account_id))
  const visible = computed(() => selected.value ? [selected.value] : accounts.value)
  const recent = computed(() => visible.value.flatMap(a => (a.recent_entries || []).map(r => ({
    ...r, account_name:a.name
  }))).sort(byDate).slice(0,3))
  const unavailable = computed(() => query.value.account_id && query.value.account_id !== 'all' && !selected.value)
  const rows = ref([])
  const count = ref(0)
  const net = ref(null)
  const loading = ref(false)
  const error = ref('')
  const report = ref(null)
  const limit = ref(30)
  const details = computed(() => (report.value?.detail || []).map((r,i) => ({
    account_name:report.value.account_name, ...r, id:r.id ?? i+1
  })).sort(byDate))

  // 页签、报表和流水详情进入浏览器历史，调整筛选只替换当前记录。
  function navigate(changes, push = false) {
    const next = { ...query.value, entry:undefined, ...changes, masked:masked.value ? '1' : undefined }
    return push ? router.push({ query:next }) : router.replace({ query:next })
  }
  function changeView(next, changes = {}) {
    if (next === view.value && !Object.keys(changes).length) return
    navigate({ view:next, ...changes },true)
  }
  function toggleMask() {
    masked.value = !masked.value
    navigate({})
  }
  function select(id) {
    navigate({ account_id:String(id || 'all') })
  }
  async function refresh() {
    failure.value = ''
    summary.value = null
    try {
      summary.value = await accountApi.summary({ status:'ENABLED', recent:3, monthly:1 })
    } catch { failure.value = '账户加载失败' }
  }

  let version = 0
  let page = 0
  async function load(append = false) {
    if (append && loading.value) return
    const id = ++version
    if (!append) {
      rows.value = []
      count.value = 0
      net.value = null
      page = 0
    }
    error.value = ''
    loading.value = true
    const params = { page:page+1, page_size:20 }
    if (selected.value) params.account_id = selected.value.id
    if (ledger.value) {
      if (direction.value) params.direction = direction.value
      if (month.value) params.month = month.value
    } else if (period.value) params.period_type = period.value
    try {
      const data = await (ledger.value ? ledgerApi.entries(params) : ledgerApi.reports(params))
      if (id !== version) return
      rows.value.push(...data.results)
      count.value = data.count
      net.value = data.net
      page++
    } catch {
      if (id === version) error.value = ledger.value ? '收支明细加载失败' : '报表加载失败'
    } finally { if (id === version) loading.value = false }
  }
  let detailVersion = 0
  const reportError = ref('')
  async function loadDetail() {
    const id = ++detailVersion
    report.value = null
    reportError.value = ''
    limit.value = 30
    if (!reportId.value || !summary.value || unavailable.value) return
    try {
      const result = await ledgerApi.reportDetail(reportId.value, selected.value?.id)
      if (id === detailVersion) report.value = result
    } catch { if (id === detailVersion) reportError.value = '报表不存在或暂时无法查看' }
  }

  watch([summary,selected,ledger,month,direction,period,unavailable], () => {
    if (summary.value && !unavailable.value) load()
    else version++
  })
  watch([summary,selected,reportId,unavailable], loadDetail)
  watch([view,reportId], async () => {
    await nextTick()
    const top = window.history.state?.scroll?.top || 0
    if (window.scrollY !== top) window.scrollTo(0,top)
  })
  onMounted(refresh)
  return { view, ledger, reportId, masked, money, month, direction, period, summary, failure, accounts, selected,
    visible, recent, unavailable, rows, count, net, loading, error, report, limit, details, reportError,
    navigate, changeView, toggleMask, select, refresh, load, loadDetail }
}
