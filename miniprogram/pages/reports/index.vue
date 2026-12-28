<template>
  <ThemeRoot>
    <view class="wb">
      <view class="ui-between ui-section">
        <button class="wb-button small" @click="sheet='account'">{{ selected?.name || '全部账户' }} ⌄</button>
        <view class="ui-row">
          <view class="ui-inline" @click="sheet='info'">统计说明</view>
          <view v-if="auth.isCommittee && !ledger" class="ui-inline" @click="issue='';sheet='manage'">管理</view>
        </view>
      </view>
      <UiState v-if="busy || failure" :loading="busy" :error="failure" @retry="refresh" />
      <template v-else>
        <view v-if="ledger" class="wb-card">
          <view class="ui-between">
            <picker mode="date" fields="month" :value="month || today" @change="changeMonth($event.detail.value)">
              <view class="ui-inline">{{ month || '全部月份' }} ⌄</view>
            </picker>
            <view class="ui-inline" @click="toggleMask">{{ masked ? '显示金额' : '隐藏金额' }}</view>
          </view>
          <view class="ui-segments">
            <button v-for="(name,i) in ['全部','收入','支出']" :key="name" :class="{active:filter===i}" @click="choose(i)">{{ name }}</button>
          </view>
          <view class="ui-between">
            <text v-if="meta.net != null" class="wb-note">{{ total }} 笔 · 净额 {{ money(meta.net) }}</text>
            <view v-if="month || filter" class="ui-inline" @click="clear">清空筛选</view>
          </view>
        </view>
        <template v-else>
          <view v-if="accounts.length" class="wb-hero finance-hero funds">
            <view class="finance-banner">
              <image class="finance-scene" :src="'/static/me/' + theme.current + '.jpg'" mode="widthFix" aria-hidden="true" />
              <view class="finance-shade" aria-hidden="true" />
              <image class="finance-art" aria-hidden="true" mode="aspectFit" :src="'/static/dashboard/'+theme.current+'-bank.svg'" />
              <view class="ui-row">
                <text>{{ selected ? '账户余额' : '账户总余额' }}（元）</text>
                <view class="ui-inline" @click="toggleMask">{{ masked ? '显示' : '隐藏' }}</view>
              </view>
              <view class="ui-number balance">{{ money(selected ? selected.balance : summary.total_balance) }}</view>
              <view class="wb-note">截至 {{ summary.as_of || today }}</view>
            </view>
            <view class="ui-between current">
              <view>本月收入<view class="ui-number">{{ monthly('month_income') }}</view></view>
              <view>本月支出<view class="ui-number">{{ monthly('month_expense') }}</view></view>
            </view>
          </view>
          <UiState v-else message="暂无启用账户" />
          <template v-if="accounts.length">
            <view class="ui-between ui-section">
              <text class="wb-title">账户明细</text>
              <view v-if="selected" class="ui-inline" @click="select(null)">全部账户</view>
              <text v-else class="wb-note">{{ accounts.length }} 个启用账户</text>
            </view>
            <view class="wb-card">
              <view v-for="a in visible" :key="a.id" class="ui-item" @click="select(a.id)">
                <view class="ui-grow">
                  <view class="ui-between"><text>{{ a.name }}</text><text class="ui-number">{{ money(a.balance) }}</text></view>
                  <view v-if="!masked && !selected && ratioBase" class="ui-track"><view class="ui-fill" :style="{width:100*cents(a.balance)/ratioBase+'%'}" /></view>
                  <view class="wb-note">{{ a.recent_entries?.length ? '最近变动 '+a.recent_entries[0].occurred_on : '暂无变动' }}</view>
                  <view v-if="selected && a.account_no" class="wb-note">账号 {{ masked ? '••••••' : a.account_no }}</view>
                </view>
              </view>
            </view>
            <view class="ui-between ui-section">
              <text class="wb-title">最近收支</text>
              <view class="ui-inline" @click="openFlow">查看全部 ›</view>
            </view>
            <view class="wb-card">
              <LedgerRows v-if="recent.length" :rows="recent" :masked="masked" />
              <UiState v-else message="该账户范围内暂无收支" />
            </view>
          </template>
          <view class="ui-row ui-section"><text class="wb-title">财务报表</text></view>
          <view class="ui-segments">
            <button v-for="(name,i) in ['全部','季报','年报']" :key="name" :class="{active:filter===i}" @click="choose(i)">{{ name }}</button>
          </view>
        </template>
        <view v-if="ledger && items.length" class="wb-card"><LedgerRows :rows="items" :masked="masked" group /></view>
        <template v-if="!ledger">
          <view v-for="row in items" :key="row.id" class="wb-card report-row" @click="open(row)">
            <view class="ui-between">
              <text class="wb-title">{{ label(row) }} ›</text>
              <text v-if="row.legacy" class="wb-tag PENDING">旧口径</text>
              <text v-if="row.stale" class="wb-tag PENDING">待更新</text>
            </view>
            <view class="ui-label">期末结余 <text class="ui-number">{{ money(row.closing_balance) }}</text></view>
            <view class="ui-between wb-note"><text>收入 {{ money(row.total_income) }}</text><text>支出 {{ money(row.total_expense) }}</text></view>
          </view>
        </template>
        <UiState v-if="loading || error || !items.length" :loading="loading" :error="error"
          :message="ledger ? '所选条件下暂无收支' : '暂无已生成报表'" @retry="retry" />
        <button v-else-if="more" class="wb-button small" @click="next">加载更多</button>
        <view v-else class="ui-state">已显示全部 · 共 {{ total }} {{ ledger ? '笔' : '份' }}</view>
      </template>
      <UiSheet v-if="sheet" :title="titles[sheet]" :busy="generating" @close="sheet=''">
        <template v-if="sheet==='account'">
          <view class="ui-item" @click="select(null)">全部账户 {{ !selected ? '✓' : '' }}</view>
          <view v-for="a in accounts" :key="a.id" class="ui-item" @click="select(a.id)">{{ a.name }} {{ selected?.id===a.id ? '✓' : '' }}</view>
        </template>
        <view v-if="sheet==='info'" class="ui-help">
          余额和收支仅统计启用账户，色条表示各账户余额占比。本月按自然月计算。净额为所选范围内的收入减支出。
          季报和年报在周期结束后生成，全部账户报表保留历史账户。期末结余为期初结余加收入、减支出。旧口径及待更新报表请单独核对。
        </view>
        <template v-if="auth.isCommittee && sheet==='manage'">
          <button class="wb-button" @click="sheet='period'">重新生成报表</button>
          <view class="ui-item" @click="history">历史支出导入 ›</view>
        </template>
        <template v-if="auth.isCommittee && (sheet==='period' || sheet==='generate')">
          <template v-if="sheet==='period'">
            <view class="ui-segments"><button v-for="(name,i) in ['季度','年度']" :key="name" :class="{active:annual===i}" @click="annual=i">{{ name }}</button></view>
            <picker mode="date" fields="year" :value="year" @change="year=$event.detail.value"><view class="wb-field">{{ year }} 年 ⌄</view></picker>
            <picker v-if="!annual" :range="[1,2,3,4]" :value="quarter-1" @change="quarter=Number($event.detail.value)+1"><view class="wb-field">第 {{ quarter }} 季度 ⌄</view></picker>
          </template>
          <view v-else class="ui-label">{{ label(generation) }}</view>
          <view class="ui-help">按全部账户重新汇总已结束的周期，更新报表，保留原始流水。</view>
          <view v-if="issue" class="ui-error">{{ issue }}</view>
          <button v-if="sheet==='period'" class="wb-button main" @click="confirmPeriod">下一步</button>
          <button v-else class="wb-button main" :disabled="generating" @click="generate">{{ generating ? '正在生成…' : '确认生成' }}</button>
        </template>
      </UiSheet>
    </view>
  </ThemeRoot>
