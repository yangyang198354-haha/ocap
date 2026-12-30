<template>
  <div class="ledger-rows">
    <template v-for="(row,i) in rows" :key="row.id ?? i">
      <strong v-if="group && (!i || rows[i-1].occurred_on !== row.occurred_on)" class="day">{{ row.occurred_on }}</strong>
      <button class="movement" @click="open(row)">
        <span class="symbol" :class="{ incoming:income(row) }">{{ income(row) ? '收' : '支' }}</span>
        <span class="reason">
          <span>{{ row.summary || type(row) }}</span>
          <small>{{ group ? type(row) : row.occurred_on }} {{ row.account_name }}</small>
        </span>
        <b :class="{ incoming:income(row) }">{{ amount(row) }}</b>
      </button>
    </template>
    <InfoSheet v-if="selected" title="收支详情" @dismiss="close">
      <h2>{{ amount(selected) }}</h2>
      <p class="muted">{{ selected.occurred_on }} · {{ type(selected) }} {{ selected.account_name }}</p>
      <strong>{{ income(selected) ? '来源说明' : '用途／事由' }}</strong>
      <p>{{ selected.summary || '暂无公开说明' }}</p>
    </InfoSheet>
  </div>
</template>
<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import InfoSheet from './InfoSheet.vue'
import { cash } from './financeMobile'
const props = defineProps({ rows:Array, masked:Boolean, group:Boolean })
const route = useRoute()
const router = useRouter()
const types = { REIMBURSEMENT:'报销', ADVANCE:'备用金', SETTLEMENT:'核销', INCOME:'收入' }
const income = row => row.direction === 'INCOME'
const type = row => types[row.entry_type] || row.entry_type || (income(row) ? '收入' : '支出')
const amount = row => cash(row.amount, props.masked, income(row) ? '+' : '−')
const selected = computed(() => props.rows.find(row => route.query.entry && String(row.id) === route.query.entry))
function open(row) {
  router.push({ query:{ ...route.query, entry:String(row.id), masked:props.masked ? '1' : undefined }, state:{ ledgerSheet:true } })
}
function close() {
  if (window.history.state?.ledgerSheet) router.back()
  else router.replace({ query:{ ...route.query, entry:undefined } })
}
</script>
<style scoped>
.day { display:block; font-size:13px; color:var(--muted); padding:12px 0 2px }
.movement { display:flex; align-items:center; gap:9px; width:100%; text-align:left; font:inherit; border:0; color:var(--text); background:none; padding:13px 0; cursor:pointer }
.movement:not(:last-child) { border-bottom:1px solid var(--line) }
.symbol { display:grid; place-items:center; flex:none; width:34px; height:34px; background:var(--tint); color:var(--accent-text); border-radius:var(--radius-md) }
.reason { flex:1; min-width:0 }
.reason span { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden }
.reason small { display:block; margin-top:4px; color:var(--muted); font-size:12px }
.movement b { max-width:42%; text-align:right; font-variant-numeric:tabular-nums }
.incoming { color:var(--success) }
</style>
