<!-- MOD-085 / IFC-271 / REQ-FUNC-159：报表明细（与 Web 报表详情同口径） -->
<template>
  <view>
    <view v-if="failed" class="card">
      <view class="muted">报表不存在或暂时无法查看 <text class="link" @click="load">重试</text></view>
    </view>
    <view v-else-if="loading" class="card muted">加载中…</view>
    <template v-else-if="report">
      <view class="card">
        <view class="title">{{ label(report) }} 报表</view>
        <text v-if="report.legacy" class="tag is-warning">旧口径（未重算）</text>
        <text v-if="report.stale" class="tag is-warning">已过期，待重新生成</text>
        <view>期初结余：{{ money(report.opening_balance) }}</view>
        <view>收入合计：¥{{ report.total_income }}</view>
        <view>支出合计：¥{{ report.total_expense }}</view>
        <view>期末结余：{{ money(report.closing_balance) }}</view>
      </view>
      <view class="card">
        <view class="title">收支明细</view>
        <view v-if="!(report.detail || []).length" class="muted">本期暂无明细</view>
        <view v-for="(row, i) in report.detail || []" :key="i" class="list-item">
          <text>{{ row.occurred_on }}</text>
          <text style="margin-left: 12rpx">{{ entryTypeText(row.entry_type) }}</text>
          <text class="muted" style="margin-left: 12rpx">{{ row.direction === 'INCOME' ? '收入' : '支出' }}</text>
          <text style="margin-left: 12rpx">¥{{ row.amount }}</text>
          <view class="entry-summary">
            <text class="muted">{{ row.direction === 'INCOME' ? '来源说明' : '用途／事由' }}：</text>
            <text>{{ row.summary || '—' }}</text>
          </view>
        </view>
      </view>
    </template>
  </view>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { api } from '@/utils/api'

const props = defineProps({
  reportId: { type: [Number, String], required: true },
  accountId: { type: [Number, String], default: null }
})
const loading = ref(false)
const report = ref(null)
const failed = ref(false)

// 明细类型：报销 / 备用金 / 核销为系统类型，收入行的类型即收入类别。
const ENTRY_TYPES = { REIMBURSEMENT: '报销', ADVANCE: '备用金', SETTLEMENT: '核销', INCOME: '收入' }
const entryTypeText = (t) => ENTRY_TYPES[t] || t || ''
const label = (r) => (r.period_type === 'YEAR' ? `${r.year} 年度` : `${r.year} 年第 ${r.quarter} 季度`)
const money = (value) => (value === null || value === undefined ? '—' : `¥${value}`)

async function load() {
  if (loading.value) return
  loading.value = true
  failed.value = false
  try {
    report.value = await api.report(props.reportId, props.accountId)
  } catch {
    failed.value = true
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.entry-summary { margin-top: 6rpx; overflow-wrap: anywhere; white-space: pre-line; }
</style>