</template>
<script setup>
import { computed, ref } from 'vue'
import { onLoad, onPullDownRefresh, onReachBottom } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import UiState from '@/components/UiState.vue'
import UiSheet from '@/components/UiSheet.vue'
import LedgerRows from './LedgerRows.vue'
import { api } from '@/utils/api'
import { useAuthStore } from '@/store/auth'
import { useThemeStore } from '@/store/theme'
import { useMobileList } from '@/utils/mobileList'
import { cash, cents, localDate, toast } from '@/utils/workbench'

const auth = useAuthStore(), theme = useThemeStore(), today = localDate()
const summary = ref({}), accountId = ref(null), busy = ref(false), failure = ref('')
const sheet = ref(''), ledger = ref(false), filter = ref(0), month = ref(''), masked = ref(false)
const titles = { account:'选择账户', info:'统计说明', manage:'财务管理', period:'重新生成报表', generate:'确认重新生成' }
const accounts = computed(() => summary.value.accounts || [])
const selected = computed(() => accounts.value.find(a => a.id === accountId.value))
const visible = computed(() => selected.value ? [selected.value] : accounts.value)
const ratioBase = computed(() => accounts.value.every(a => cents(a.balance)>=0) ? cents(summary.value.total_balance) : 0)
const recent = computed(() => visible.value.flatMap(a => (a.recent_entries || []).map(r => ({...r,account_name:a.name})))
  .sort((a,b) => b.occurred_on.localeCompare(a.occurred_on) || b.id-a.id).slice(0,3))
