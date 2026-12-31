<template>
  <div class="participant-list">
    <p v-if="mode === 'DESIGNATED'" class="muted">无表决参与人</p>
    <template v-else>
      <p v-if="!hideCount" class="participant-count">已参与 {{ count ?? items.length }} 人</p>
      <p v-if="!items.length" class="muted">暂无人参与</p>
      <ul v-else class="participant-items">
        <li v-for="(p, index) in items" :key="p.user_id ?? index" class="participant-item">
          <component :is="p.user_id ? RouterLink : 'span'" class="participant-person"
            :to="p.user_id ? '/users/' + p.user_id + '/profile' : undefined"
            :aria-label="p.user_id ? '查看' + p.display_name + (direct ? '的个人主页' : '的名片') : p.display_name"
            @click.capture.exact="handleClick($event, p)">
            <AuthImage v-if="p.avatar_url" :src="p.avatar_url" alt="" :size="34" class="participant-avatar" />
            <span v-else class="participant-avatar participant-avatar-default" aria-hidden="true">{{ initial(p.display_name) }}</span>
          </component>
        </li>
      </ul>
    </template>
    <el-dialog v-if="selected" v-model="open" title="个人名片" width="min(92vw,400px)" append-to-body @closed="selected=null">
      <p v-if="failed">名片暂时无法查看 <el-button @click="showCard(selected)">重试</el-button></p>
      <p v-else-if="!profile" role="status">正在加载名片…</p>
      <div v-else class="business">
        <AuthImage :src="profile.avatar_url" :size="72" />
        <strong>{{ publicName || profile.nickname || selected.display_name }}</strong>
        <span v-if="publicName && profile.nickname">{{ profile.nickname }}</span>
        <el-tag>{{ profile.identity?.label || '游客' }}</el-tag>
        <span v-if="profile.signature">{{ profile.signature }}</span>
        <RouterLink :to="`/users/${selected.user_id}/profile`">查看个人主页 ›</RouterLink>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed,ref } from 'vue'
import { meApi } from '@/shared/api'
import { RouterLink } from 'vue-router'
import AuthImage from './AuthImage.vue'

const props = defineProps({
  direct: Boolean,
  count: Number,
  hideCount: Boolean,
  items: { type: Array, default: () => [] },
  mode: { type: String, default: 'HALF_MAJORITY' }
})

const open=ref(false), selected=ref(null), profile=ref(null), failed=ref(false)
const publicName = computed(() => profile.value?.real_name === selected.value?.real_name ? profile.value?.real_name : null)
function handleClick(event, person) {
  if (props.direct || !person.user_id) return
  event.preventDefault()
  showCard(person)
}
async function showCard(person) {
  open.value=true
  selected.value=person
  profile.value=null
  failed.value=false
  try {
    const data=await meApi.userProfile(person.user_id)
    if (selected.value?.user_id===person.user_id) profile.value=data
  } catch {
    if (selected.value?.user_id===person.user_id) failed.value=true
  }
}
const initial = (name) => Array.from(name || '?')[0]
</script>

<style scoped>
.business{display:flex;flex-direction:column;align-items:center;gap:12px;overflow-wrap:anywhere}
.business strong{font-size:20px}
.participant-items { list-style:none; margin:10px 0 0; padding:0; display:flex; flex-wrap:wrap; gap:5px; justify-content:flex-start }
.participant-item, .participant-person { display:flex; padding:0; margin:0; border-radius:50%; text-decoration:none }
a.participant-person:hover, a.participant-person:focus-visible { outline:2px solid var(--accent); outline-offset:1px }
.participant-avatar { width:34px; height:34px; box-sizing:border-box; border-radius:50%; overflow:hidden }
.participant-avatar-default {
  display: inline-flex; align-items: center; justify-content: center; font-size: 14px;
  color: var(--muted); background: var(--glass); border: 1px solid var(--line);
}
.participant-count { margin: 0; font-weight: 650; }
</style>
