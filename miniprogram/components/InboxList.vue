<template>
  <view class="inbox-list">
    <view class="inbox-tabs">
      <view v-for="group in box.groups" :key="group.key" class="inbox-tab" role="button"
            :class="{ chosen: selected === group.key }" :aria-pressed="selected === group.key"
            @click="selected = group.key">{{ group.label }} {{ group.count }}</view>
    </view>
    <view v-for="item in visible" :key="item.key" class="inbox-row" :class="'home-' + item.type"
          role="button" @click="$emit('open', item.mini)">
      <view class="inbox-meta">
        <text class="inbox-label">{{ item.label }}</text>
        <text :class="{ urgent: item.urgent }">{{ item.time }}</text>
        <text class="inbox-go">{{ item.action }} ›</text>
      </view>
      <view class="inbox-title" v-if="item.type === 'review'">同住人申请 <text class="count">{{ item.count }}</text> 条</view>
      <view class="inbox-title" v-else>{{ item.title }}</view>
      <view class="muted">{{ item.sub }}</view>
    </view>
  </view>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
const props = defineProps({ box: Object, initial: String, limit: Number })
defineEmits(['open'])
const selected = ref(props.initial || 'all')
watch(() => props.box, value => {
  if (!value.groups.some(g => g.key === selected.value)) selected.value = 'all'
})
const visible = computed(() => props.box.list.filter(x => selected.value === 'all' || x.type === selected.value).slice(0, props.limit))
</script>
<style scoped>
.inbox-tabs,.inbox-meta { display:flex; flex-wrap:wrap; align-items:center; gap:5px; font-size:12px; color:var(--muted) }
.inbox-tabs { margin:8px 0 }
.inbox-tab { padding:7px 5px; border-radius:var(--radius-sm) }
.chosen,.inbox-go { color:var(--accent-text); font-weight:600 }
.chosen { background:var(--glass) }
.inbox-row { padding:11px 0; border-top:1px solid var(--line); overflow-wrap:anywhere }
.inbox-row:last-child { padding-bottom:2px }
.home-approval .inbox-label { background:var(--inbox-approval) }
.home-review .inbox-label { background:var(--inbox-review) }
.home-advance .inbox-label,.home-survey .inbox-label { background:var(--inbox-advance) }
.inbox-label { background:var(--inbox-vote); padding:3px 7px; color:var(--text); border-radius:var(--radius-sm) }
.inbox-go { margin-left:auto }
.inbox-title { margin:6px 0 2px; font-size:15px; font-weight:600 }
.urgent { color:var(--danger) }
.muted { font-size:12px; color:var(--muted) }
</style>
