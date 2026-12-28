<template>
  <section class="card">
    <button class="toggle" :aria-expanded="expanded" @click="toggle">
      <strong>{{ survey ? '参与的专有部分' : '参与人员名单' }}
        <small v-if="roster.total!=null || (!survey && count!=null)">{{ roster.total ?? count }} {{ survey?'户':'人' }}</small>
      </strong>
      <span>{{ expanded ? '收起' : '展开' }}<i class="roster-chevron" aria-hidden="true" /></span>
    </button>
    <template v-if="expanded">
      <template v-if="survey && roster.total!==null">
        <p class="muted">仅公开参与的专有部分，不公开提交人和具体意见。</p>
        <p v-if="count>roster.total" class="muted">部分历史反馈无法确认专有部分，未计入名单。</p>
        <div class="buildings">
          <button v-for="b in buildings" :key="b.value" :aria-pressed="roster.selected===b.value" @click="select(b.value)">
            {{ b.label }}
          </button>
        </div>
        <p v-if="roster.count!==null">共 {{ roster.count }} 个专有部分</p>
        <div class="group-list">
          <div v-for="group in groups" :key="group.label">
            <strong>{{ group.label }}</strong> · {{ group.count }} 户
            <ul class="units"><li v-for="(u,i) in group.rows" :key="i">{{ u.specific_part }}</li></ul>
          </div>
        </div>
      </template>
      <ParticipantList v-else-if="!survey && roster.count!==null" :items="roster.rows" hide-count />
      <RosterMore :roster="roster" @more="load" />
    </template>
  </section>
</template>
<script setup>
import { computed, reactive, ref } from 'vue'
import { pollApi } from '@/shared/api'
import ParticipantList from './ParticipantList.vue'
import RosterMore from './RosterMore.vue'
import { createRoster, newRoster, unitGroups } from '../../../../shared/participant-roster.mjs'

const props = defineProps({ poll: Object, count: Number })
const survey = computed(() => props.poll.kind === 'SURVEY')
const expanded = ref(false)
const roster = reactive(newRoster())
const { load, select } = createRoster(roster, params => pollApi.participants(props.poll.id, params))
const buildings = computed(() => [{ value: '', label: '全部' }, ...roster.buildings])
const groups = computed(() => unitGroups(roster))
function toggle() {
  expanded.value = !expanded.value
  if (expanded.value && roster.count === null) load()
}
</script>
<style scoped>
button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
.toggle{display:flex;align-items:center;width:100%;justify-content:space-between;font-weight:650;padding:6px 0}
.toggle span{display:inline-flex;align-items:center;gap:4px;color:var(--accent-text,var(--accent))}
.buildings{display:flex;gap:8px;flex-wrap:wrap}
.buildings button,.units li{padding:6px 10px;border:1px solid var(--line);border-radius:var(--radius-md)}
.buildings button[aria-pressed=true]{border-color:var(--accent);background:var(--tint)}
.units{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;list-style:none;padding:0}
.units li{text-align:center;overflow-wrap:anywhere}
</style>
