<template>
  <nav class="personal-nav" aria-label="业委会协作">
    <router-link v-for="entry in links" :key="entry[0]" :to="entry[0]"
                 :class="{chosen: current === entry[0]}"><UiIcon :name="entry[1]" />{{ entry[2] }}</router-link>
  </nav>
</template>
<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import UiIcon from '../UiIcon.vue'
const route = useRoute()
const current = computed(() => route?.path === '/claims' && route.query.action
  ? '/claims?action='+route.query.action : route?.path)
const links = [
  ['/workbench','chart','我的工作台'], ['/tasks','task','审批待办'], ['/claims','doc','费用申请'],
  ['/claims?action=create','receipt','新建申请'], ['/claims?action=settle','wallet','备用金核销'], ['/income','income','收入管理']
]
</script>
