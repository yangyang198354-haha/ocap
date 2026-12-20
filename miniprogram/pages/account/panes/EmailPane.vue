<template>
  <view class="wb">
    <UiState v-if="loading || failed" :loading="loading" :error="failed" @retry="load" />
    <view v-else class="wb-card">
      <view class="wb-title">邮箱验证</view>
      <view class="ui-help">当前邮箱：{{ saved || '未填写' }}</view>
      <view class="ui-label">1 · 确认邮箱地址</view>
      <input v-model="email" class="wb-field" placeholder="邮箱" maxlength="254" :disabled="busy" @input="issue=''; code=''" />
      <button v-if="!ready" class="wb-button main" :disabled="busy" @click="saveEmail">保存邮箱</button>
      <view v-else-if="verified" class="wb-tag APPROVED">邮箱已验证</view>
      <template v-else>
        <view class="ui-label">2 · 输入邮箱验证码</view>
        <view class="ui-help">验证码将发送至已保存的邮箱，验证后可用于找回密码。</view>
        <view class="ui-row">
          <input :value="code" @input="code=numericInput($event)" class="wb-field ui-grow" maxlength="6" type="number" placeholder="验证码" />
          <CodeButton :key="saved" label="发送验证码" purpose="EMAIL_VERIFY" :disabled="busy" @error="issue=$event" />
        </view>
        <button class="wb-button main mt-16" :disabled="busy" @click="verify">验证</button>
      </template>
      <view class="ui-error" v-if="issue">{{ issue }}</view>
    </view>
  </view>
</template>
<script setup>
import { numericInput } from '@/utils/sms'
import { computed,onMounted,ref } from 'vue'
import { api } from '@/utils/api'
import { useAuthStore } from '@/store/auth'
import { toast } from '@/utils/workbench'
import CodeButton from '@/components/CodeButton.vue'
import UiState from '@/components/UiState.vue'
const emit=defineEmits(['verified'])
const auth=useAuthStore()
const email=ref(''),saved=ref(''),code=ref(''),busy=ref(false),issue=ref(''),verified=ref(false),loading=ref(true),failed=ref('')
const ready=computed(()=>!!saved.value && saved.value===email.value.trim())
async function load() {
  loading.value=true
  failed.value=''
  try {
    await auth.fetchMe()
    email.value=saved.value=auth.me?.profile?.email || ''
    verified.value=auth.me?.profile?.email_state==='VERIFIED'
  } catch { failed.value='无法读取当前邮箱' }
  finally { loading.value=false }
}
async function saveEmail() {
  if (busy.value) return
  const value=email.value.trim()
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value)) {issue.value='请输入正确的邮箱';return}
  busy.value=true
  issue.value=''
  try {
    await api.updateProfile({email:value})
    saved.value=value
    code.value=''
    verified.value=false
    toast('邮箱已保存，请验证')
    await auth.fetchMe().catch(()=>null)
  } catch(e) {issue.value=e.message || '邮箱保存失败，请重试'}
  finally {busy.value=false}
}
async function verify() {
  if (busy.value || !ready.value) return
  if (!/^\d{6}$/.test(code.value)) {issue.value='请输入 6 位验证码';return}
  busy.value=true
  issue.value=''
  try {
    await api.verifyEmail(saved.value,code.value)
    verified.value=true
    code.value=''
    toast('邮箱已验证')
    await auth.fetchMe().catch(()=>null)
    emit('verified')
  } catch(e) {issue.value=e.message || '邮箱验证失败，请重试'}
  finally {busy.value=false}
}
onMounted(load)
</script>
