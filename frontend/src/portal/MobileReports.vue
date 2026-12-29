<template>
  <div class="page mobile-finance">
    <p v-if="failure" class="card" role="alert">{{ failure }} <button @click="refresh">重试</button></p>
    <p v-else-if="!summary" class="card" role="status">正在加载账户…</p>
    <template v-else>
      <div v-if="unavailable" class="card">原账户不可用。<button @click="select(null)">切换至全部账户</button></div>
      <template v-else-if="reportId">
        <p v-if="reportError" class="card" role="alert">{{ reportError }} <button @click="loadDetail">重试</button></p>
        <p v-else-if="!report" class="card" role="status">正在加载报表…</p>
        <template v-else>
          <div class="pair"><h2>{{ periodLabel(report) }} 报表</h2><button @click="toggleMask">{{ maskLabel }}</button></div>
          <section class="card statement">
            <div class="pair">
              <small>{{ report.account_name || selected?.name || '全部账户（含历史账户）' }}</small>
              <router-link v-if="!masked" :to="{ path:'/cyber', state:{ articleTitle:interpretation } }">请赛博解读 ↗</router-link>
            </div>
            <h2>期末结余 {{ money(report.closing_balance) }}</h2>
            <p>期初结余 {{ money(report.opening_balance) }}</p>
            <div class="pair"><span class="gain">收入 {{ money(report.total_income) }}</span><span>支出 {{ money(report.total_expense) }}</span></div>
            <p v-if="report.legacy">旧口径（未重算），请勿与新口径直接比较。</p>
            <p v-if="report.stale">已过期，待重新生成。当前显示上次汇总结果。</p>
          </section>
          <div class="pair"><h2>收支明细</h2><small>{{ details.length }} 笔</small></div>
          <div class="card">
            <LedgerRows v-if="details.length" :rows="details.slice(0,limit)" :masked="masked" group />
            <p v-else class="muted">本期暂无明细</p>
            <button v-if="limit < details.length" @click="limit += 30">加载更多</button>
          </div>
        </template>
      </template>
      <template v-else>
        <div class="pair tools">
          <button class="account-pick" @click="sheet='选择账户'">{{ selected?.name || '全部账户' }} ⌄</button>
          <button @click="sheet='统计说明'">统计说明</button>
          <button v-if="auth.isCommittee && !ledger" @click="sheet='财务管理'">管理</button>
        </div>
        <nav class="segments" aria-label="财务公开">
          <button v-for="[key,name] in views" :key="key" :aria-pressed="view===key" @click="changeView(key)">{{ name }}</button>
        </nav>
        <template v-if="view === 'overview'">
          <section v-if="accounts.length" class="funds card">
            <div class="finance-banner">
              <img class="scene" :src="scenes[theme.current]" alt="" />
              <img class="bank" :src="banks[theme.current]" alt="" />
              <div>{{ selected ? '账户余额' : '账户总余额' }}（元）<button @click="toggleMask">{{ masked ? '显示' : '隐藏' }}</button></div>
              <strong>{{ money(selected ? selected.balance : summary.total_balance) }}</strong>
              <small v-if="summary.as_of">截至 {{ summary.as_of }}</small>
            </div>
            <div class="current">
              <button v-for="[key,name] in directions.slice(1)" :key="key" @click="openMonth(thisMonth,key)">
                本月{{ name }} ›
                <b :class="{gain:key==='INCOME'}">{{ money(monthly(visible,'month_'+key.toLowerCase())) }}</b>
              </button>
            </div>
          </section>
          <p v-else class="card muted">暂无启用账户</p>
          <template v-if="accounts.length">
            <div class="pair">
              <h2>账户明细</h2>
              <button v-if="selected" @click="select(null)">全部账户</button>
              <small v-else>{{ accounts.length }} 个启用账户</small>
            </div>
            <div class="card">
              <button v-for="a in visible" :key="a.id" class="account-row" @click="selected ? changeView('ledger') : select(a.id)">
                <span class="pair"><span>{{ a.name }}</span><b>{{ money(a.balance) }} ›</b></span>
                <span v-if="shares" class="track"><i :style="{width:100*Number(a.balance)/Number(summary.total_balance)+'%'}" /></span>
                <small>{{ a.recent_entries?.length ? '最近变动 '+a.recent_entries[0].occurred_on : '暂无变动' }}</small>
                <small v-if="selected && a.account_no">账号 {{ masked ? '••••••' : a.account_no }}</small>
              </button>
            </div>
            <div class="pair"><h2>最近收支</h2><button @click="openMonth('','')">查看全部 ›</button></div>
            <div class="card">
              <LedgerRows v-if="recent.length" :rows="recent" :masked="masked" />
              <p v-else class="muted">该账户范围内暂无收支</p>
            </div>
            <FinanceTrend v-if="!masked" class="card" :current="current" :account-id="selected?.id" @month="openMonth($event,'')" />
          </template>
        </template>
        <template v-if="ledger">
          <section class="card filters">
            <div class="pair">
              <label class="month-pick">
                {{ month || '全部月份' }} ⌄
                <input aria-label="选择月份" type="month" :value="month" @change="navigate({month:$event.target.value || undefined})" />
              </label>
              <button @click="toggleMask">{{ maskLabel }}</button>
            </div>
            <div class="segments">
              <button v-for="[key,name] in directions" :key="key" :aria-pressed="direction===key" @click="navigate({direction:key || undefined})">{{ name }}</button>
            </div>
            <div class="pair">
              <small><template v-if="net != null">{{ count }} 笔 · 净额 {{ money(net) }}</template></small>
              <button v-if="month || direction" @click="navigate({month:undefined,direction:undefined})">清空筛选</button>
            </div>
          </section>
          <LedgerRows v-if="rows.length" class="card" :rows="rows" :masked="masked" group />
        </template>
        <template v-else>
          <div class="pair"><h2>财务报表</h2><button @click="toggleMask">{{ maskLabel }}</button></div>
          <small v-if="!selected">全部账户报表含历史账户</small>
          <div class="segments periods">
            <button v-for="[key,name] in periods" :key="key" :aria-pressed="period===key" @click="navigate({period:key || undefined})">{{ name }}</button>
          </div>
          <button v-for="r in rows" :key="r.id" class="card report-row" @click="navigate({report_id:String(r.id)},true)">
            <span class="pair"><strong>{{ periodLabel(r) }} ›</strong><small>{{ r.legacy ? '旧口径 ' : '' }}{{ r.stale ? '待更新' : '' }}</small></span>
            <span>期末结余 <b>{{ money(r.closing_balance) }}</b></span>
            <span class="pair"><small>收入 {{ money(r.total_income) }}</small><small>支出 {{ money(r.total_expense) }}</small></span>
          </button>
        </template>
        <div class="end" role="status">
          <button v-if="error" @click="load(true)">{{ error }}，重试</button>
          <span v-else-if="loading">正在加载…</span>
          <span v-else-if="!rows.length">{{ ledger ? '所选条件下暂无收支' : '暂无已生成报表' }}</span>
          <button v-else-if="rows.length<count" @click="load(true)">加载更多</button>
          <span v-else>已显示全部 · 共 {{ count }} {{ ledger ? '笔' : '份' }}</span>
        </div>
      </template>
      <InfoSheet v-if="sheet" :title="sheet" @dismiss="sheet=''">
        <template v-if="sheet==='选择账户'">
          <button v-for="a in [{id:null,name:'全部账户'},...accounts]" :key="a.id || 'all'" class="account-row"
                  :aria-pressed="(selected?.id ?? null)===a.id" @click="sheet='';select(a.id)">
            {{ a.name }} {{ (selected?.id ?? null)===a.id ? '✓' : '' }}
          </button>
        </template>
        <template v-else-if="sheet==='统计说明'">
          <p>余额和收支只统计启用账户。色条表示余额占比，本月按自然月统计。净额为所选范围内的收入减支出。</p>
          <p>季报和年报在周期结束后生成。全部账户报表包含历史账户，期末结余为期初结余加收入、减支出。旧口径和待更新报表请单独核对。</p>
        </template>
        <FinanceManage v-else-if="auth.isCommittee" :current="current" @generated="sheet='';refresh()" />
      </InfoSheet>
    </template>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useThemeStore } from '@/theme/store'
