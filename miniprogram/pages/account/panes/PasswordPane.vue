<template>
  <view class="wb"><view class="wb-card">
    <view class="wb-title">设置密码</view>
    <template v-if="!first">
    <view class="ui-help">首次设置请留空当前密码。修改密码时，先输入原密码。</view>
    <view class="ui-label">当前密码</view>
    <input v-model="current" password class="field" placeholder="当前密码（首次设置可留空）" />
    </template>
    <view class="ui-label">新密码</view>
    <view class="ui-help">使用 8 至 64 位字符，需包含字母和数字。</view>
    <input v-model="password" password class="field mt-16" placeholder="新密码（8~64 位，含字母和数字）" />
    <input v-model="confirm" password class="field mt-16" placeholder="再次输入新密码" />
    <view v-if="issue" class="ui-error">{{ issue }}</view>
    <button class="wb-button main mt-16" :disabled="saving" @click="save">保存密码</button>
  </view></view>
</template>

<script setup>
import { ref } from 'vue'
import { api } from '@/utils/api'

defineProps({ first: Boolean })
const emit = defineEmits(['saved'])
const issue = ref('')
const current = ref('')
const password = ref('')
const confirm = ref('')
const saving = ref(false)

async function save() {
  if (saving.value) return
  issue.value = ''
  if (!password.value || password.value !== confirm.value) { issue.value='两次输入的新密码不一致'; return }
  if (password.value.length < 8 || password.value.length > 64 || !/[a-zA-Z]/.test(password.value) || !/[0-9]/.test(password.value)) {
    issue.value = '请输入 8 至 64 位密码，需包含字母和数字'
    return
  }
  saving.value = true
  try {
    await api.setPassword({
      password: password.value,
      password_confirm: confirm.value,
      ...(current.value ? { current_password: current.value } : {})
    })
    current.value = password.value = confirm.value = ''
    emit('saved')
    uni.showToast({ title: '密码已保存', icon: 'none' })
  } catch (error) {
    issue.value = error.message || '请核对密码并重试'
  } finally {
    saving.value = false
  }
}
</script>
