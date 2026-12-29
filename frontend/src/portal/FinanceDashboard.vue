<template>
  <div class="community-stack">
    <div v-if="account && data" class="muted">截至 {{ data.as_of }} · {{ account.name }} · 单位为元</div>
    <div v-if="failed" class="card">年度趋势暂不可用 <el-button link @click="load">重试</el-button></div>
    <div v-else-if="account && !data" role="status" class="card">加载年度收支…</div>
    <div v-else-if="data" class="fund-numbers">
      <BusinessBanner name="bank" :label="tiles[0][0]" :description="tiles[0][2]">
        <AnimatedNumber class="mono" :value="Number(tiles[0][1])" :decimals="2" prefix="¥" />
      </BusinessBanner>
      <section v-for="tile in tiles.slice(1)" :key="tile[0]" class="card">
        {{ tile[0] }}
        <AnimatedNumber class="mono" :value="Number(tile[1])" :decimals="2" prefix="¥" />
        <small>{{ tile[2] }}</small>
      </section>
    </div>
    <slot />
    <template v-if="data">
      <div class="fund-charts">
        <section class="card">
          <div class="community-line"><h2>年度趋势</h2>
            <div class="community-tabs"><button v-for="(name,i) in ['收支','余额']" :key="name" :aria-pressed="mode===i" @click="mode=i">{{ name }}</button></div>
          </div>
          <p class="muted"><template v-if="mode">期末余额{{ low < 0 ? '（下方为负）' : '' }}</template><template v-else><b class="fund-income">收入</b> / <b class="fund-cost">支出</b></template> · 点击月份查看季度明细</p>
          <div class="fund-plot">
            <button v-for="m in data.months" :key="m.month" :aria-label="hint(m)" @mouseenter="focus=m" @focus="focus=m" @click="show($event, Math.ceil(m.month/3))">
              <span :style="{ '--zero': (-low / scale * 100) + '%' }">
                <i v-for="(v,j) in values(m)" :key="j" :class="{ negative:v<0 }" :style="{height: Math.abs(v)/scale*100+'%'}" />
              </span>
              {{ m.month }}月
            </button>
          </div>
          <div class="community-line"><small>{{ hint(focus || last) }}</small><el-button link type="primary" @click="show($event, Math.ceil((focus || last).month/3))">季度明细账 ›</el-button></div>
        </section>
        <section class="card">
          <div class="community-line"><h2>支出构成</h2><el-button link type="primary" @click="show($event)">年度明细 ›</el-button></div>
          <div class="fund-ring" :style="{background:ring}"><strong>{{ Number(data.total_expense) ? '年度支出' : '暂无支出' }}</strong></div>
          <div v-for="(part,i) in data.expenses" :key="part.type" class="community-line">
            <span><i class="fund-dot" :style="{background:colors[i%colors.length]}" />{{ types[part.type] || part.type || '其他' }}</span>
            <b class="mono">{{ moneyText(part.amount) }} · {{ percent(part).toFixed(1) }}%</b>
          </div>
        </section>
      </div>
      <section v-if="!account.id" class="card">
        <div class="community-line"><h2>季度明细账</h2><small class="muted">全部启用账户实时合计 · 选择单个账户查看正式报表</small></div>
        <div v-for="q in quarters" :key="q.number" class="community-line book-tools">
          <strong>第 {{ q.number }} 季度</strong>
          <span class="fund-income">收入 ¥{{ moneyText(q.income) }}</span>
          <span class="fund-cost">支出 ¥{{ moneyText(q.expense) }}</span>
          <span>期末余额 ¥{{ moneyText(q.balance) }}</span>
          <el-button link type="primary" @click="show($event,q.number)">明细账 ›</el-button>
        </div>
      </section>
    </template>
  </div>
</template>
<script setup>
import BusinessBanner from './parts/BusinessBanner.vue'
import { computed, ref, toRef, watch } from 'vue'
import { ledgerApi } from '@/shared/api'
import { moneyText } from '@/shared/format'
import AnimatedNumber from './AnimatedNumber.vue'

const props = defineProps({ account: Object, year: { type: Number, required: true } })
const emit = defineEmits(['open'])
const current = new Date().getFullYear()
const year = toRef(props, 'year')
const mode = ref(0)
const focus = ref(null)
const data = ref(null)
const failed = ref(false)
const types = { REIMBURSEMENT: '报销', SETTLEMENT: '核销', ADVANCE: '备用金' }
const colors = ['var(--accent)', 'var(--expense-color)', 'var(--muted)', 'var(--danger)']
const last = computed(() => data.value.months.at(-1))
const quarters = computed(() => {
  const result = []
  for (let i=0; i<data.value.months.length; i+=3) {
    const rows = data.value.months.slice(i,i+3)
    const sum = key => rows.reduce((n,m) => n + Math.round(Number(m[key])*100),0)/100
    result.push({ number:1+i/3, income:sum('income'), expense:sum('expense'), balance:rows.at(-1).closing_balance })
  }
  return result
})
const tiles = computed(() => [
  [year.value === current ? '截至今日余额' : '年末余额', data.value.closing_balance, props.account.name],
  ['年度收入', data.value.total_income, last.value.month + ' 月收入 ' + moneyText(last.value.income)],
  ['年度支出', data.value.total_expense, last.value.month + ' 月支出 ' + moneyText(last.value.expense)]
])
const values = m => mode.value ? [Number(m.closing_balance)] : [Number(m.income), Number(m.expense)]
const low = computed(() => Math.min(0, ...data.value.months.flatMap(values)))
const scale = computed(() => Math.max(1, Math.max(0, ...data.value.months.flatMap(values)) - low.value))
const hint = m => m.month + ' 月 · ' + (mode.value ? '余额 ' + moneyText(m.closing_balance) : '收入 ' + moneyText(m.income) + ' / 支出 ' + moneyText(m.expense))
const percent = part => Number(data.value.total_expense) ? 100 * Number(part.amount) / Number(data.value.total_expense) : 0
const ring = computed(() => {
  if (!Number(data.value.total_expense)) return 'var(--line)'
  let end = 0
  const stops = data.value.expenses.map((part,i) => {
    const start = end
    end += percent(part)
    return colors[i%colors.length] + ' ' + start + '% ' + end + '%'
  })
  return 'conic-gradient(' + stops.join(',') + ')'
})
function show(event, quarter) {
  emit('open', { year: year.value, quarter, account_id: props.account.id }, event)
}
let request = 0
async function load() {
  const id = ++request
  focus.value = data.value = null
  failed.value = false
  if (!props.account) return
  try {
    const result = await ledgerApi.dashboard({ year: year.value, account_id: props.account.id })
    if (id !== request) return
    if (result?.months?.length) data.value = result
    else failed.value = true
  } catch {
    if (id === request) failed.value = true
  }
}
watch([year, () => props.account], load, { immediate:true })
</script>