import { useAuthStore } from '@/stores/auth'
import InfoSheet from './parts/InfoSheet.vue'
import LedgerRows from './parts/LedgerRows.vue'
import FinanceManage from './parts/FinanceManage.vue'
import FinanceTrend from './parts/FinanceTrend.vue'
import { monthly, periodLabel } from './parts/financeMobile'
import { useMobileFinance } from './parts/useMobileFinance'
import bento from '../../../miniprogram/static/me/bento.jpg'
import neon from '../../../miniprogram/static/me/neon.jpg'
import terminal from '../../../miniprogram/static/me/terminal.jpg'
import bentoBank from '../../../miniprogram/static/dashboard/bento-bank.svg'
import neonBank from '../../../miniprogram/static/dashboard/neon-bank.svg'
import terminalBank from '../../../miniprogram/static/dashboard/terminal-bank.svg'

const theme = useThemeStore()
const auth = useAuthStore()
const scenes = { bento, neon, terminal }
const banks = { bento:bentoBank, neon:neonBank, terminal:terminalBank }
const views = [['overview','概览'],['ledger','收支明细'],['reports','财务报表']]
const directions = [['','全部'],['INCOME','收入'],['EXPENSE','支出']]
const periods = [['','全部'],['QUARTER','季报'],['YEAR','年报']]
const sheet = ref('')
const { view, ledger, reportId, masked, money, month, direction, period, summary, failure, accounts, selected,
  visible, recent, unavailable, rows, count, net, loading, error, report, limit, details, reportError,
  navigate, changeView, toggleMask, select, refresh, load, loadDetail } = useMobileFinance()
