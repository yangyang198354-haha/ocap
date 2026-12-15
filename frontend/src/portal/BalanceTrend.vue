<template>
  <div class="balance-trend" @click.stop>
    <div class="trend-head">
      <span>余额趋势</span>
      <button type="button" @click.stop="days = days === 30 ? 7 : 30">近 {{ days }} 天 ⇄</button>
    </div>
    <div class="trend-plot" @pointermove="inspect" @pointerleave="index = null">
      <svg viewBox="0 0 400 90" preserveAspectRatio="none" role="img" :aria-label="'近 ' + days + ' 天余额趋势'">
        <defs>
          <linearGradient id="balance-fill" x2="0" y2="1">
            <stop stop-color="currentColor" stop-opacity=".32" />
            <stop offset="1" stop-color="currentColor" stop-opacity="0" />
          </linearGradient>
        </defs>
        <path d="M0 10H400M0 45H400M0 80H400" stroke="var(--line)" stroke-dasharray="4 5"/>
        <path :d="line + 'V90H0Z'" fill="url(#balance-fill)" />
        <path :d="line" stroke="currentColor" stroke-width="2.4" fill="none" vector-effect="non-scaling-stroke" />
        <circle :cx="focus.x" :cy="focus.y" r="7" opacity=".22" fill="currentColor" />
        <circle :cx="focus.x" :cy="focus.y" r="3.5" fill="currentColor" />
      </svg>
      <output v-if="index !== null">{{ focus.date }} · ¥{{ focus.balance }}</output>
    </div>
    <div class="trend-axis"><span v-for="point in ticks" :key="point.date">{{ point.date.slice(5).replace('-', '/') }}</span></div>
    <div class="cashflow">
      <div><span>↙ 本月收入</span><strong>¥ {{ trend.month_income }}</strong></div>
      <div><span>↗ 本月支出</span><strong>¥ {{ trend.month_expense }}</strong></div>
    </div>
  </div>
</template>
<script setup>
import { computed, ref } from 'vue'
const props = defineProps({ trend: { type: Object, required: true } })
const days = ref(30)
const index = ref(null)
const points = computed(() => {
  const rows = props.trend.daily.slice(-days.value)
  const values = rows.map(row => Number(row.balance))
  const min = Math.min(...values)
  const range = Math.max(...values) - min
  return rows.map((row,i) => ({
    ...row, x: i * 400 / (rows.length - 1), y: range ? 80 - (values[i] - min) / range * 70 : 45
  }))
})
const focus = computed(() => points.value[index.value] || points.value.at(-1))
const line = computed(() => 'M' + points.value.map(p => p.x + ',' + p.y).join('L'))
const ticks = computed(() => points.value.filter((_, i, arr) => i % (days.value === 30 ? 7 : 2) === 0 && i < arr.length - 2 || i === arr.length - 1))
function inspect(e) {
  const box = e.currentTarget.getBoundingClientRect()
  index.value = Math.round(Math.max(0, Math.min(1, (e.clientX - box.left) / box.width)) * (points.value.length - 1))
}
</script>
<style scoped>
.balance-trend { font-size:13px; color:var(--muted); cursor:default }
.trend-head,.trend-axis,.cashflow { display:flex; align-items:center; justify-content:space-between }
.trend-head { position:relative }
.trend-head span { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%) }
.trend-head button { position:absolute; right:0; bottom:14px; font:inherit; color:var(--accent-text); padding:4px 9px; border:1px solid var(--line); border-radius:var(--radius-sm); background:transparent; cursor:pointer }
@container (max-width:950px) {
  .trend-head span { position:static; width:auto; height:auto; clip-path:none }
  .trend-head button { position:static }
}
.trend-plot { margin:10px 4px; position:relative }
.trend-plot svg { width:100%; height:76px; color:var(--accent); overflow:visible; display:block }
.trend-plot output { position:absolute; top:0; left:0; background:var(--surface); color:var(--text); padding:2px 6px; pointer-events:none }
.trend-axis { font-size:11px }
.cashflow { margin-top:14px; padding-top:12px; border-top:1px solid var(--line); gap:8px }
.cashflow div { width:50%; overflow-wrap:anywhere; color:var(--accent-text) }
.cashflow div+div { border-left:1px solid var(--line); padding-left:6%; color:var(--expense-color) }
.cashflow strong { display:block; font-size:clamp(15px,1.3vw,20px); margin-top:4px; color:var(--text) }
</style>
