<template>
  <ProfileSheet title="生日" confirm :busy="busy" @close="$emit('close')" @confirm="submit">
    <picker-view class="birthday-picker" :value="indices" indicator-style="height: 44px"
                 :mask-style="mask" @change="change" @pickstart="rolling = true" @pickend="rolling = false">
      <picker-view-column v-for="(column, index) in columns" :key="index">
        <view v-for="item in column" :key="item" class="date-item">{{ item }}</view>
      </picker-view-column>
    </picker-view>
    <view v-if="value" role="button" class="clear-date" @click="!busy && $emit('save', null)">不填写生日</view>
  </ProfileSheet>
</template>

<script setup>
import { computed, ref } from 'vue'
import ProfileSheet from './ProfileSheet.vue'

const props = defineProps({ value: String, busy: Boolean })
const emit = defineEmits(['close', 'save'])
const now = new Date()
const [year, month, day] = (props.value || '2000-01-01').split('-').map(Number)
const firstYear = Math.min(1900, year)
const indices = ref([year - firstYear, month - 1, day - 1])
const rolling = ref(false)
const mask = 'background-image:linear-gradient(to bottom,var(--overlay),transparent),linear-gradient(to top,var(--overlay),transparent)'
const years = Array.from({ length: now.getFullYear() - firstYear + 1 }, (_, i) => (firstYear + i) + '年')
const months = Array.from({ length: 12 }, (_, i) => (i + 1) + '月')
const daysIn = (y, m) => new Date(firstYear + y, m + 1, 0).getDate()
const columns = computed(() => {
  const [y, m] = indices.value
  return [years, months, Array.from({ length: daysIn(y, m) }, (_, i) => (i + 1) + '日')]
})
function change(event) {
  const [y, m, d] = event.detail.value
  indices.value = [y, m, Math.min(d, daysIn(y, m) - 1)]
}
function submit() {
  if (rolling.value || props.busy) return
  const [y, m, d] = indices.value
  if (new Date(firstYear + y, m, d + 1) > now) {
    uni.showToast({ title: '生日不能晚于今天', icon: 'none' })
    return
  }
  emit('save', [firstYear + y, m + 1, d + 1].map(n => String(n).padStart(2, '0')).join('-'))
}
</script>

<style scoped>
.birthday-picker { width: 100%; height: 220px; margin: 24rpx 0; color: var(--text); }
.date-item { line-height: 44px; font-size: 32rpx; text-align: center; }
.clear-date { text-align: center; color: var(--muted); font-size: 30rpx; line-height: 96rpx; }
</style>
