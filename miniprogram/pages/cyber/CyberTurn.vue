<template>
  <view class="turn">
    <view class="prompt">{{ turn.question }}</view>
    <view class="sender" aria-label="主脑">
      <CyberOrb small :still="!latest" :paused="paused" :state="working ? (draft || turn.text ? 'speaking' : 'thinking') : 'idle'" />
      <text v-if="draft" class="hint">主脑正在整理回应，内容可能调整</text>
    </view>
    <view class="trace panel">
      <button class="turn-button spread" :aria-expanded="expanded" @click="open = !expanded">
        <view class="inline"><view v-if="working" class="spin" /><text v-else :class="warning ? 'warn' : 'ok'">{{ warning ? '!' : '✓' }}</text>{{ label }}</view>
        <text>{{ elapsed }} {{ expanded ? '⌃' : '⌄' }}</text>
      </button>
      <view v-if="expanded" class="steps">
        <view v-for="step in steps" :key="step.key" class="step" :class="'step-' + step.status">
          <view class="node" />{{ step.title }}<text class="hint">{{ step.elapsed_ms }} ms</text>
        </view>
        <view v-if="!steps.length">{{ working ? '正在等待处理进度' : '历史记录缺少过程详情' }}</view>
        <text selectable class="hint">诊断编号 {{ turn.id }}</text>
      </view>
    </view>
    <view v-if="turn.unavailable" class="notice">资料已失效，请重新查询。</view>
    <text v-else-if="working" class="stream" :selectable="!draft">{{ draft || turn.text }}</text>
    <view v-else class="answer">
      <view v-for="(block, index) in blocks" :key="index" class="para" :class="{strong:block.title}">
        <scroll-view v-if="block.rows" scroll-x class="table">
          <view class="grid">
            <view v-for="(row,r) in block.rows" :key="r" class="tr">
              <text v-for="(cell,c) in row" :key="c" class="cell" selectable>{{ cell }}</text>
            </view>
          </view>
        </scroll-view>
        <template v-else v-for="(part,j) in block.parts" :key="j">
          <text v-if="part.refIndex != null" class="cite" @click="emit('source',turn.sources[part.refIndex])">{{ part.value }}</text>
          <text v-else selectable :class="{strong:part.bold}">{{ part.value }}</text>
        </template>
      </view>
    </view>
    <button v-if="report && financeSource" class="turn-button panel report" @click="emit('source',financeSource)">
      <view class="hint">{{ report.year }} 年{{ report.period_type==='YEAR' ? '度' : '第 '+report.quarter+' 季度' }} · 全部账户（元） ›</view>
      <view class="metrics">
        <view class="metric">收入<view class="amount">{{ report.total_income }}</view></view>
        <view class="metric">支出<view class="amount">{{ report.total_expense }}</view></view>
        <view class="metric">收支差额<view class="amount">{{ report.balance }}</view></view>
      </view>
    </button>
    <view v-if="!turn.unavailable && turn.sources?.length && !working" class="panel refs">
      <button class="turn-button spread" @click="refsOpen = !refsOpen">参考资料 · {{ turn.sources.length }} 份 <text>{{ refsOpen ? '⌃' : '⌄' }}</text></button>
      <view v-if="refsOpen">
        <button v-for="(refItem,i) in turn.sources" :key="i" class="turn-button source" @click="emit('source',refItem)">
          <text class="cite">[{{ i+1 }}]</text>
          <view class="source-title">{{ sourceName(refItem) }}
            <view class="hint">{{ refItem.article || '' }} {{ refItem.images?.length ? '扫描件识别 · ' : '' }}{{ refItem.source_date || '时间未知' }}</view>
          </view>›
        </button>
      </view>
    </view>
    <view v-if="!working">
      <view v-if="notice" class="notice">{{ notice }}</view>
      <view v-if="warning || turn.unavailable" class="actions">
        <button class="turn-button" :disabled="locked" @click="emit('edit',turn.question)">调整问题</button>
        <button class="turn-button" :disabled="locked" @click="emit('ask',turn.question)">重新查询</button>
      </view>
      <view class="tools">
        <button class="turn-button" v-if="turn.text && !turn.unavailable" @click="copy(turn.text)">复制回应</button>
        <button class="turn-button" :disabled="locked" @click="emit('edit',turn.question)">重新编辑</button>
        <button class="turn-button more" aria-label="更多操作" @click="more = !more">•••</button>
      </view>
      <view v-if="more" class="actions">
        <button class="turn-button" @click="copy(String(turn.id))">复制诊断编号</button>
        <button class="turn-button" :disabled="locked" @click="emit('ask',turn.question)">重新连接</button>
      </view>
      <view v-if="latest && !locked && suggestions.length" class="suggestions">
        <view class="hint">{{ turn.outcome === 'CLARIFY' ? '选择时间范围' : '继续探索' }}</view>
        <button class="turn-button" v-for="item in suggestions" :key="item.label" @click="emit('ask',item.prompt)">↗　{{ item.label }}</button>
      </view>
    </view>
  </view>
