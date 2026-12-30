<!-- MOD-122：邮箱验证页（自 Me.vue 原 84-95、257-276 行迁移） -->
<template>
  <div class="page">
    <PageHead v-if="!mobile" title="邮箱验证" />
    <p v-if="mobile && loading" role="status">加载中…</p>
    <p v-else-if="mobile && failure" role="alert">{{ failure }} <el-button @click="loadProfile">重试</el-button></p>
    <div v-else class="card">
      <p class="muted">当前邮箱：{{ profile.email || '未填写' }}</p>
      <div class="row">
        <el-input v-model="email" type="email" @input="emailCode=''" placeholder="邮箱" style="max-width: 260px" />
        <el-button v-if="!mobile || !ready" :disabled="mobile && !email.trim()" @click="saveEmail">保存邮箱</el-button>
      </div>
      <p v-if="mobile && ready && profile.email_state==='VERIFIED'" role="status">邮箱已验证</p>
      <div v-else-if="!mobile || ready" class="row" style="margin-top: 8px">
        <small v-if="mobile">验证码将发送至已保存的邮箱，验证后可用于找回密码。</small>
        <el-button @click="sendEmailCode">发送验证码到当前邮箱</el-button>
        <el-input v-model="emailCode" placeholder="验证码" inputmode="numeric" autocomplete="one-time-code" maxlength="6" style="max-width: 140px" />
        <el-button @click="verifyEmail">验证</el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, computed } from 'vue'
const mobile = inject('mobileAccount', ref(false))
import PageHead from '@/shared/PageHead.vue'
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { meApi } from '@/shared/api'
import { errorText } from '@/shared/format'
import { useProfile } from './useProfile'

const { profile, loadProfile, loading, failure } = useProfile()
const email = ref('')
const emailCode = ref('')

const ready=computed(()=>!!profile.email && email.value.trim()===profile.email)
onMounted(async()=>{
  await loadProfile()
  if (mobile.value) email.value=profile.email || ''
})

async function saveEmail() {
  try {
    Object.assign(profile, await meApi.updateProfile({ email: email.value.trim() || null }))
    ElMessage.success('邮箱已保存，请验证')
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function sendEmailCode() {
  try {
    await meApi.sendCode('EMAIL_VERIFY')
    ElMessage.success('验证码已发送')
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function verifyEmail() {
  try {
    await meApi.verifyEmail(emailCode.value)
    ElMessage.success('邮箱已验证')
    loadProfile()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}
</script>
