<template>
  <AuthShell surface="portal" subtitle="找回密码">
    <div class="card auth-form-card">
      <template v-if="complete">
        <h2>密码已重置</h2>
        <p class="muted">请使用手机号或红枫号和新密码重新登录。</p>
        <router-link to="/login">返回登录</router-link>
      </template>
      <form v-else @submit.prevent="submit">
        <p class="muted" style="margin-bottom: 16px">通过注册时填写的邮箱或已验证邮箱找回密码。未绑定邮箱时，可使用手机号验证码登录后设置密码。</p>
        <label for="recovery-email">邮箱</label>
        <el-input id="recovery-email" v-model="form.email" type="email" autocomplete="email" placeholder="注册邮箱或已验证邮箱" maxlength="254" />
        <label for="recovery-code">邮箱验证码</label>
        <div class="row" style="margin: 10px 0">
          <el-input id="recovery-code" v-model="form.code" inputmode="numeric" autocomplete="one-time-code" placeholder="6 位验证码" maxlength="6" />
          <el-button :disabled="left > 0 || sending" @click="send">{{ left ? `${left}s` : '获取验证码' }}</el-button>
        </div>
        <label for="recovery-password">新密码</label>
        <el-input id="recovery-password" v-model="form.password" type="password" autocomplete="new-password" placeholder="新密码（须包含字母和数字）" show-password maxlength="128" />
        <label for="recovery-confirm">确认新密码</label>
        <el-input id="recovery-confirm" v-model="form.confirm" type="password" autocomplete="new-password" placeholder="再次输入新密码" show-password maxlength="128" />
        <el-button type="primary" native-type="submit" :loading="loading" style="width: 100%; margin: 16px 0">重置密码</el-button>
        <router-link to="/login">返回登录</router-link>
      </form>
    </div>
  </AuthShell>
</template>

<script setup>
import { onBeforeUnmount, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import AuthShell from '@/brand/AuthShell.vue'
import { authApi } from '@/shared/api'
import { errorText } from '@/shared/format'

const form = reactive({ email: '', code: '', password: '', confirm: '' })
const loading = ref(false), sending = ref(false), complete = ref(false), left = ref(0)
let timer
onBeforeUnmount(() => clearInterval(timer))
async function send() {
  if (sending.value || left.value) return
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) return ElMessage.error('请输入有效邮箱')
  sending.value = true
  try {
    const result = await authApi.sendCode(form.email.trim(), 'PASSWORD_RESET', 'EMAIL')
    left.value = result.resend_after || 60
    clearInterval(timer)
    timer = setInterval(() => { if (--left.value <= 0) clearInterval(timer) }, 1000)
    ElMessage.success('验证码已发送，请查看邮箱')
  } catch (e) { ElMessage.error(errorText(e)) }
  finally { sending.value = false }
}
async function submit() {
  if (loading.value) return
  if (!/^\d{6}$/.test(form.code)) return ElMessage.error('请输入 6 位邮箱验证码')
  if (!form.password || form.password !== form.confirm) return ElMessage.error('两次输入的密码不一致')
  loading.value = true
  try {
    await authApi.resetPassword(form.email.trim(), form.code, form.password, form.confirm)
    form.password = form.confirm = form.code = ''
    complete.value = true
  } catch (e) { ElMessage.error(errorText(e)) }
  finally { loading.value = false }
}
</script>
