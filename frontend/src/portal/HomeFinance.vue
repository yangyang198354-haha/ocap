<template>
  <div class="finance" :class="{ compact: !expanded }" @click.stop>
    <p v-if="failed" role="status">账户加载失败，<button class="retry" @click="loadSummary">重试</button></p>
    <p v-else-if="!summary" class="muted" role="status">正在加载账户…</p>
    <template v-else>
      <div class="line caption">
        <span>账户总余额（元）</span>
        <span v-if="summary.as_of">截至 {{ summary.as_of }}</span>
      </div>
      <router-link v-if="mobile" class="total" to="/reports?account_id=all">¥{{ money(summary.total_balance) }}</router-link>
      <div v-else class="total">¥{{ money(summary.total_balance) }}</div>
      <p v-if="!details" class="muted">{{ mobile ? '点击查看全部收支' : '明细请查看财务报表' }}</p>
      <p v-else-if="!accounts.length" class="muted">暂无账户</p>
      <template v-else>
        <div class="line composition">
          <strong>账户构成</strong>
          <button v-if="mobile" class="more" :aria-expanded="expanded" @click="toggleAccounts">
            {{ expanded ? '收起 ⌃' : accounts.length + ' 个账户 ⌄' }}
          </button>
          <button v-else-if="hasNumbers" class="caption" :aria-expanded="showNumbers" @click="showNumbers = !showNumbers">
            {{ showNumbers ? '收起账号' : accounts.length + ' 个账户 ⌄' }}
          </button>
          <small v-else>{{ accounts.length }} 个账户</small>
        </div>
        <div v-if="canShowShares" class="track" @mouseleave="highlight = null">
          <router-link v-for="account in segments" :key="account.id" :to="report(account.id)"
            :title="account.hint" :aria-label="account.hint" tabindex="-1"
            :style="{ background: account.color, flex: account.share }"
            :class="{ dim: highlight != null && highlight !== account.id }"
            @mouseenter="highlight = account.id" />
        </div>
        <div v-if="mobile && canShowShares" class="legend">
          <router-link v-for="a in segments" :key="a.id" :to="report(a.id)">
            <i :style="{ background:a.color }" />{{ a.name }} {{ percent(a.share) }}
          </router-link>
        </div>
        <div class="accounts" @mouseleave="highlight = null">
          <router-link v-for="account in accounts" :key="account.id" class="home-account-row"
            :to="report(account.id)" :title="account.hint" :class="{ lit: highlight === account.id }"
            @mouseenter="highlight = account.id" @focus="highlight = account.id" @blur="highlight = null">
            <i :style="{ background: account.color }" />
            <span>{{ account.name }}<small v-if="account.account_no" v-show="mobile ? expanded : showNumbers" class="home-account-number">{{ account.account_no }}</small></span>
            <small>{{ canShowShares ? percent(account.share) : '' }}</small>
            <b class="home-account-balance">¥{{ money(account.balance) }}</b><em aria-hidden="true">›</em>
          </router-link>
        </div>

        <div class="line rule">
          <strong>收支概览</strong>
          <div class="period" role="group" aria-label="统计周期">
            <button :aria-pressed="!yearly" @click="yearly = false">本月</button>
            <button :aria-pressed="yearly" @click="yearly = true; loadAnnual()">本年</button>
          </div>
        </div>
        <p v-if="mobile && !yearly && totals && !totals.income && !totals.expense" class="inactive">
          本月暂无收支{{ recent.length ? '，最近一笔交易发生于 ' + recent[0].occurred_on : '' }}。
        </p>
        <div v-else-if="totals" class="cash" aria-live="polite">
          <div><small>{{ mobile && !yearly ? '本月收入' : '收入' }}</small><b class="gain">{{ signed(totals.income) }}</b></div>
          <div><small>{{ mobile && !yearly ? '本月支出' : '支出' }}</small><b class="loss">{{ signed(-totals.expense) }}</b></div>
          <div><small>结余</small><b>{{ signed(totals.income - totals.expense) }}</b></div>
        </div>
        <div v-else class="cash-status" role="status">
          <span v-if="yearly && annualLoading">正在加载年度收支…</span>
          <button v-else class="retry" @click="yearly ? loadAnnual() : loadSummary()">收支加载失败，重试</button>
        </div>

        <div class="tabs line">
          <div role="group" aria-label="收支明细">
            <button :aria-pressed="!breakdown" @click="breakdown = false">最近收支</button>
            <button :aria-pressed="breakdown" @click="breakdown = true; loadAnnual()">年度支出去向</button>
          </div>
          <small v-if="breakdown">{{ year }} 年</small>
          <router-link v-else :to="mobile ? '/reports?account_id=all&view=ledger' : '/reports'">查看全部 ›</router-link>
        </div>
        <div :key="breakdown" class="activity">
          <template v-if="!breakdown">
            <p v-if="!recent.length" class="muted">暂无收支记录</p>
            <router-link v-for="entry in recent" :key="entry.id" class="entry" :to="report(entry.accountId)"
              :title="[entry.occurred_on, entry.accountName, entry.summary].filter(Boolean).join(' · ')">
              <small>{{ entry.occurred_on.slice(5).replace('-', '/') }}</small>
              <span>{{ entry.summary || entry.accountName }}</span>
              <b :class="entry.direction === 'INCOME' ? 'gain' : 'loss'">{{ signed(entry.cents) }}</b>
            </router-link>
          </template>
          <span v-else-if="annualLoading" role="status">正在加载年度支出…</span>
          <button v-else-if="!annual" class="retry" @click="loadAnnual">年度支出加载失败，重试</button>
          <p v-else-if="!categories.length" class="muted">本年暂无支出</p>
          <template v-else>
            <div v-for="part in categories" :key="part.type" class="category">
              <span :title="part.label">{{ part.label }}</span>
              <div><i :style="{ width: part.share + '%' }" /></div>
              <small>{{ percent(part.share) }}</small><b>¥{{ money(part.amount) }}</b>
            </div>
          </template>
        </div>

      </template>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { accountColor } from './accountColor'