</template>

<script setup>
import CyberOrb from './CyberOrb.vue'
import { computed, ref, watch } from 'vue'
import { api } from '@/utils/api'
import { answerBlocks, followUps, reportId, sourceName } from '@/utils/cyberPresentation'

const props = defineProps({ turn: Object, working: Boolean, latest: Boolean, locked: Boolean, draft: String, paused: Boolean })
const emit = defineEmits(['ask','edit','source'])
const open = ref(null), refsOpen = ref(false), more = ref(false)
const steps = computed(() => props.turn.process?.events || [])
const blocks = computed(() => props.working || props.turn.unavailable ? [] : answerBlocks(props.turn.text, props.turn.sources))
const suggestions = computed(() => props.turn.unavailable ? [] : followUps(props.turn))
// The ledger defines both the period and the amounts. Never infer totals from generated text.
const report = ref(null)
const financeSource = computed(() => {
  if (props.working || props.turn.unavailable || props.turn.outcome !== 'ANSWERED') return null
  const sources = (props.turn.sources || []).filter(s => reportId(s))
  return sources.length === 1 ? sources[0] : null
})
watch([financeSource, () => props.latest], async ([source, latest], _, invalidate) => {
  if (!source) { report.value = null; return }
  if (!latest || report.value) return
  let active = true
  invalidate(() => { active = false })
  try {
    const result = await api.report(reportId(source))
    if (active && !result.stale && !result.legacy) report.value = result
  } catch {
    // Keep the source link available for manual retry.
  }
}, { immediate:true })
const states = { FAILED:'回应未完成', DISCONNECTED:'连接中断，请稍后重连', CANCELLED:'连接已断开，回应未接收完整' }
const outcomes = { ANSWERED:'连接完成', PARTIAL_FAILURE:'部分资料未核实', NO_EVIDENCE:'证据不足', CLARIFY:'主脑需要更多线索', REJECTED:'回答不可用' }
const warning = computed(() => !!states[props.turn.state] || ['REJECTED','NO_EVIDENCE','PARTIAL_FAILURE'].includes(props.turn.outcome))
const expanded = computed(() => open.value ?? (props.working || props.turn.state === 'FAILED'))
const elapsed = computed(() => {
  const ms = Math.max(0, ...steps.value.map(s => s.elapsed_ms))
  return ms ? (ms/1000).toFixed(1) + ' 秒' : ''
})
const label = computed(() => {
  const t = props.turn
  if (props.working) {
    if (props.draft || t.text) return '正在接收回应'
    return t.stage || (t.state === 'QUEUED' ? '正在连接主脑' : '主脑正在寻找线索')
  }
  return states[t.state] || outcomes[t.outcome] || '处理过程'
})
const notice = computed(() => props.turn.error || ({
  NO_EVIDENCE:'当前可查资料不足，请补充时间、文件名或关键词。',
  PARTIAL_FAILURE:'有查询未完成，回答仅依据已核实的资料。',
  REJECTED:'暂时无法提供本次回答。'
})[props.turn.outcome])
function copy(data) { uni.setClipboardData({ data }) }
</script>

