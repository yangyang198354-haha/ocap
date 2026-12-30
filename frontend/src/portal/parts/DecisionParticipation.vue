<template>
  <div class="decision-progress">
    <button class="act-line" :aria-expanded="expanded" @click="toggle">
      <span>已参与 {{ row.participation.voted }} / {{ row.participation.expected }}</span>
      <span v-if="!expanded" class="faces">
        <AuthImage v-for="(person,i) in row.participant_preview" :key="i" :src="person.avatar_url" :alt="person.display_name" :size="23" />
      </span>
      <span>{{ expanded?'收起':percent+'% ⌄' }}</span>
    </button>
    <div class="community-meter"><i :style="{width:percent+'%'}" /></div>
    <template v-if="expanded">
      <ParticipantList v-if="roster.count!==null" hide-count :items="roster.rows" />
      <RosterMore :roster="roster" @more="load" />
    </template>
  </div>
</template>
<script setup>
import { computed, reactive, ref } from 'vue'
import { resolutionApi } from '@/shared/api'
import { participationShare } from '@/shared/voteShare'
import { newRoster, createRoster } from '../../../../shared/participant-roster.mjs'
import AuthImage from './AuthImage.vue'
import ParticipantList from './ParticipantList.vue'
import RosterMore from './RosterMore.vue'
const props = defineProps({ row:Object })
const expanded = ref(false)
const percent = computed(() => participationShare(props.row).pct)
const roster = reactive(newRoster())
const {load} = createRoster(roster, params => resolutionApi.participants(props.row.id,params))
function toggle() {
  expanded.value = !expanded.value
  if (expanded.value && roster.count===null) load()
}
</script>
<style scoped>
.decision-progress { position:relative; z-index:1; font-size:13px }
button { width:100%; min-height:40px; padding:0; color:var(--muted) }
.faces { display:flex; margin-right:auto }
.faces :deep(img) { border-radius:50%; margin-left:-5px }
</style>
