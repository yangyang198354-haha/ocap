<!-- MOD-122：账号注销页（自 Me.vue 原 97-106、278-288 行迁移；二次确认 confirmDanger('cancelAccount') 不变） -->
<template>
  <div class="page">
    <PageHead v-if="!mobile" title="账号注销" />
    <p v-if="mobile && loading" role="status">正在核对绑定状态…</p>
    <p v-else-if="mobile && failure" role="alert">{{ failure }} <el-button @click="loadProfile">重试</el-button></p>
    <div v-else-if="mobile && (!checking || !profile.phone)" class="card">
      <h2>注销后将无法登录此账号</h2>
      <p>历史记录将保留。注销前请确认已处理完待办事务。</p>
      <template v-if="!profile.phone">
        <p>注销需要验证本人手机号，请先绑定手机。</p>
        <router-link to="/me/phone">绑定手机 ›</router-link>
      </template>
      <div v-else class="row">
        <p>下一步将验证已绑定的手机，最后还需本人确认。</p>
        <el-button type="primary" @click="router.replace('/me/settings?tab=security')">保留账号</el-button>
        <el-button type="danger" plain @click="checking=true">继续注销</el-button>
      </div>
    </div>
    <div v-else class="card">
      <p class="muted">注销后账号将不可登录，历史记录保留。需输入已绑定的手机号和验证码；未绑定手机号请先绑定。</p>
      <div class="row">
        <el-input v-model="cancel.phone" placeholder="已绑定的手机号" inputmode="tel" maxlength="11" style="max-width: 160px" />
        <el-button @click="sendCancelCode">发送注销验证码</el-button>
        <el-input v-model="cancel.code" placeholder="验证码" inputmode="numeric" autocomplete="one-time-code" maxlength="6" style="max-width: 140px" />
        <el-button type="danger" @click="cancelAccount">确认注销</el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, onMounted, ref } from 'vue'
import { useProfile } from './useProfile'
const mobile = inject('mobileAccount', ref(false))
const checking = ref(false)
const { profile, loading, failure, loadProfile } = useProfile()
onMounted(() => { if (mobile.value) loadProfile() })
import PageHead from '@/shared/PageHead.vue'
import { reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { meApi } from '@/shared/api'
import { SMS_CODE_SENT } from '../../../../shared/sms.mjs'
import { useAuthStore } from '@/stores/auth'
import { useHousingStore } from '@/stores/housing'
import { errorText } from '@/shared/format'
import { confirmDanger } from '@/shared/confirm'

const router = useRouter()
const auth = useAuthStore()
const cancel = reactive({ phone: '', code: '' })

async function sendCancelCode() {
  try {
    await meApi.sendCode('CANCEL')
    ElMessage.success(SMS_CODE_SENT)
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function cancelAccount() {
  if (!(await confirmDanger('cancelAccount'))) return
  try {
    await meApi.cancelAccount(cancel.phone, cancel.code)
    await auth.logout()
    useHousingStore().$reset()
    ElMessage.success('账号已注销')
    router.replace('/login')
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}
</script>