<style scoped>
.turn { padding:14px 0 18px; overflow-wrap:anywhere; font-size:16px; }
.turn-button { display:block; min-height:0; padding:0; margin:0; text-align:left; font-size:inherit; line-height:1.6; background:transparent; color:inherit; border:0; border-radius:0; }
.turn-button::after { border:0; }
.prompt { width:fit-content; max-width:84%; margin:0 0 18px auto; white-space:pre-wrap; background:var(--bubble); color:var(--bubble-text); border-radius:var(--round) var(--round) 3px var(--round); padding:13px 17px; }
.sender,.spread,.inline,.source,.tools,.actions { display:flex; align-items:center; gap:8px; }
.sender { margin-bottom:10px; font-weight:650; }
.sender .hint,.tools .more { margin-left:auto; }
.hint { color:var(--muted); font-size:12px; font-weight:400; }
.panel { background:var(--panel); border:1px solid var(--edge); border-radius:var(--small); padding:0 12px; font-size:13px; }
.trace { margin-bottom:12px; color:var(--muted); }
.spread { min-height:42px; width:100%; justify-content:space-between; }
.ok,.step-COMPLETE .node { color:var(--success); }
.warn,.step-FAILED,.step-NO_EVIDENCE { color:var(--warning); }
.spin { height:12px; width:12px; border:2px solid var(--accent); border-right-color:transparent; border-radius:50%; animation:loading 1s linear infinite; }
@keyframes loading { to { transform:rotate(360deg) } }
.steps { padding:2px 0 12px; }
.step { position:relative; padding:6px 0 6px 18px; }
.step .hint { display:block; }
.node { position:absolute; left:0; top:13px; width:7px; height:7px; border-radius:50%; background:currentColor; }
.step-RUNNING,.cite,.suggestions .turn-button,.actions .turn-button { color:var(--accent-text); }
.answer,.stream { display:block; padding:12px 15px; background:var(--panel); border:1px solid var(--edge); border-radius:var(--small); line-height:1.8; white-space:pre-wrap; }
.para { margin:9px 0; }
.strong { font-weight:650; font-size:16px; }
.grid { display:table; min-width:100%; background:var(--panel); border-radius:var(--small); }
.tr { display:table-row; }
.tr:first-child { font-weight:bold; color:var(--accent-text); }
.cell { display:table-cell; min-width:65px; padding:8px; border-bottom:1px solid var(--line); font-size:13px; }
.refs { margin-top:12px; }
.report { width:100%; padding:10px; margin-top:12px; }
.metrics { display:flex; margin-top:8px; gap:5px; }
.metric { flex:1; min-width:0; text-align:center; font-size:12px; color:var(--muted); }
.amount { color:var(--text); font-size:14px; font-weight:650; font-variant-numeric:tabular-nums; overflow-wrap:anywhere; }
.source { width:100%; padding:10px 0; border-top:1px solid var(--line); }
.source-title { flex:1; }
.cite { font-size:13px; padding:3px; }
.tools { color:var(--muted); font-size:12px; gap:18px; margin:6px 0; }
.tools .turn-button,.suggestions .turn-button { min-height:36px; }
.tools .more { padding:0 10px; }
.notice { background:var(--warning-bg); color:var(--warning); padding:10px; font-size:13px; margin:10px 0; border-radius:var(--small); }
.actions .turn-button { font-size:13px; padding:7px 12px; background:var(--glass); border-radius:var(--small); }
.suggestions .turn-button { font-size:14px; }
</style>
