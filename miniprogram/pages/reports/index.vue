<template>
  <ThemeRoot>
    <view class="page-head"><view class="page-title">财务报表</view></view>
    <view class="card">
      <view class="title">周期与筛选</view>
      <button v-if="auth.isCommittee" class="btn btn--compact btn--secondary mt-16" @click="openHistory">历史支出导入</button>
      <view class="muted">季度/年度报表在周期结束后由系统自动生成，业委会成员可手动重新生成；所有用户可查看。</view>
      <view class="row mt-16">
        <button v-for="filter in filters" :key="filter.value" class="btn btn--compact"
          :class="{ 'btn--secondary': period !== filter.value }" @click="filterPeriod(filter.value)">{{ filter.label }}</button>
      </view>
      <view v-if="auth.isCommittee" class="row mt-16">
        <picker :range="['季度', '年度']" @change="generation.period_type = Number($event.detail.value) ? 'YEAR' : 'QUARTER'">
          <view class="field">{{ generation.period_type === 'YEAR' ? '年度' : '季度' }}</view>
        </picker>
        <input v-model="generation.year" class="field year" type="number" maxlength="4" placeholder="年份" />
        <picker v-if="generation.period_type === 'QUARTER'" :range="[1, 2, 3, 4]" :value="generation.quarter - 1" @change="generation.quarter = Number($event.detail.value) + 1">
          <view class="field">第 {{ generation.quarter }} 季度</view>
        </picker>
        <button class="btn btn--compact" :disabled="generating" @click="generate">重新生成</button>
      </view>
    </view>
    <view class="card">
      <view class="title">账户余额</view>
      <view class="row">
        <view>账户余额合计（启用账户） ¥{{ balance }}</view>
        <button class="btn btn--compact btn--secondary" :disabled="accountsLoading" @click="loadAccounts">刷新</button>
      </view>
      <view v-if="accountsLoading" class="muted">正在加载账户</view>
      <view v-else-if="accountError" class="muted">{{ accountError }} <text class="link" @click="loadAccounts">重试</text></view>
      <view v-else-if="!accounts.length" class="muted">暂无账户</view>
      <view v-for="account in accounts" :key="account.id" class="list-item">
        <button class="btn btn--compact" :class="{ 'btn--secondary': account.id !== accountId }" @click="selectAccount(account.id)">
          {{ account.name }} · ¥{{ account.balance }}
        </button>
        <view v-if="account.account_no" class="muted">账号 {{ account.account_no }}</view>
        <view v-for="entry in account.recent_entries || []" :key="entry.id" class="muted">{{ entry.occurred_on }} · {{ entry.summary || '—' }} · ¥{{ entry.amount }}</view>
      </view>
    </view>
    <view class="card">
      <view class="title">已生成报表</view>
      <view v-if="loading && !items.length" class="muted">正在加载报表</view>
      <view v-else-if="error" class="muted">{{ error }} <text class="link" @click="load(page)">重试</text></view>
      <view v-else-if="!items.length" class="muted">暂无已生成报表</view>
      <view v-for="row in items" :key="row.id" class="list-item" @click="open(row)">
        <view>{{ label(row) }} <text v-if="row.legacy" class="tag is-warning">旧口径</text> <text v-if="row.stale" class="tag is-warning">已过期，待重新生成</text></view>
        <view class="muted">收入 ¥{{ row.total_income }} · 支出 ¥{{ row.total_expense }} · 期末结余 {{ row.closing_balance ?? '—' }}</view>
      </view>
    </view>
    <PagerBar :total="total" :page="page" :page-size="pageSize" @page="load" @size="resize" />
    <PortalDialog v-if="selected" open label="报表明细" @close="selected = null">
      <ReportContent :key="selected.id" :report-id="selected.id" :account-id="selected.accountId" />
      <button class="btn btn--secondary close-detail" @click="selected = null">关闭</button>
    </PortalDialog>
  </ThemeRoot>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import PagerBar from '@/components/PagerBar.vue'
import PortalDialog from '@/components/PortalDialog.vue'
import ReportContent from './ReportContent.vue'
import { api } from '@/utils/api'
import { useAuthStore } from '@/store/auth'
import { useNumberedPaging } from '@/utils/paging'

const filters = [
  { value: 'ALL', label: '全部' }, { value: 'YEAR', label: '仅年报' }, { value: 'QUARTER', label: '仅季报' }
]
const auth = useAuthStore()
const accounts = ref([])
const accountId = ref(null)
const accountsLoading = ref(false)
const balance = ref('0.00')
const accountError = ref('')
const period = ref('ALL')
const generating = ref(false)
const selected = ref(null)
const generation = reactive({ period_type: 'QUARTER', year: new Date().getFullYear(), quarter: 1 })
const { items, total, page, pageSize, loading, error, load, resize } = useNumberedPaging(params => {
  if (!accountId.value) return []
  return api.reports({ ...params, account_id: accountId.value, ...(period.value !== 'ALL' ? { period_type: period.value } : {}) })
})

const label = (row) => row.period_type === 'YEAR' ? row.year + ' 年度' : row.year + ' 年第 ' + row.quarter + ' 季度'

async function loadAccounts() {
  if (accountsLoading.value) return
  accountsLoading.value = true
  accountError.value = ''
  try {
    const data = await api.accounts({ status: 'ENABLED', recent: 3 })
    accounts.value = data.accounts || []
    balance.value = data.total_balance || '0.00'
    if (!accounts.value.some(item => item.id === accountId.value)) {
      accountId.value = (accounts.value.find(item => item.is_default) || accounts.value[0])?.id || null
    }
    await load()
  } catch (reason) {
    accountError.value = reason.message
  } finally {
    accountsLoading.value = false
  }
}

function selectAccount(id) {
  if (accountId.value === id) return
  accountId.value = id
  return load()
}

function filterPeriod(value) {
  if (period.value === value) return
  period.value = value
  return load()
}

async function generate() {
  if (generating.value || !auth.isCommittee) return
  generating.value = true
  try {
    await api.generateReport({
      period_type: generation.period_type,
      year: Number(generation.year),
      ...(generation.period_type === 'QUARTER' ? { quarter: generation.quarter } : {})
    })
    await load()
    uni.showToast({ title: '已生成', icon: 'none' })
  } catch (reason) {
    uni.showToast({ title: reason.message, icon: 'none' })
  } finally {
    generating.value = false
  }
}

function open(row) {
  selected.value = { id: row.id, accountId: accountId.value }
}

function openHistory() {
  uni.navigateTo({ url: '/pages/finance/index?kind=history' })
}

onLoad(query => { if (Number(query?.account_id) > 0) accountId.value = Number(query.account_id) })
onShow(() => {
  auth.fetchMe().catch(() => null)
  return loadAccounts()
})
</script>

<style scoped>
.year { width: 88px; }
.close-detail { margin: 12px; }
</style>
