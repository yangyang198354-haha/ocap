<template>
  <div class="page reports-page business-page">
    <PageHead title="财务报表" description="平台收支汇总，具体金额请核对原始凭证">
      <select v-if="accounts.length" class="community-select" aria-label="看板年份" v-model="year">
        <option v-for="n in current - 1999" :key="n" :value="current - n + 1">{{ current - n + 1 }} 年</option>
      </select>
      <select v-if="accounts.length" class="community-select" aria-label="选择账户" :value="accountKey" @change="selectAccount($event.target.value)">
        <option v-if="accounts.length>1" value="all">全部启用账户</option>
        <option v-for="a in accounts" :key="a.id" :value="a.id">{{ a.name }}</option>
      </select>
    </PageHead>
    <FinanceDashboard :account="accountsLoading ? null : selectedAccount" :year="year" @open="openLive">
      <section class="reports-accounts" aria-label="账户余额" :aria-busy="accountsLoading">
        <header class="reports-accounts-head">
          <h2>账户概览 <small v-if="accounts.length">· {{ accounts.length }} 个账户</small></h2>
          <span class="muted">
            <template v-if="showCurrentTotal">当前总余额 ¥{{ formattedTotal }}</template>
            <template v-else>当前余额及最近流水</template>
          </span>
          <el-button v-if="!combined && accounts.length > 1" link type="primary" @click="selectAccount('all')">全部账户</el-button>
          <el-button link type="primary" class="reports-refresh" :disabled="accountsLoading" @click="loadAccounts">刷新</el-button>
        </header>
        <div v-if="accountsLoading" class="reports-account-grid" role="status" aria-label="正在加载账户">
          <article v-for="n in skeletonCount" :key="n" class="card account-skeleton" aria-hidden="true">
            <div class="sk-line sk-title" />
            <div class="sk-line sk-short" />
            <div class="sk-line sk-balance" />
            <div v-for="row in 3" :key="row" class="sk-entry"><div class="sk-line" /></div>
          </article>
        </div>
        <p v-else-if="accountError" class="muted account-error">
          加载失败
          <el-button link type="primary" size="small" @click="loadAccounts">重试</el-button>
        </p>
        <div v-else-if="accounts.length" class="reports-account-grid">
          <AccountCard
            v-for="(account, index) in accounts"
            :key="account.id"
            :account="account"
            :color="accountColor(index)"
            :share="showShares ? Number(account.balance) * 100 / Number(totalBalance) : null"
            :selected="account.id === selectedAccountId"
            @select="selectAccount(account.id)"
          />
        </div>
        <el-empty v-else :image-size="48" description="暂无账户" />
      </section>
    </FinanceDashboard>
    <template v-if="!combined">
    <section class="card reports-hero business-panel" :aria-busy="reportsLoading">
      <div class="row row-between">
        <h2 class="title title-flat">财务报表</h2>
        <details v-if="auth.isCommittee"><summary>报表管理</summary><div class="row">
          <router-link to="/historical-expenses"><el-button><BusinessArt name="desk-upload" width="22" height="22" />历史支出导入</el-button></router-link>
          <el-select v-model="gen.period_type" style="width: 110px">
            <el-option label="季度" value="QUARTER" /><el-option label="年度" value="YEAR" />
          </el-select>
          <el-input-number v-model="gen.year" :min="2000" :max="2100" />
          <el-select v-if="gen.period_type === 'QUARTER'" v-model="gen.quarter" style="width: 90px">
            <el-option v-for="q in 4" :key="q" :label="`Q${q}`" :value="q" />
          </el-select>
          <el-button type="primary" @click="generate">重新生成</el-button>
        </div></details>
      </div>
      <p class="muted">收入表、历史支出和报销单审批通过后，系统按发生日期自动更新季报、年报和后续结余。作废收入表或历史支出时也会自动更新。</p>
      <div class="reports-filter" role="group" aria-label="周期筛选">
        <button
          v-for="option in PERIOD_OPTIONS"
          :key="option.value"
          type="button"
          class="reports-filter-btn"
          :class="{ 'is-active': periodFilter === option.value }"
          @click="choosePeriod(option.value)"
        >
          {{ option.label }}
        </button>
      </div>
      <p v-if="reportsLoading && !reports.length" class="muted" role="status">正在加载报表</p>
      <el-empty v-else-if="!reports.length" description="暂无已生成报表" />
      <div v-for="item in reports" :key="item.id" class="list-item reports-item business-record">
        <div class="reports-item-main">
          <button type="button" class="reports-item-link" @click="open(item, $event)">
            {{ label(item) }}
          </button>
          <el-tag v-if="item.legacy" size="small" type="info">旧口径</el-tag>
          <el-tag v-if="item.stale" size="small" type="warning">已过期，待重新生成</el-tag>
        </div>
        <div class="muted reports-item-totals">
          <span class="is-income">收入 ¥{{ item.total_income }}</span>
          <span class="is-expense">支出 ¥{{ item.total_expense }}</span>
          <span>期末结余 {{ closingText(item) }}</span>
          <el-button link type="primary" @click="open(item, $event, true)">明细账 ›</el-button>
        </div>
      </div>
    </section>
    <PagerBar panel :total="total" :page="page" :page-size="pageSize" @change="gotoPage" @update:page-size="setPageSize" />

    </template>
    <ReportDetailDialog
      v-model="dialogVisible"
      :report-id="selectedId"
      :live="live"
      :initial-book="initialBook"
      :account-id="selectedAccountId"
      :trigger-el="triggerEl"
    />
  </div>
