<template>
  <section class="card">
    <button class="toggle" :aria-expanded="expanded" @click="toggle">
      <strong>参与人员名单 <small v-if="roster.count != null">{{ roster.count }} 人</small></strong>
      <span>{{ expanded ? '收起' : '展开' }}<i class="roster-chevron" aria-hidden="true" /></span>
    </button>
    <template v-if="expanded">
      <p class="muted">按参与顺序展示头像，不公开个人选择或意见。</p>
      <ParticipantList v-if="roster.count!==null" :items="roster.rows" :direct="poll.kind==='SURVEY'" hide-count />
      <RosterMore :roster="roster" @more="load" />
    </template>
  </section>
</template>
<script setup>
import { reactive, ref, watch } from 'vue'
import { pollApi } from '@/shared/api'
import ParticipantList from './ParticipantList.vue'
import RosterMore from './RosterMore.vue'
import { createRoster, newRoster } from '../../../../shared/participant-roster.mjs'

const props = defineProps({ poll: Object })
const expanded = ref(false)
const roster = reactive(newRoster())
const { load, reset } = createRoster(roster, params => pollApi.participants(props.poll.id, params))
watch(() => props.poll, () => {
  reset()
  if (expanded.value) load()
})
function toggle() {
  expanded.value = !expanded.value
  if (expanded.value) {
    if (props.poll.status === 'OPEN') reset()
    if (roster.count === null) load()
  }
}
</script>
<style scoped>
button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
.toggle{display:flex;align-items:center;width:100%;justify-content:space-between;font-weight:650;padding:6px 0}
.toggle span{display:inline-flex;align-items:center;gap:4px;color:var(--accent-text,var(--accent))}
</style>
