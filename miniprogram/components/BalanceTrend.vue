<template>
  <view class="balance-trend">
    <view class="trend-head">
      <text>余额趋势</text>
      <view class="period" role="button" @click="toggle">近 {{ days }} 天 ⇄</view>
    </view>
    <view class="plot">
      <view v-for="line in lines" :key="line.key" class="segment" :style="line.style" />
      <view v-for="(point, index) in points" :key="point.date" class="point-target"
            :style="point.hit" :aria-label="point.date + ' ¥' + point.balance" @click="inspect(index)">
        <view v-if="index === focus" class="point" :style="point.dot" />
      </view>
      <view v-if="selected" class="tooltip">{{ selected.date }} · ¥{{ selected.balance }}</view>
    </view>
    <view class="trend-axis"><text v-for="tick in ticks" :key="tick.date">{{ tick.label }}</text></view>
    <view class="cashflow">
      <view class="flow">↙ 本月收入<view class="income">¥ {{ trend.month_income }}</view></view>
      <view class="flow">↗ 本月支出<view class="expense">¥ {{ trend.month_expense }}</view></view>
    </view>
  </view>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
const props = defineProps({ trend: { type: Object, required: true } })
const days = ref(30)
const index = ref(null)
watch(() => props.trend, () => { index.value = null })
function toggle() {
  index.value = null
  days.value = days.value === 30 ? 7 : 30
}
function inspect(i) { index.value = index.value === i ? null : i }

// 按 592:144 的绘图区计算斜率，动态样式使用百分比，避免不同渲染器解析 rpx 的差异。
const horizontal = x => (x / 592 * 100) + '%'
const vertical = y => (y / 144 * 100) + '%'
const points = computed(() => {
  const rows = props.trend.daily.slice(-days.value)
  const values = rows.map(row => Number(row.balance))
  const min = Math.min(...values)
  const range = Math.max(...values) - min
  const step = 592 / Math.max(1, rows.length - 1)
  return rows.map((row, i) => {
    const x = step * i
    const y = range ? 126 - (values[i] - min) / range * 108 : 72
    return {
      ...row, x, y, label: row.date.slice(5).replace('-', '/'),
      hit: { left: horizontal(x - step / 2), width: horizontal(step) },
      dot: { top: vertical(y) }
    }
  })
})
const lines = computed(() => points.value.slice(1).map((b, i) => {
  const a = points.value[i]
  const dx = b.x - a.x
  const dy = b.y - a.y
  return { key: 'line-' + b.date, style: {
    left: horizontal(a.x), top: vertical(a.y), width: horizontal(Math.hypot(dx, dy) + 1),
    transform: 'rotate(' + Math.atan2(dy, dx) + 'rad)'
  } }
}))
const ticks = computed(() => points.value.filter((_, i, arr) =>
  (i % (days.value === 30 ? 7 : 2) === 0 && i < arr.length - 2) || i === arr.length - 1))
const selected = computed(() => index.value === null ? null : points.value[index.value])
const focus = computed(() => index.value ?? points.value.length - 1)
</script>

<style scoped>
.balance-trend { margin:20rpx 0; color:var(--muted); font-size:24rpx }
.trend-head,.trend-axis,.cashflow { display:flex; align-items:center; justify-content:space-between }
.period { color:var(--accent-text); border:1px solid var(--line); padding:10rpx 16rpx; border-radius:var(--radius-btn) }
.plot { position:relative; margin:14rpx auto 0; width:592rpx; height:144rpx; border-bottom:1px dashed var(--line); background:linear-gradient(transparent 49%,var(--line) 50%,transparent 51%) }
.segment { position:absolute; margin-top:-2rpx; height:4rpx; background:var(--accent); transform-origin:left center; border-radius:4rpx }
.point-target { position:absolute; height:100%; top:0 }
.point { position:absolute; left:50%; transform:translate(-50%,-50%); width:12rpx; height:12rpx; border-radius:50%; background:var(--accent); box-shadow:0 0 0 7rpx var(--welcome-tint) }
.tooltip { position:absolute; top:0; left:0; padding:4rpx 10rpx; background:var(--overlay); color:var(--text); border-radius:var(--radius-sm); pointer-events:none }
.trend-axis { font-size:21rpx; margin:8rpx 0 24rpx }
.flow { width:48%; overflow-wrap:anywhere }
.income,.expense { font:600 28rpx/1.6 var(--mono); color:var(--accent-text) }
.expense { color:var(--expense-color) }
</style>
