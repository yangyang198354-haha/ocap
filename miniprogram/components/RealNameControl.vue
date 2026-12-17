<template>
  <view class="visibility">
    <view class="eye-icon" :style="icons.eye" />
    <view class="visibility-copy">
      <view>展示实名</view>
      <view class="visibility-hint">{{ hint }}</view>
    </view>
    <switch v-if="profile.can_show_real_name" :checked="shown" :disabled="saving || disabled"
            :color="accent" @change="toggle($event.detail.value)" />
  </view>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { api } from '@/utils/api'
import { useAccountTheme } from '@/utils/accountTheme'
import { useAuthStore } from '@/store/auth'

const props = defineProps({ profile: { type: Object, required: true }, disabled: Boolean })
const emit = defineEmits(['saved', 'busy'])
const { accent, icons } = useAccountTheme()
const auth = useAuthStore()
const saving = ref(false)
const shown = ref(false)
watch(() => props.profile.real_name_visible, value => { shown.value = Boolean(value) }, { immediate: true })
const hint = computed(() => {
  if (!props.profile.can_show_real_name) return '仅已验证产权业主可设置'
  return shown.value ? '主页将展示实名：' + (props.profile.real_name || '（未取到清册姓名）') : '主页仅展示昵称'
})
async function toggle(value) {
  if (saving.value || props.disabled || !props.profile.can_show_real_name) return
  saving.value = true
  emit('busy', true)
  shown.value = Boolean(value)
  try {
    const fields = { real_name_visible: shown.value }
    const result = await api.updateProfile(fields)
    emit('saved', { ...fields, ...result })
    await auth.fetchMe().catch(() => null)
    uni.showToast({ title: '已保存', icon: 'none' })
  } catch (error) {
    shown.value = Boolean(props.profile.real_name_visible)
    uni.showToast({ title: error.message, icon: 'none' })
  } finally {
    saving.value = false
    emit('busy', false)
  }
}
</script>

<style scoped>
.visibility { display: flex; align-items: center; min-height: 134rpx; font-size: 30rpx; color: var(--text); }
.eye-icon { width: 36rpx; height: 36rpx; margin-right: 20rpx; flex: none; background-size: contain; }
.visibility-copy { flex: 1; overflow-wrap: anywhere; }
.visibility-hint { font-size: 24rpx; color: var(--muted); }
</style>
