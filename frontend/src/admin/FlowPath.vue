<template>
  <div v-if="voting(flow)" class="vote">
    <strong>业委会投票</strong>
    <small>半数以上参与者同意 · 无需设置审批人</small>
    <template v-if="detail">
      <p v-if="vote">按{{ vote.mode === 'CONFIGURED_CAP' ? '配置人数' : '任期内席位' }}计算，应投 {{ vote.denominator }} 席，
        目前可投 {{ vote.eligible_count }} 人，至少需 <b>{{ vote.need_agree }} 票</b>同意。</p>
      <p v-else>暂时无法获取当前表决人数。</p>
      <small>业主代表不计入。实际结果按结算时的表决规则计算。</small>
    </template>
  </div>
  <div v-else-if="!expanded && !detail" class="summary">
    <div class="chain">
      <template v-for="(step,i) in compact" :key="i">
        <span v-if="i" class="arrow" aria-hidden="true">→</span>
        <span v-if="step" class="piece" :title="step.name">{{ step.name }}</span>
        <small v-else>另 {{ flow.steps.length - 2 }} 步</small>
      </template>
    </div>
    <small>指定负责人审批 · {{ flow.steps.length }} 步 · {{ flow.approverCount }} 人{{ flow.steps.some(s => s.strategy === 'ALL') ? ' · 含会签' : '' }}</small>
  </div>
  <ol v-else class="timeline" :class="{ detail }">
    <li v-for="(step,i) in flow.steps" :key="i">
      <span class="index">{{ i + 1 }}</span>
      <div class="line"><b><span class="sr">第 {{ i+1 }} 步</span>{{ step.name }}</b>
        <span class="policy">{{ strategy(step) }} · {{ step.approvers.length }} 人</span>
      </div>
      <small v-if="detail">{{ rule(step) }}</small>
      <div v-if="detail" class="people">
        <div v-for="a in step.approvers" :key="a.id" class="who" :class="{ invalid:a.eligible === false }">
          <AuthImage :src="a.avatar_url" :alt="person(a)" :size="30" />
          <div><b>{{ person(a) }}</b> · {{ a.identity_label }}<small>账号 {{ a.account_no || '#' + a.id }}</small></div>
          <span>{{ a.phone || '未绑定手机' }}</span>
        </div>
      </div>
      <small v-else><span v-for="(a,j) in step.approvers" :key="a.id" :class="{invalid:a.eligible === false}">
        {{ j ? '、' : '' }}{{ person(a) }}{{ a.eligible === false ? '（无资格）' : '' }}</span></small>
      <small v-if="detail && flow.scope !== 'RESOLUTION' && financeWarning(step)" class="warning">{{ financeWarning(step) }}</small>
    </li>
  </ol>
</template>
<script setup>
import { computed } from 'vue'
import AuthImage from '@/portal/parts/AuthImage.vue'
import { voting, strategy, person, rule, financeWarning } from './flowModel'

const props = defineProps({ flow: Object, vote: Object, detail:Boolean, expanded:Boolean })
const compact = computed(() => {
  const list = props.flow.steps
  return list.length > 3 ? [list[0], null, list.at(-1)] : list
})
</script>
<style scoped>
small { display:block; color:var(--muted); font-size:12px; margin-top:4px; line-height:1.6; }
.chain,.line,.who { display:flex; align-items:center; gap:6px; flex-wrap:wrap; }
.piece,.policy { background:var(--glass); color:var(--text); border:var(--edge); font-size:13px; border-radius:var(--radius-sm); padding:3px 8px; }
.piece { max-width:100%; white-space:nowrap; text-overflow:ellipsis; overflow:hidden; }
.arrow { color:var(--muted); }
.timeline { list-style:none; padding:0; margin:0; overflow-wrap:anywhere; }
.timeline li { position:relative; padding:0 0 16px 36px; }
.timeline li:last-child { padding-bottom:0; }
.timeline li:not(:last-child)::before { content:""; position:absolute; top:26px; left:13px; bottom:0; border-left:var(--edge); }
.index { position:absolute; left:0; top:0; width:26px; height:26px; border-radius:50%; color:var(--accent-text); background:var(--tint); display:grid; place-items:center; font-size:13px; font-weight:600; }
.policy { background:var(--tint); color:var(--accent-text); font-size:12px; border-width:0; }
.sr { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); }
.timeline.detail { font-size:15px; }
.detail small,.who { font-size:13px; }
.people { padding:4px 0; }
.who { padding:7px 0; gap:6px 10px; line-height:1.55; }
.who div { flex:1; min-width:110px; }
.who small { margin:0; font-size:12px; }
.who span { font-variant-numeric:tabular-nums; }
.invalid { color:var(--danger); }
.warning { background:var(--warning-bg); color:var(--warning); padding:7px 10px; border-radius:var(--radius-sm); }
.vote p { margin:10px 0; }
@container(max-width:540px) {
  .piece { font-size:12px; padding:3px 6px; }
  .chain { gap:4px; }
}
</style>
