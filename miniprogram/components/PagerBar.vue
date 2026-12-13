<template>
  <view v-if="total > 0" class="card pager">
    <text class="muted">共 {{ total }} 条</text>
    <picker v-if="sizable" :range="sizes" :value="sizes.indexOf(pageSize)" @change="$emit('size', sizes[$event.detail.value])">
      <view class="pager-control">{{ pageSize }} 条/页</view>
    </picker>
    <button class="pager-control" :class="{ 'is-disabled': atFirstPage }" :disabled="atFirstPage" @click="$emit('page', page - 1)">上一页</button>
    <picker :range="pages" :value="page - 1" @change="$emit('page', Number($event.detail.value) + 1)">
      <view class="pager-control">{{ page }} / {{ pages.length }}</view>
    </picker>
    <button class="pager-control" :class="{ 'is-disabled': atLastPage }" :disabled="atLastPage" @click="$emit('page', page + 1)">下一页</button>
  </view>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  total: { type: Number, default: 0 },
  page: { type: Number, default: 1 },
  pageSize: { type: Number, default: 20 },
  sizable: { type: Boolean, default: true }
})
defineEmits(['page', 'size'])
const sizes = [20, 50, 100]
const pages = computed(() => Array.from({ length: Math.max(1, Math.ceil(props.total / props.pageSize)) }, (_, index) => index + 1))
const atFirstPage = computed(() => props.page <= 1)
const atLastPage = computed(() => props.page >= pages.value.length)
</script>

<style scoped>
.pager { display: flex; align-items: center; justify-content: center; flex-wrap: wrap; gap: 6px; }
.pager-control { padding: 4px 8px; line-height: 28px; font-size: 13px; color: var(--text); background: var(--glass); margin: 0; border-radius: var(--radius-btn); }
.pager-control::after { border: 0; }
.pager-control.is-disabled { opacity: .48; }
</style>
