<template>
  <nav class="personal-nav" aria-label="个人服务">
    <router-link v-for="item in links" :key="item.path" :to="item.path"
      :class="{ chosen: current === item.key }" :aria-current="current === item.key ? 'page' : undefined">
      <PersonalIcon :name="item.icon" />{{ item.name }}
      <span v-if="item.key==='residents' && housing.pendingReviewCount" class="personal-dot" aria-label="有待确认申请" />
    </router-link>
  </nav>
</template>
<script setup>
import PersonalIcon from '@/portal/parts/PersonalIcon.vue'
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useHousingStore } from '@/stores/housing'

const route = useRoute()
const housing = useHousingStore()
const links = [
  { key:'home', name:'我的家', icon:'home', path:'/units' },
  { key:'verify', name:'房屋关联申请', icon:'verify', path:'/units/pick?guide=1' },
  { key:'residents', name:'同住管理', icon:'people', path:'/units/applications?tab=linked' },
  { key:'profile', name:'个人资料', icon:'user', path:'/me/profile?edit=1' },
  { key:'settings', name:'系统设置', icon:'paint', path:'/me/settings' }
]
const current = computed(() => {
  if (route.path === '/me/profile') return 'profile'
  if (route.path === '/units/applications' || route.query.tab === 'review') return 'residents'
  if (['/units','/me/identity'].includes(route.path)) return 'home'
  return route.path.startsWith('/units/') ? 'verify' : 'settings'
})
</script>