</template>

<script setup>
import BusinessArt from './parts/BusinessArt.vue'
import PageHead from '@/shared/PageHead.vue'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { accountApi, ledgerApi } from '@/shared/api'
import PagerBar from '@/shared/PagerBar.vue'
import FinanceDashboard from './FinanceDashboard.vue'
import { accountColor } from './accountColor'
import AccountCard from './AccountCard.vue'
import ReportDetailDialog from './ReportDetailDialog.vue'
import { useAuthStore } from '@/stores/auth'
import { errorText } from '@/shared/format'
import { usePaging } from '@/shared/usePaging'
import { readAccountCount, writeAccountCount } from '@/shared/accountCountCache'

const PERIOD_OPTIONS = [
  { value: 'ALL', label: '全部' },
  { value: 'YEAR', label: '仅年报' },
  { value: 'QUARTER', label: '仅季报' }
]

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const requestedAccountId = computed(() => route.query.account_id)
const periodFilter = ref('ALL')
const current = new Date().getFullYear()
const year = ref(current)
const accounts = ref([])
const accountsLoading = ref(true)
const skeletonCount = ref(readAccountCount() ?? 2)
const totalBalance = ref('0.00')
const showShares = computed(() => Number(totalBalance.value) > 0 && accounts.value.every(a => Number(a.balance) >= 0))
const accountError = ref(false)
const accountKey = ref(null)
const combined = computed(() => accountKey.value === 'all')
const showCurrentTotal = computed(() => !accountsLoading.value && accounts.value.length > 0 &&
  (year.value !== current || (!combined.value && accounts.value.length > 1)))
const formattedTotal = computed(() => Number(totalBalance.value).toLocaleString('zh-CN', { minimumFractionDigits: 2 }))
const selectedAccountId = computed(() => combined.value ? null : accountKey.value)
const selectedAccount = computed(() => combined.value
  ? { name:'全部启用账户' }
  : accounts.value.find(a => a.id === selectedAccountId.value))
const live = ref(null)
const initialBook = ref(false)
const dialogVisible = ref(false)
const selectedId = ref(null)
const triggerEl = ref(null)

const { items: reports, total, page, pageSize, loading: reportsLoading, reload, goto, setPageSize, resetAndLoad, clear } = usePaging({
  fetch: (params) => ledgerApi.reports(params),
  filters: computed(() => {
    const filters = periodFilter.value === 'ALL' ? {} : { period_type: periodFilter.value }
    if (selectedAccountId.value) filters.account_id = selectedAccountId.value
    return filters
  })
})
const gen = reactive({ period_type: 'QUARTER', year: current, quarter: 1 })

const label = (r) => (r.period_type === 'YEAR' ? `${r.year} 年度` : `${r.year} 年第 ${r.quarter} 季度`)
const closingText = (r) => (r.closing_balance == null ? '—' : `¥${r.closing_balance}`)

