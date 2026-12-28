<template>
  <div class="participant-list">
    <p v-if="mode === 'DESIGNATED'" class="muted">无表决参与人</p>
    <template v-else>
      <p class="participant-count">已参与 {{ items.length }} 人</p>
      <small v-if="items.length" class="muted">点击头像查看名片。仅显示本人允许公开的实名，名单不显示个人表决选项。</small>
      <p v-if="!items.length" class="muted">暂无人参与</p>
      <ul v-else class="participant-items">
        <li v-for="(p, index) in items" :key="index" class="participant-item">
          <RouterLink v-if="p.user_id" :to="`/users/${p.user_id}/profile`" class="participant-person" @click.capture.exact.prevent="showCard(p)">
            <AuthImage v-if="p.avatar_url" :src="p.avatar_url" :alt="p.display_name" :size="44" class="participant-avatar" />
            <span v-else class="participant-avatar participant-avatar-default" aria-hidden="true">{{ initial(p.display_name) }}</span>
            <span class="participant-name">{{ p.real_name || p.display_name }}</span>
            <small v-if="p.real_name && p.real_name !== p.display_name" class="muted">{{ p.display_name }}</small>
          </RouterLink>
          <template v-else>
            <AuthImage v-if="p.avatar_url" :src="p.avatar_url" :alt="p.display_name" :size="44" class="participant-avatar" />
            <span v-else class="participant-avatar participant-avatar-default" aria-hidden="true">{{ initial(p.display_name) }}</span>
            <span class="participant-name">{{ p.real_name || p.display_name }}</span>
            <small v-if="p.real_name && p.real_name !== p.display_name" class="muted">{{ p.display_name }}</small>
          </template>
          <span class="muted mono">{{ formatDateTime(p.voted_at) }}</span>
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
        <small class="muted">{{ formatDateTime(selected.voted_at) }} 参与</small>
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
import { formatDateTime } from '@/shared/format'

defineProps({
  items: { type: Array, default: () => [] },
  mode: { type: String, default: 'HALF_MAJORITY' }
})

const open=ref(false), selected=ref(null), profile=ref(null), failed=ref(false)
const publicName = computed(() => profile.value?.real_name === selected.value?.real_name ? profile.value?.real_name : null)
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
const initial = (name) => String(name || '?').slice(0, 1)
</script>

<style scoped>
.business{display:flex;flex-direction:column;align-items:center;gap:12px;overflow-wrap:anywhere}
.business strong{font-size:20px}
.participant-items { list-style: none; margin: 8px 0 0; padding: 0; display:grid; grid-template-columns:repeat(auto-fill,minmax(145px,1fr)); gap:10px; max-height:460px; overflow:auto; }
.participant-item { background:var(--tint); padding:14px 5px; border-radius:var(--radius-md); text-align:center; overflow-wrap:anywhere; display:flex; flex-direction:column; align-items: center; gap: 10px; }
.participant-person { display:inline-flex; flex-direction:column; max-width:100%; align-items: center; gap: 10px; color: inherit; text-decoration: none; }
.participant-person:hover .participant-name { text-decoration: underline; }
.participant-avatar { width: 44px; height: 44px; flex: none; border-radius: 50%; }
.participant-avatar-default {
  display: inline-flex; align-items: center; justify-content: center; font-size: 14px;
  color: var(--muted); background: var(--glass); border: 1px solid var(--line);
}
.participant-item .mono{font-size:12px}
.participant-count { margin: 0; font-weight: 650; }
</style>
