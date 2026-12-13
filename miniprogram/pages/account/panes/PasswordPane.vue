<template>
  <view class="card">
    <view class="title">设置密码</view>
    <input v-model="current" password class="field" placeholder="当前密码（首次设置可留空）" />
    <input v-model="password" password class="field mt-16" placeholder="新密码（8~64 位，含字母和数字）" />
    <input v-model="confirm" password class="field mt-16" placeholder="再次输入新密码" />
    <button class="btn mt-16" :disabled="saving" @click="save">保存密码</button>
  </view>
</template>

<script setup>
import { ref } from 'vue'
import { api } from '@/utils/api'

const current = ref('')
const password = ref('')
const confirm = ref('')
const saving = ref(false)

async function save() {
  if (saving.value) return
  saving.value = true
  try {
    await api.setPassword({
      password: password.value,
      password_confirm: confirm.value,
      ...(current.value ? { current_password: current.value } : {})
    })
    current.value = password.value = confirm.value = ''
    uni.showToast({ title: '密码已保存', icon: 'none' })
  } catch (error) {
    uni.showToast({ title: error.message, icon: 'none' })
  } finally {
    saving.value = false
  }
}
</script>
