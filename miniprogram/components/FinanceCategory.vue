<template>
  <view class="category-field">
    <view class="wb-field wb-pair" role="button" @click="toggle">
      <text>{{ label }} · {{ modelValue || '请选择' }}</text><text>{{ open ? '收起' : '选择 ›' }}</text>
    </view>
    <view v-if="open" class="category-options">
      <input v-model="query" class="wb-field" placeholder="输入关键词筛选" />
      <view v-if="!matches.length" class="wb-note">{{ options.length ? '没有匹配的类型' : '类型暂不可用，请返回刷新' }}</view>
      <view v-for="name in matches" :key="name" class="wb-pair category-option" role="button" @click="choose(name)">
        {{ name }}<text v-if="modelValue === name">✓</text>
      </view>
    </view>
  </view>
</template>
<script setup>
import { computed, ref } from 'vue'
const props = defineProps({ label:String, modelValue:String, options:{type:Array,required:true} })
const emit = defineEmits(['update:modelValue'])
const query = ref(''), open = ref(false)
const matches = computed(() => props.options.filter(name => name.includes(query.value.trim())))
function toggle() { query.value=''; open.value=!open.value }
function choose(name) { emit('update:modelValue', name); toggle() }
</script>
<style scoped>
.category-options { padding:16rpx; border:1px solid var(--line); border-radius:var(--radius-sm); background:var(--surface) }
.category-option { min-height:84rpx; border-bottom:1px solid var(--line); color:var(--accent-text) }
</style>
