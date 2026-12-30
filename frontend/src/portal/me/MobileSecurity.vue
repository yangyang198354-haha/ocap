<template>
  <div class="card security">
    <p v-if="loading" role="status">正在加载账号信息…</p>
    <p v-else-if="failure" role="alert">{{ failure }} <el-button @click="loadProfile">重试</el-button></p>
    <template v-else>
      <MapleId v-if="profile.maple_id" :profile="profile" @saved="Object.assign(profile,$event)" />
      <router-link v-for="[key,label,value] in rows" :key="key" :to="'/me/'+key">
        {{ label }}<small>{{ value }}</small><span aria-hidden="true">›</span>
      </router-link>
    </template>
  </div>
</template>
<script setup>
import { computed, onMounted } from 'vue'
import MapleId from './MapleId.vue'
import { useProfile } from './useProfile'
const {profile,loadProfile,loading,failure}=useProfile()
onMounted(loadProfile)
const rows=computed(()=>[
  ['phone','绑定手机',profile.phone?.replace(/^(\d{3})\d{4}(\d{4})$/, '$1****$2') || '未绑定'],
  ['password','设置密码',profile.has_password==null?'':profile.has_password?'已设置':'未设置'],
  ['email','邮箱验证',profile.email || '未填写'],
  ['cancel','账号注销','']
])
</script>
<style scoped>
.security a { display:grid; grid-template-columns:auto minmax(0,1fr) auto; align-items:center; gap:12px; min-height:56px; padding:10px 0; color:var(--text); text-decoration:none }
.security a + a { border-top:1px solid var(--line) }
.security small { text-align:right; color:var(--muted); overflow-wrap:anywhere }
.security a:last-child { color:var(--danger) }
</style>