const money = v => masked.value ? '••••••' : cash(v)
const monthly = key => money(visible.value.every(a => a[key]!=null) ? (visible.value.reduce((s,a)=>s+cents(a[key]),0)/100).toFixed(2) : null)
const label = r => r.period_type==='YEAR' ? r.year+' 年度' : r.year+' 年第 '+r.quarter+' 季度'
const scope = () => accountId.value ? '&account_id='+accountId.value : ''
const openFlow = () => uni.navigateTo({url:'/pages/reports/index?view=ledger'+scope()+'&masked='+Number(masked.value)})
const open = row => uni.navigateTo({url:'/pages/reports/detail?id='+row.id+scope()+'&masked='+Number(masked.value)})
function toggleMask() { masked.value = !masked.value }
function history() { sheet.value=''; uni.navigateTo({url:'/pages/finance/index?kind=history'}) }
const { items, total, meta, more, error, loading, next, reset, retry } = useMobileList(params => {
  if (accountId.value) params.account_id = accountId.value
  if (ledger.value) {
    if (month.value) params.month = month.value
    if (filter.value) params.direction = filter.value===1 ? 'INCOME' : 'EXPENSE'
    return api.entries(params)
  }
  if (filter.value) params.period_type = filter.value===1 ? 'QUARTER' : 'YEAR'
  return api.reports(params)
})
function select(id) { sheet.value=''; if (accountId.value!==id) { accountId.value=id; reset() } }
function choose(i) { if (filter.value!==i) { filter.value=i; reset() } }
function changeMonth(value) { month.value=value; reset() }
function clear() { filter.value=0; changeMonth('') }
async function refresh() {
  if (busy.value) return
  busy.value=true
  failure.value=''
  try {
    summary.value=await api.accounts({status:'ENABLED',recent:3,monthly:1})
    if (accountId.value && !selected.value) { accountId.value=null; toast('原账户不可用，已切换为全部账户') }
    await reset()
  } catch (e) { failure.value=e.message || '账户加载失败' }
  finally { busy.value=false }
}
const year=ref(String(new Date().getFullYear())), quarter=ref(1), annual=ref(0), generating=ref(false), issue=ref('')
const generation=computed(()=>({year:Number(year.value),period_type:annual.value?'YEAR':'QUARTER',...(!annual.value ? {quarter:quarter.value} : {})}))
function confirmPeriod() {
  issue.value=''
  if (new Date(Number(year.value),annual.value ? 12 : quarter.value*3,1)>new Date()) { issue.value='请选择已经结束的周期'; return }
  sheet.value='generate'
}
async function generate() {
  if (generating.value || !auth.isCommittee) return
  generating.value=true
  issue.value=''
  try {
    await api.generateReport(generation.value)
    sheet.value=''
    filter.value=0
    await reset()
    toast('报表已生成')
  } catch (e) { issue.value=e.message || '生成失败，请重试' }
  finally { generating.value=false }
}
onLoad(query => {
  ledger.value=query?.view==='ledger'
  if (ledger.value) uni.setNavigationBarTitle?.({title:'全部收支'})
  masked.value=query?.masked==='1'
  accountId.value=Number(query?.account_id)||null
  auth.fetchMe().catch(()=>null)
  return refresh()
})
onPullDownRefresh(async()=>{ try { await refresh() } finally { uni.stopPullDownRefresh() } })
onReachBottom(()=>{ if (!busy.value && !sheet.value && !error.value) return next() })
</script>
<style scoped>
.funds .ui-row {gap:4px;font-size:var(--ui-note)}
.balance {font-size:clamp(19px,5.6vw,28px);line-height:1.45;white-space:normal;word-break:break-all}
.current {padding:12px var(--ui-inset);border-top:1px solid var(--line);font-size:13px;flex-wrap:wrap}
.current .ui-number {font-size:16px;margin-top:4px;white-space:normal;word-break:break-all}
</style>