import { accountApi, ledgerApi } from '@/shared/api'

const props = defineProps({ details: Boolean, mobile: Boolean })
const summary = ref(null)
const failed = ref(false)
const annual = ref(null)
const annualLoading = ref(false)
const yearly = ref(false)
const breakdown = ref(false)
const highlight = ref(null)
const showNumbers = ref(false)
const expanded = ref(false)
function toggleAccounts() {
  expanded.value = !expanded.value
  if (!expanded.value) yearly.value = false
}
const report = account_id => ({ path: '/reports', query: { account_id } })
const year = computed(() => summary.value?.as_of ? Number(summary.value.as_of.slice(0, 4)) : undefined)
const labels = { REIMBURSEMENT: '报销', SETTLEMENT: '核销', ADVANCE: '备用金' }
const formatter = new Intl.NumberFormat('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const money = value => formatter.format(value)
// 金额以分汇总、相减，避免小额收支出现浮点尾差。
const cents = value => Math.round(Number(value) * 100)
const signed = value => (value > 0 ? '+' : value < 0 ? '−' : '') + money(Math.abs(value) / 100)
const percent = share => share > 0 && share < 1 ? '<1%' : Math.round(share) + '%'

const rows = computed(() => props.details ? summary.value?.accounts || [] : [])
const hasNumbers = computed(() => rows.value.some(a => a.account_no))
const canShowShares = computed(() => Number(summary.value?.total_balance) > 0 && rows.value.every(a => Number(a.balance) >= 0))
const accounts = computed(() => rows.value.map((a, i) => {
  const share = canShowShares.value ? 100 * Number(a.balance) / Number(summary.value.total_balance) : 0
  const hint = [a.name, a.account_no, canShowShares.value && share.toFixed(2) + '%', '¥' + money(a.balance)].filter(Boolean).join(' · ')
  return { ...a, share, hint, color: accountColor(i) }
}))
const segments = computed(() => accounts.value.filter(a => a.share > 0))
const recent = computed(() => rows.value.flatMap(a => (a.recent_entries || []).map(entry => ({
  ...entry, accountId: a.id, accountName: a.name,
  cents: cents(entry.amount) * (entry.direction === 'INCOME' ? 1 : -1)
}))).sort((a, b) => b.occurred_on.localeCompare(a.occurred_on) || b.id - a.id).slice(0, 3))

const totals = computed(() => {
  if (yearly.value) {
    if (!annual.value) return null
    return { income: cents(annual.value.total_income), expense: cents(annual.value.total_expense) }
  }
  if (rows.value.some(a => a.month_income == null || a.month_expense == null)) return null
  return rows.value.reduce((sum, a) => ({
    income: sum.income + cents(a.month_income),
    expense: sum.expense + cents(a.month_expense)
  }), { income: 0, expense: 0 })
})
const categories = computed(() => {
  const total = Number(annual.value?.total_expense)
  if (!(total > 0)) return []
  return annual.value.expenses.map(part => ({
    ...part, label: labels[part.type] || part.type || '其他', share: 100 * Number(part.amount) / total
  })).sort((a, b) => b.share - a.share)
})

async function loadSummary() {
  failed.value = false
  try {
    const data = await accountApi.summary(props.details
      ? { status: 'ENABLED', recent: 3, monthly: 1 }
      : { status: 'ENABLED', recent: 0 })
    if (data?.total_balance == null || !Array.isArray(data.accounts)) throw new Error('账户汇总数据不完整')
    summary.value = data
  } catch {
    failed.value = true
  }
}

// 两个切换区共用年度汇总，不请求全年逐笔流水。
async function loadAnnual() {
  if (!props.details || annual.value || annualLoading.value) return
  annualLoading.value = true
  try {
    const data = await ledgerApi.dashboard({ year: year.value })
    if (data?.total_income != null && data.total_expense != null && Array.isArray(data.expenses)) annual.value = data
  } catch {
    annual.value = null
  } finally {
    annualLoading.value = false
  }
}

onMounted(loadSummary)
</script>

<style scoped>
.finance { cursor: default; font-size: 14px; line-height: 1.45; font-variant-numeric: tabular-nums; container-type: inline-size; }
.finance .line { display: flex; align-items: center; justify-content: space-between; gap: 4px; }
.finance .caption, .finance small, .finance em { color: var(--muted); font-size: 12px; font-style: normal; }
.finance .total { display:block; font-weight: 750; color: var(--accent-text); font-size: clamp(28px,8.6cqi,36px); letter-spacing: -.03em; line-height: 1.22; margin: 3px 0 15px; }
.finance .track { display: flex; height: 12px; gap: 3px; overflow: hidden; border-radius: var(--radius-sm); margin: 9px 0 7px; }
.finance a { color: inherit; text-decoration: none; transition: opacity .15s,background .15s; }
.finance .accounts a.home-account-row, .finance .entry, .finance .category { display: grid; align-items: center; gap: 8px; grid-template-columns: 9px minmax(0,1fr) 34px minmax(86px,auto) 6px; min-height: 29px; font-size: 13px; border-radius: 6px; }
.finance .home-account-row i { height: 9px; border-radius: 3px; }
.finance b { font-weight: 600; text-align: right; }
.finance .home-account-row:is(.lit,:hover), .finance .entry:hover { background: var(--tint); color: var(--accent-text); }
.finance .rule { margin: 11px 0 8px; padding-top: 12px; border-top: 1px solid var(--line); }
.finance .period { display: flex; padding: 3px; border-radius: var(--radius-sm); background: var(--tint); }
.finance button { cursor: pointer; border: none; background: none; box-shadow: none; padding: 0; min-height: 0; color: var(--muted); font: inherit; }
.finance .period button { font-size: 12px; padding: 3px 12px; border-radius: calc(var(--radius-sm) - 2px); }
.finance .period [aria-pressed=true] { background: var(--surface); color: var(--accent-text); font-weight: 700; box-shadow: var(--shadow-rest); }
.finance .cash { display: grid; grid-template-columns: repeat(3,1fr); margin: 7px 0 14px; }
.finance .cash>div { display: grid; gap: 3px; text-align: center; border-left: 1px solid var(--line); }
.finance .cash>div:first-child { border: 0; text-align: left; }
.finance .cash>div:last-child { text-align: right; }
.finance .cash b { text-align: inherit; font-size: clamp(12px,4cqi,17px); letter-spacing: -.025em; font-weight: 700; }
.finance .gain { color: var(--success); }
.finance .loss { color: var(--expense-color); }
.finance .tabs { border-top: 1px solid var(--line); padding: 12px 0 5px; }
.finance .tabs>div { display: flex; gap: 16px; }
.finance .tabs button { font-weight: 500; position: relative; padding-bottom: 5px; }
.finance .tabs button[aria-pressed=true] { font-weight: 700; color: var(--text); }
.finance .tabs button[aria-pressed=true]:after { content: ''; position: absolute; bottom: 0; left: calc(50% - 13px); width: 26px; height: 3px; border-radius: 5px; background: var(--accent); }
.finance .tabs a { font-size: 12px; color: var(--muted); }
.finance .tabs a:hover, .finance button:hover { color: var(--accent-text); }
.finance .entry { grid-template-columns: 42px minmax(0,1fr) auto; min-height: 32px; }
.finance .category { grid-template-columns: minmax(0,1.3fr) 1fr 32px auto; min-height: 24px; font-size: 12px; }
.finance .category div { background: var(--tint); border-radius: 8px; overflow: hidden; }
.finance .category i { display: block; height: 7px; background: var(--accent); border-radius: 8px; }
.finance .category small { text-align: right; }

.finance .track .dim { opacity: .38; }
.finance .home-account-number { display: block; overflow-wrap: anywhere; }
.finance .cash-status { min-height: 50px; color: var(--muted); }
.finance .activity { height: 96px; overflow: auto; scrollbar-width: thin; }
.finance .category span, .finance .entry span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.finance .accounts { max-height: 174px; overflow: auto; scrollbar-width: thin; }
.finance .accounts a:focus-visible, .finance .track a:focus-visible, .finance .entry:focus-visible { outline: 2px solid var(--accent-text); outline-offset: -2px; }
.finance .retry, .finance button.caption:hover { color: var(--accent-text); }
.finance .cash>div { min-width: 0; }
.finance .cash b { overflow-wrap: anywhere; }
.finance .more { display:none }
@media(max-width:767.98px) {
  .finance { display:flex; flex-direction:column }
  .finance .total { margin-bottom:8px }
  .finance .more { display:block; color:var(--accent-text); min-height:44px }
  .finance .composition,.finance .track,.finance .legend,.finance .accounts { order:1 }
  .finance .tabs,.finance .activity { order:2 }
  .finance .legend { display:flex; gap:4px 12px; flex-wrap:wrap; font-size:12px; color:var(--muted); margin-bottom:10px }
  .finance .legend a { overflow-wrap:anywhere; padding-block:4px }
  .finance .legend i { display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:4px }
  .finance .track { height:8px; margin:0 0 5px }
  .finance.compact .accounts,.finance.compact .rule { display:none }
  .finance.compact .cash { grid-template-columns:repeat(2,minmax(0,1fr)); margin-bottom:0 }
  .finance.compact .cash > div:nth-child(2) { text-align:right; border:0 }
  .finance.compact .cash > div:last-child { display:none }
  .finance .activity { height:auto }
  .finance .inactive { font-size:13px; color:var(--muted) }
  .finance .activity:has(.entry) { border-top:1px solid var(--line) }
  .finance .entry,.finance .accounts a.home-account-row,.finance .period button { min-height:40px }
}
@container (max-width: 310px) {
  .finance .cash b { font-size: 11px; }
  .finance .accounts a.home-account-row, .finance .entry { font-size: 12px; gap: 4px; }
  .finance .tabs>div { gap: 9px; }
  .finance .tabs button { font-size: 13px; }
}
@container (max-width: 280px) {
  .finance .cash { grid-template-columns: 1fr; gap: 4px; }
  .finance .cash>div { display: flex; justify-content: space-between; border: 0; }
  .finance .cash b { font-size: 13px; }
}
</style>