async function loadReports() {
  if (!selectedAccountId.value) return // AC-418-02：无可用账户时不请求列表
  try {
    await reload()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function gotoPage(n) {
  try {
    await goto(n)
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function choosePeriod(value) {
  if (periodFilter.value === value) return
  periodFilter.value = value
  if (!selectedAccountId.value) return
  try {
    await resetAndLoad()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

let accountsRequest = 0
async function loadAccounts() {
  const request = ++accountsRequest
  accountsLoading.value = true
  accountError.value = false
  try {
    const data = await accountApi.summary({ status: 'ENABLED', recent: 10 })
    if (request !== accountsRequest) return
    accounts.value = (data?.accounts || []).filter((account) => account.status !== 'DISABLED')
    skeletonCount.value = accounts.value.length
    writeAccountCount(accounts.value.length)
    totalBalance.value = data?.total_balance ?? '0.00'
    accountError.value = false
  } catch (e) {
    if (request !== accountsRequest) return
    accounts.value = []
    totalBalance.value = '0.00'
    accountError.value = true
  } finally {
    if (request === accountsRequest) accountsLoading.value = false
  }
  await syncSelectedAccount()
}

async function syncSelectedAccount() {
  const requested = requestedAccountId.value
  const matches = typeof requested === 'string' && /^[1-9]\d*$/.test(requested)
    ? accounts.value.find((account) => String(account.id) === requested)
    : undefined
  const next = matches || accounts.value.find((account) => account.is_default) || accounts.value[0]
  const accountId = requested === 'all' && accounts.value.length>1 ? 'all' : next?.id ?? null
  if (accountId === accountKey.value) return
  dialogVisible.value = false
  selectedId.value = null
  clear()
  accountKey.value = accountId
  await loadReports()
}

function selectAccount(accountId) {
  return router.replace({ query: { ...route.query, account_id: String(accountId) } })
}

watch(requestedAccountId, () => {
  if (!accountsLoading.value) syncSelectedAccount()
})

function openLive(params, event) {
  open({ id: null }, event, true)
  live.value = params
}

function open(item, event, book = false) {
  live.value = null
  initialBook.value = book
  selectedId.value = item.id
  triggerEl.value = event?.currentTarget || null
  dialogVisible.value = true
}

async function generate() {
  const body = { period_type: gen.period_type, year: gen.year }
  if (gen.period_type === 'QUARTER') body.quarter = gen.quarter
  try {
    await ledgerApi.generate(body)
    ElMessage.success('报表已生成')
    await loadReports()
    await loadAccounts()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

onMounted(async () => {
  await auth.fetchMe().catch(() => null)
  await loadAccounts()
})
</script>

<style scoped>
.reports-hero { display: flex; flex-direction: column; gap: 10px; }
.reports-filter { display: inline-flex; gap: 4px; padding: 3px; border: 1px solid var(--line); border-radius: var(--radius-btn); width: fit-content; }
.reports-filter-btn {
  min-height: 32px; padding: 0 14px; border: 0; border-radius: calc(var(--radius-btn) - 2px);
  background: transparent; color: var(--muted); font: inherit; font-size: 13px; cursor: pointer;
}
.reports-filter-btn.is-active { background: var(--glass); color: var(--accent-text); font-weight: 650; }
.reports-accounts { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.reports-page :deep(.page-actions) { min-width: 0; max-width: 100%; }
.reports-page .community-select { max-width: min(100%, 28ch); }
.reports-accounts-head { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; }
.reports-accounts-head h2 { font-size: 18px; margin: 0; color: var(--text); }
.reports-accounts-head small, .reports-accounts-head .muted { color: var(--muted); font-size: 13px; font-weight: 400; }
.reports-accounts-head .muted { margin-right: auto; }
.reports-account-grid {
  display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 360px), 1fr));
  min-width: 0;
}
.account-skeleton { display: flex; flex-direction: column; gap: 8px; margin-bottom: 0; }
.sk-line { height: 12px; border-radius: 8px; background: var(--glass); animation: sk-pulse 1.4s ease-in-out infinite; }
.sk-title { width: 55%; height: 18px; }
.sk-short { width: 30%; }
.sk-balance { width: 45%; height: 38px; }
.sk-entry { padding: 9px 0; border-top: 1px solid var(--line); }
@keyframes sk-pulse { 50% { opacity: .45; } }
@keyframes content-rise { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
@media (prefers-reduced-motion: no-preference) {
  .reports-account-grid :deep(.account-card > *) { animation: content-rise 260ms var(--motion-ease, cubic-bezier(.2, .7, .2, 1)) both; }
  .reports-account-grid :deep(.account-card > :nth-child(2)) { animation-delay: 45ms; }
  .reports-account-grid :deep(.account-card > :nth-child(3)) { animation-delay: 90ms; }
}
@media (prefers-reduced-motion: reduce) { .sk-line { animation: none; } }
html[data-perf="low"] .sk-line,
html[data-perf="low"] .reports-account-grid :deep(.account-card > *) { animation: none !important; }
.account-error { margin: 0; }
.reports-item { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 8px 16px; padding-inline: 10px; border-radius: var(--radius-sm); }
@media (max-width: 767.98px) { .reports-item { grid-template-columns: minmax(0, 1fr); } }
.reports-item-main { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.reports-item-link {
  padding: 0; border: 0; background: transparent; color: var(--accent-text);
  font: inherit; font-size: 15px; font-weight: 600; cursor: pointer; text-align: left;
}
.reports-item-link:hover { text-decoration: underline; }
.reports-item-totals { display: flex; flex-wrap: wrap; gap: 4px 16px; font-size: 14px; font-variant-numeric: tabular-nums; }
.reports-item-totals .is-income { color: var(--success); }
.reports-item-totals .is-expense { color: var(--danger); }
</style>
