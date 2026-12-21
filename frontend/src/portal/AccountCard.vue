<template>
  <article class="card account-panel" :class="{ 'is-selected': selected }" :style="{ '--account-color': color }"
           @click="emit('select', account.id)">
    <button type="button" class="account-card" :class="{ 'is-selected': selected }" :aria-pressed="selected">
      <span class="account-card-title">
        <i aria-hidden="true" />
        <b>{{ account.name }}</b>
        <span v-if="account.is_default" class="chip">默认账户</span>
      </span>
      <span v-if="account.account_no" class="label mono">账号 {{ account.account_no }}</span>
      <span class="balance-line">
        <strong class="account-balance mono">¥{{ amount.format(account.balance) }}</strong>
        <span v-if="share != null" class="share">占比 {{ shareText }}</span>
      </span>
      <span v-if="share != null" class="meter" aria-hidden="true"><i :style="{ width: share + '%' }" /></span>
    </button>
    <div v-if="!entries.length" class="muted account-empty">暂无收支记录</div>
    <ul v-else class="account-entries" :id="'entries-' + account.id" aria-label="最近流水">
      <li v-for="entry in visibleEntries" :key="entry.id" class="account-entry">
        <time class="account-entry-date" :datetime="entry.occurred_on">{{ entry.occurred_on }}</time>
        <span class="account-entry-summary" :title="entry.summary || entryTypeText(entry.entry_type)">
          {{ entry.summary || entryTypeText(entry.entry_type) }}
        </span>
        <b class="account-entry-amount" :class="entry.direction === 'INCOME' ? 'is-income' : 'is-expense'">
          {{ entry.direction === 'INCOME' ? '+' : '−' }}¥{{ amount.format(entry.amount) }}
        </b>
        <small v-if="expanded && entry.summary" class="account-entry-type">{{ entryTypeText(entry.entry_type) }}</small>
      </li>
    </ul>
    <footer>
      <button v-if="entries.length > 3" type="button" class="toggle-entries"
              :aria-expanded="expanded" :aria-controls="'entries-' + account.id" @click.stop="expanded = !expanded">
        {{ expanded ? '收起流水 ↑' : '查看更多流水 ↓' }}
      </button>
      <span v-else-if="entries.length" class="share">最近 {{ entries.length }} 笔流水</span>
      <span class="select-hint">{{ selected ? '✓ 已选中' : '查看报表 →' }}</span>
    </footer>
  </article>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  account: { type: Object, required: true },
  color: { type: String, required: true },
  share: { type: Number, default: null },
  selected: { type: Boolean, default: false }
})
const emit = defineEmits(['select'])
const expanded = ref(false)
const amount = new Intl.NumberFormat('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const entries = computed(() => (props.account.recent_entries || []).slice(0, 10))
const visibleEntries = computed(() => expanded.value ? entries.value : entries.value.slice(0, 3))
const shareText = computed(() => props.share > 0 && props.share < 0.1 ? '<0.1%' : Number(props.share.toFixed(1)) + '%')
const ENTRY_TYPES = { REIMBURSEMENT: '报销', ADVANCE: '备用金', SETTLEMENT: '核销', INCOME: '收入' }
const entryTypeText = t => ENTRY_TYPES[t] || t || '收支'
</script>

<style scoped>
.account-panel {
  margin: 0; min-width: 0; display: flex; flex-direction: column; gap: 10px;
  cursor: pointer; container-type: inline-size; font-variant-numeric: tabular-nums;
}
.account-panel.is-selected { outline: 2px solid var(--accent-text); outline-offset: -2px; }
.account-panel button { color: var(--text); border: none; background: none; padding: 0; font: inherit; cursor: pointer; }
.account-panel button:focus-visible { outline: 2px solid var(--accent-text); outline-offset: 3px; }
.account-card { display: grid; text-align: left; gap: 6px; overflow-wrap: anywhere; }
.account-card-title, .balance-line, footer { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.account-card-title i { width: 10px; height: 10px; background: var(--account-color); border-radius: 50%; }
.account-card-title b { font-size: 16px; }
.select-hint { margin-left: auto; font-size: 13px; color: var(--accent-text); }
.balance-line { justify-content: space-between; align-items: baseline; margin-top: 4px; }
.account-balance { font-size: clamp(22px, 6cqi, 30px); line-height: 1.25; letter-spacing: -.02em; }
.share, .account-entry-date { color: var(--muted); font-size: 12px; }
.meter { display: block; height: 7px; background: var(--line); border-radius: var(--radius-btn); overflow: hidden; }
.meter i { display: block; height: 100%; background: var(--account-color); border-radius: inherit; }
.account-entries { list-style: none; margin: 0; padding: 0; }
.account-entry {
  display: grid; grid-template-columns: auto minmax(0,1fr) auto; align-items: center; gap: 2px 12px;
  padding: 7px 0; font-size: 13px;
}
.account-entry + .account-entry { border-top: 1px solid var(--line); }
.account-entry-summary { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.account-entry-type { grid-column: 2; color: var(--muted); }
.is-income { color: var(--success); }
.is-expense { color: var(--expense-color, var(--danger)); }
footer { margin-top: auto; }
.account-panel .toggle-entries { color: var(--accent-text); font-size: 13px; }
.toggle-entries:hover, .account-panel:not(.is-selected):hover .select-hint { text-decoration: underline; }
@container (max-width: 330px) {
  .account-entry { grid-template-columns: minmax(0,1fr) auto; }
  .account-entry-date, .account-entry-type { grid-column: 1 / -1; }
}
</style>
