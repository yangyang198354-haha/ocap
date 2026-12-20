<template>
  <el-dialog
    :model-value="modelValue"
    :title="title"
    width="min(92vw, 760px)"
    modal-class="report-dialog-modal"
    class="report-dialog"
    append-to-body
    destroy-on-close
    @update:model-value="onVisibleChange"
    @closed="restoreFocus"
  >
    <div v-if="errorText" class="report-error">
      <p class="error-text">{{ errorText }}</p>
      <el-button type="primary" @click="load">重试</el-button>
    </div>
    <div v-else-if="loading" class="report-loading muted">加载中…</div>
    <template v-else-if="report">
      <div class="row row-between report-toolbar">
        <div class="row">
          <span v-if="report.legacy" class="tag is-warning">旧口径（未重算）</span>
          <span v-if="report.stale" class="tag is-warning">已过期，待重新生成</span>
        </div>
      </div>
      <div class="community-line">
        <div class="community-tabs"><button :aria-pressed="!book" @click="book=false">报表汇总</button><button :aria-pressed="book" @click="book=true">收支明细</button></div>
        <el-button link type="primary" @click="masked=!masked">{{ masked ? '显示金额' : '隐藏金额' }}</el-button>
      </div>
      <p class="muted">{{ accountName }} {{ live ? '实时流水 · 截至 ' + liveAsOf : '' }}</p>
      <div class="report-metrics">
        <div class="report-metric">
          <span class="label">期初结余</span>
          <b class="mono">¥{{ display(report.opening_balance) }}</b>
        </div>
        <div class="report-metric">
          <span class="label">本期收入</span>
          <b class="mono is-income">¥{{ display(report.total_income) }}</b>
        </div>
        <div class="report-metric">
          <span class="label">本期支出</span>
          <b class="mono is-expense">¥{{ display(report.total_expense) }}</b>
        </div>
        <div class="report-metric">
          <span class="label">期末结余</span>
          <b class="mono is-strong">¥{{ display(report.closing_balance) }}</b>
        </div>
      </div>
      <template v-if="book">
        <div class="community-line book-tools">
          <div class="community-tabs"><button v-for="(label,key) in {ALL:'全部', INCOME:'收入', EXPENSE:'支出'}" :key="key" :aria-pressed="direction===key" @click="direction=key">{{ label }}</button></div>
          <select v-model="month" class="community-select" aria-label="筛选月份">
            <option value="">全部月份</option>
            <option v-for="m in months" :key="m" :value="m">{{ m }}</option>
          </select>
        </div>
        <p aria-live="polite">{{ rows.length }} 笔 · {{ direction==='ALL'?'净额':'合计' }} {{ display(subtotal) }} 元</p>
        <el-empty v-if="!rows.length" description="暂无匹配的收支明细" />
        <template v-for="(entry,i) in rows.slice(0,limit)" :key="entry.key">
          <h3 v-if="rows[i-1]?.occurred_on!==entry.occurred_on" class="muted">{{ entry.occurred_on }}</h3>
          <details class="book-entry">
            <summary><span :class="entry.income?'is-income':'is-expense'">{{ entry.income?'收':'支' }}</span>
              <span>{{ entry.summary || entryTypeText(entry.entry_type) }}<small class="muted">{{ entryTypeText(entry.entry_type) }} · {{ entry.account_name || report.account_name }}</small></span>
              <b class="mono" :class="entry.income?'is-income':'is-expense'">{{ entry.income?'+':'−' }}{{ display(entry.amount) }}</b>
            </summary>
            <p>{{ entry.income?'来源说明':'用途／事由' }}　{{ entry.summary || '暂无公开说明' }}</p>
          </details>
        </template>
        <el-button v-if="rows.length>limit" @click="limit+=30">加载更多（剩余 {{ rows.length-limit }} 笔）</el-button>
      </template>
      <template v-else>
        <div v-for="group in breakdown" :key="group.name" class="community-line book-tools">
          <b>{{ group.name }}</b><span class="is-income">+{{ display(group.income/100) }}</span><span>−{{ display(group.expense/100) }}</span>
        </div>
        <el-button link type="primary" @click="book=true">查看明细账（{{ entries.length }} 笔） ›</el-button>
        <details v-if="byType.length" class="book-tools">
          <summary>支出构成</summary>
          <div v-for="[name,cents] in byType" :key="name" class="community-line"><span>{{ name }}</span><b>{{ display(cents/100) }}</b></div>
        </details>
      <div class="report-detail-scroll">
        <el-table class="report-detail-table" v-if="(report.detail || []).length" :data="report.detail" size="small">
          <el-table-column class-name="data-number" prop="occurred_on" label="日期" width="110" />
          <el-table-column label="方向" width="70">
            <template #default="{ row }">
              <span :class="row.direction === 'INCOME' ? 'is-income' : 'is-expense'">
                {{ row.direction === 'INCOME' ? '收入' : '支出' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="类型" min-width="100">
            <template #default="{ row }">{{ entryTypeText(row.entry_type) }}</template>
          </el-table-column>
          <el-table-column label="来源／用途事由" min-width="180">
            <template #default="{ row }">
              <span class="report-entry-summary">{{ row.summary || '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="金额" min-width="125" align="right" class-name="report-money">
            <template #default="{ row }">
              <span :class="row.direction === 'INCOME' ? 'is-income' : 'is-expense'">¥{{ display(row.amount) }}</span>
            </template>
          </el-table-column>
        </el-table>
        <ul v-if="(report.detail || []).length" class="report-detail-mobile" aria-label="收支明细">
          <li v-for="(row, index) in report.detail" :key="index" class="report-entry">
            <div class="report-entry-meta">
              <span class="muted">{{ row.occurred_on }}</span>
              <span>{{ row.direction === 'INCOME' ? '收入' : '支出' }}</span>
              <span>{{ entryTypeText(row.entry_type) }}</span>
              <b class="mono report-entry-amount" :class="row.direction === 'INCOME' ? 'is-income' : 'is-expense'">
                ¥{{ display(row.amount) }}
              </b>
            </div>
            <div class="report-entry-summary">
              <span class="muted">{{ row.direction === 'INCOME' ? '来源说明' : '用途／事由' }}</span>
              {{ row.summary || '—' }}
            </div>
          </li>
        </ul>
        <el-empty v-else :image-size="48" description="本期暂无收支明细" />
      </div>
      </template>
    </template>
    <template #footer>
      <router-link v-if="report && !masked" :to="{path:'/cyber',state:{articleTitle: (accountName) + title + '，收入 ' + report.total_income + ' 元，支出 ' + report.total_expense + ' 元'}}">请赛博解读</router-link>
      <el-button @click="onVisibleChange(false)">关闭</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { ledgerApi } from '@/shared/api'
import { errorText as toErrorText, moneyText } from '@/shared/format'

const props = defineProps({
  initialBook: Boolean,
  live: Object,
  modelValue: { type: Boolean, default: false },
  reportId: { type: Number, default: null },
  accountId: { type: Number, default: null },
  triggerEl: { type: Object, default: null }
})
const emit = defineEmits(['update:modelValue'])

const report = ref(null)
const accountName = computed(() => props.live && !props.live.account_id
  ? '全部启用账户'
  : report.value?.account_name || report.value?.detail?.[0]?.account_name || '')
const loading = ref(false)
const errorText = ref('')
const ENTRY_TYPES = { REIMBURSEMENT: '报销', ADVANCE: '备用金', SETTLEMENT: '核销', INCOME: '收入' }
const entryTypeText = (t) => ENTRY_TYPES[t] || t || '收支'
const liveAsOf = ref('')
const book = ref(false)
const masked = ref(false)
const direction = ref('ALL')
const month = ref('')
const limit = ref(30)
watch([direction, month], () => { limit.value = 30 })
const entries = computed(() => (report.value?.detail || []).map((r,key) => ({
  ...r, key, income: r.direction === 'INCOME', cents: Math.round(Number(r.amount)*100),
  month: r.occurred_on?.slice(0,7)
})).sort((a,b) => String(b.occurred_on).localeCompare(a.occurred_on) || b.key-a.key))
const months = computed(() => [...new Set(entries.value.map(r => r.month))])
const rows = computed(() => entries.value.filter(r => (!month.value || month.value===r.month) &&
  (direction.value==='ALL' || direction.value===r.direction)))
const subtotal = computed(() => rows.value.reduce((sum,r) =>
  sum + (direction.value==='ALL' && !r.income ? -r.cents : r.cents), 0)/100)
const byType = computed(() => {
  const amounts = new Map()
  for (const entry of entries.value) {
    if (entry.income) continue
    const name = entryTypeText(entry.entry_type)
    amounts.set(name, (amounts.get(name) || 0) + entry.cents)
  }
  return [...amounts]
})
const breakdown = computed(() => {
  const groups = new Map()
  for (const r of entries.value) {
    const name = r.month
    if (!groups.has(name)) groups.set(name,{ name, income:0, expense:0 })
    groups.get(name)[r.income?'income':'expense'] += r.cents
  }
  return [...groups.values()]
})
const display = (value) => masked.value ? '••••••' : (value === null || value === undefined ? '—' : moneyText(value))
const title = computed(() => {
  if (!report.value) return '报表详情'
  const r = report.value
  const period = r.period_type === 'YEAR' ? `${r.year} 年度` : `${r.year} 年第 ${r.quarter} 季度`
  return period + (book.value ? '明细账' : '报表')
})

function onVisibleChange(visible) {
  emit('update:modelValue', visible)
}

function restoreFocus() {
  const el = props.triggerEl
  if (el && typeof el.focus === 'function') el.focus()
}

let request = 0
async function load() {
  const id = ++request
  if (!props.reportId && !props.live) return
  loading.value = true
  errorText.value = ''
  try {
    const data = props.live ? await ledgerApi.dashboard({ ...props.live, detail: 1 })
      : await ledgerApi.reportDetail(props.reportId, props.accountId || null)
    if (id !== request) return
    liveAsOf.value = props.live ? data.as_of : ''
    report.value = data
  } catch (e) {
    if (id !== request) return
    report.value = null
    errorText.value = toErrorText(e) || '报表详情加载失败'
  } finally {
    if (id === request) loading.value = false
  }
}

watch(
  () => [props.modelValue, props.reportId],
  async ([visible]) => {
    if (!visible) { request++; return }
    book.value = props.initialBook
    masked.value = false
    month.value = ''
    direction.value = 'ALL'
    limit.value = 30
    report.value = null
    errorText.value = ''
    await load()
  }
)
</script>

<style>
/* el-dialog 被 teleport 到 body，过渡覆盖必须用全局选择器（ADR-184） */
.report-dialog-modal { transition-duration: 260ms !important; }
@media (prefers-reduced-motion: reduce) {
  .report-dialog-modal { transition-duration: 0s !important; }
}
</style>

<style scoped>
.report-detail-table { font-size: 14px; }
.report-detail-table :deep(th.el-table__cell) { font-size: 13px; }
.report-detail-table :deep(td.report-money) { font-size: 15px; font-variant-numeric: tabular-nums; }
.report-toolbar { margin-bottom: 12px; min-height: 0; }
.report-metrics { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.report-metric {
  display: flex; flex-direction: column; gap: 4px; padding: 10px 12px;
  background: var(--glass); border: 1px solid var(--line); border-radius: var(--radius-md);
}
.report-metric b { font-size: 20px; }
.report-metric b.is-strong { font-size: 22px; color: var(--accent-text); }
.report-metric b.is-income, .is-income { color: var(--success); }
.report-metric b.is-expense, .is-expense { color: var(--danger); }
.report-detail-scroll { margin-top: 12px; max-height: 46vh; overflow-y: auto; }
.report-entry-summary { white-space: pre-line; overflow-wrap: anywhere; }
.report-detail-mobile { display: none; }
@media (max-width: 767.98px) {
  .report-detail-table { display: none; }
  .report-detail-mobile { display: block; list-style: none; padding: 0; margin: 0; }
  .report-entry { border-bottom: 1px solid var(--line); padding: 10px 0; }
  .report-entry-meta { display: flex; flex-wrap: wrap; gap: 4px 8px; margin-bottom: 4px; }
  .report-entry-amount { margin-inline-start: auto; }
}
.report-error { display: flex; flex-direction: column; align-items: flex-start; gap: 12px; }
.report-loading { padding: 24px 0; text-align: center; }
@media (min-width: 768px) {
  .report-metrics { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}
</style>
