<script setup>
import { computed } from 'vue'

const props = defineProps({ items: Array, filter: String, limit: Number })
defineEmits(['open'])
const rows = computed(() => props.items.filter(x => props.filter === 'all' || x.type === props.filter).slice(0, props.limit))
</script>

<template>
  <router-link v-for="x in rows" :key="x.key" class="inbox-row" :to="x.web"
               :style="{ '--ink': x.color }" @click="$emit('open')">
    <span class="inbox-tag">{{ x.label }}</span>
    <span class="inbox-copy"><b>{{ x.title }}</b><small>{{ x.sub }}</small></span>
    <span class="inbox-time" :class="{ 'inbox-urgent': x.urgent }">{{ x.time }}</span>
    <span class="inbox-action">{{ x.action }} →</span>
  </router-link>
</template>
