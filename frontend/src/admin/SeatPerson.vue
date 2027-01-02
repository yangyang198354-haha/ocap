<template>
  <div class="person">
    <span v-if="!audit" aria-hidden="true">{{ person(row).slice(0, 1) }}</span>
    <div>
      <strong v-if="!audit">{{ person(row) }}</strong>
      <router-link v-if="row.user?.id" :to="'/users/' + row.user.id + '/profile'" target="_blank" rel="noopener">
        {{ nickname(row) || '用户' }}（#{{ row.user.id }}）
      </router-link>
      <small v-else>{{ audit ? nickname(row) || '—' : '未关联账号' }}</small>
    </div>
  </div>
</template>
<script setup>
import { person, nickname } from './seats'
defineProps({ row: Object, audit: Boolean })
</script>
<style scoped>
.person { display:flex; align-items:center; gap:9px; overflow-wrap:anywhere; line-height:1.55; }
.person span { flex:none; background:var(--tint); color:var(--accent-text); display:grid; place-items:center; width:34px; height:34px; border-radius:50%; font-weight:600; }
strong { display:block; color:var(--text); font-size:14px; }
a,small { color:var(--muted); font-size:12px; }
a:hover { color:var(--accent-text); text-decoration:underline; }
</style>