const maskLabel = computed(() => masked.value ? '显示金额' : '隐藏金额')
const thisMonth = computed(() => (summary.value?.as_of || new Date().toISOString()).slice(0,7))
const current = computed(() => Number(thisMonth.value.slice(0,4)))
const shares = computed(() => !masked.value && !selected.value && Number(summary.value.total_balance)>0 && accounts.value.every(a => Number(a.balance)>=0))
const interpretation = computed(() => (report.value.account_name || selected.value?.name || '全部账户') +
  periodLabel(report.value) + '，收入 ' + report.value.total_income + ' 元，支出 ' + report.value.total_expense + ' 元')
function openMonth(value,key) {
  changeView('ledger',{ month:value || undefined, direction:key || undefined })
}
</script>
<style>
.mobile-finance { color:var(--text); font-size:14px; line-height:1.55; overflow-wrap:anywhere; font-variant-numeric:tabular-nums }
.mobile-finance :is(button,input,select) { font:inherit; border:0; color:var(--accent-text); background:none; padding:0; cursor:pointer; min-height:40px; min-width:0 }
.mobile-finance :is(select,input) { background:var(--surface); padding:0 6px; border:1px solid var(--line); border-radius:var(--radius-btn); max-width:60% }
.mobile-finance a { color:var(--accent-text); text-decoration:none }
.mobile-finance .pair { display:flex; align-items:center; justify-content:space-between; gap:8px; min-height:40px }
.mobile-finance .pair button { flex:none }
.mobile-finance .pair .account-pick { flex:0 1 auto; background:var(--tint); padding:0 12px; border-radius:var(--radius-btn); margin-right:auto }
.mobile-finance .tools { margin-bottom:10px }
.mobile-finance h2 { font-size:16px; margin:0 }
.mobile-finance small { color:var(--muted); font-size:12px }
.mobile-finance .segments { display:flex; background:var(--tint); border-radius:var(--radius-btn); padding:4px; gap:3px; margin-bottom:12px }
.mobile-finance .segments button { flex:1; color:var(--muted); min-height:44px; font-weight:600; border-radius:var(--radius-btn) }
.mobile-finance .segments [aria-pressed=true] { background:var(--surface); color:var(--accent-text); font-weight:650; box-shadow:var(--panel-shadow) }
.mobile-finance .periods { margin-top:8px }
html .portal-shell .mobile-finance .card { display:block; box-sizing:border-box; width:100%; margin:0 0 12px; padding:3px 14px; background:var(--panel-bg); border:1px solid var(--panel-edge); border-radius:var(--panel-radius); box-shadow:var(--panel-shadow) }
html .portal-shell .mobile-finance .funds { padding:0; overflow:hidden; background:var(--tint) }
.finance-banner { position:relative; isolation:isolate; display:flex; flex-direction:column; justify-content:center; box-sizing:border-box; min-height:clamp(112px,33vw,164px); padding:10px 23% 10px 26%; font-size:13px; background:var(--surface) }
.finance-banner .scene,.finance-banner .bank { position:absolute; pointer-events:none; z-index:-1 }
.finance-banner .scene { inset:0; width:100%; height:100%; object-fit:cover; mask-image:linear-gradient(90deg,transparent 46%,black 84%) }
.finance-banner .bank { left:1.5%; width:23%; height:86%; top:7%; object-fit:contain }
.finance-banner strong { font-size:clamp(19px,5.6vw,28px); line-height:1.45; word-break:break-all }
.finance-banner button { padding:0 6px }
.finance-banner small { color:inherit }
.mobile-finance .current { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px; padding:12px 15px; border-top:1px solid var(--line) }
.mobile-finance .current button { text-align:left; color:var(--text); font-size:13px }
.mobile-finance .current button:last-child { text-align:right }
.mobile-finance .current b { display:block; font-size:16px }
.mobile-finance .gain { color:var(--success) }
.mobile-finance .account-row { display:block; width:100%; text-align:left; padding:10px 0; color:var(--text) }
.mobile-finance .account-row + .account-row { border-top:1px solid var(--line) }
.mobile-finance .account-row .pair { min-height:26px }
.mobile-finance .account-row small { display:block }
.mobile-finance .track { display:block; height:5px; background:var(--tint); border-radius:4px; margin:6px 0 }
.mobile-finance .track i { display:block; height:100%; background:var(--accent); border-radius:inherit }
.mobile-finance .report-row { color:var(--text); text-align:left }
.mobile-finance .report-row strong,.mobile-finance .report-row b { font-size:16px }
.mobile-finance .statement h2 { font-size:19px }
.mobile-finance .filters .segments { margin:10px 0 0 }
.mobile-finance .month-pick { position:relative; display:flex; align-items:center; min-height:44px; color:var(--accent-text) }
.mobile-finance .month-pick:focus-within { outline:2px solid var(--accent) }
.mobile-finance .month-pick input { position:absolute; inset:0; width:100%; max-width:none; opacity:0 }
.mobile-finance .month-pick input::-webkit-calendar-picker-indicator { position:absolute; inset:0; width:100%; height:100% }
.mobile-finance .end { text-align:center; color:var(--muted); padding:12px 0 22px; font-size:13px }
html[data-theme=terminal] .mobile-finance .segments [aria-pressed=true] { background:var(--accent); color:var(--on-accent) }
html[data-theme=neon] .portal-shell .mobile-finance .card { background:linear-gradient(116deg,#192a41f5,#161f36f5) }
html[data-theme=neon] .portal-shell .mobile-finance .funds { background:linear-gradient(115deg,#133754,#1c2c50 55%,#3b2458) }
html[data-theme=bento] .portal-shell .mobile-finance .funds { background:linear-gradient(118deg,#eeedff,#e4ecff 65%,#f4e4ff) }
.mobile-finance .finance-banner { background:var(--bg) }
@media (max-width:355px) {
  .mobile-finance .finance-banner { padding-right:13% }
}
</style>
