<template>
  <details @toggle="expanded = $event.target.open">
    <summary>年度收支趋势</summary>
    <div class="pair">
      <select v-model="year" aria-label="趋势年份">
        <option v-for="n in current - 1999" :key="n" :value="current - n + 1">{{ current - n + 1 }} 年</option>
      </select>
      <small>点月份查看明细</small>
    </div>
    <button v-if="failed" @click="load">趋势加载失败，重试</button>
    <p v-else-if="!data" role="status">正在加载趋势…</p>
    <template v-else>
      <div class="pair"><span class="gain">收入 {{ cash(data.total_income) }}</span><span>支出 {{ cash(data.total_expense) }}</span></div>
      <div class="chart">
        <button v-for="m in data.months" :key="m.month" @click="$emit('month', year + '-' + String(m.month).padStart(2,'0'))"
                :aria-label="m.month + ' 月收入 ' + cash(m.income) + ' 支出 ' + cash(m.expense)">
          <span><i :style="{ height:100*m.income/maximum+'%' }" /><i :style="{ height:100*m.expense/maximum+'%' }" /></span>
          {{ m.month }}
        </button>
      </div>
    </template>
  </details>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
import { ledgerApi } from '@/shared/api'
import { cash } from './financeMobile'
const props = defineProps({ accountId:[Number,String], current:Number })
defineEmits(['month'])
const year = ref(props.current)
const expanded = ref(false)
const data = ref(null)
const failed = ref(false)
const maximum = computed(() => Math.max(1,...data.value.months.flatMap(m => [Number(m.income),Number(m.expense)])))
let request = 0
async function load() {
  const id = ++request
  data.value = null
  failed.value = false
  if (!expanded.value) return
  try {
    const result = await ledgerApi.dashboard({ year:year.value, ...(props.accountId ? { account_id:props.accountId } : {}) })
    if (id === request) data.value = result
  } catch { if (id === request) failed.value = true }
}
watch([expanded,year,() => props.accountId], load)
</script>
<style scoped>
summary { cursor:pointer; padding:12px 0; font-weight:600 }
.chart { display:flex; margin-top:10px }
.chart button { flex:1; min-width:0; padding:0; font-size:12px }
.chart span { height:96px; display:flex; align-items:end; justify-content:center; gap:2px; margin-bottom:5px }
.chart i { width:27%; background:var(--accent); border-radius:3px 3px 0 0 }
.chart i:first-child { background:var(--success) }
</style>
