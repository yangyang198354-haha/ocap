<template>
  <AdminLoginShell>
    <form id="admin-password-login" method="post" @submit.prevent="login" :aria-busy="loading">
      <div class="form-row">
        <label class="field-label" for="admin-login-username">管理员账号</label>
        <div class="input-wrap">
          <svg class="form-icon" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><use href="#admin-login-user" /></svg>
          <input id="admin-login-username" v-model="username" name="username" autocomplete="username" placeholder="请输入管理员账号" required :readonly="loading" />
        </div>
      </div>
      <div class="form-row">
        <label class="field-label" for="admin-login-password">登录密码</label>
        <div class="input-wrap">
          <svg class="form-icon" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><use href="#admin-login-lock" /></svg>
          <input id="admin-login-password" v-model="password" name="password" :type="showPassword ? 'text' : 'password'" autocomplete="current-password" placeholder="请输入登录密码" required :readonly="loading" />
          <button class="reveal" type="button" :aria-label="showPassword ? '隐藏密码' : '显示密码'" :aria-pressed="showPassword" @click="showPassword = !showPassword">
            <svg aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><use href="#admin-login-eye" /></svg>
          </button>
        </div>
      </div>
      <label class="remember-row">
        <input v-model="remember" type="checkbox" name="remember_me" :disabled="loading" />
        <span>记住登录状态 15 天</span>
      </label>
      <button class="sign-in" type="submit" :disabled="loading">
        <span>{{ loading ? '正在登录…' : '登录管理后台' }}</span>
        <svg v-if="!loading" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7"><use href="#admin-login-arrow" /></svg>
      </button>
    </form>
    <div class="admin-privacy"><PrivacyReader /></div>
  </AdminLoginShell>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { admin } from '@/shared/api'
import { setToken } from '@/shared/http'
import { errorText } from '@/shared/format'
import { useAdminThemeStore } from '@/theme/adminStore'
import PrivacyReader from '@/shared/PrivacyReader.vue'
import AdminLoginShell from '@/brand/AdminLoginShell.vue'
import { saveAdminName } from './adminSession'

const router = useRouter()
const username = ref('')
const password = ref('')
const loading = ref(false)
const showPassword = ref(false)
const remember = ref(false)

async function login(event) {
  if (loading.value) return
  const fields = event ? new FormData(event.currentTarget) : null
  const account = fields?.get('username') ?? username.value
  const secret = fields?.get('password') ?? password.value
  loading.value = true
  try {
    const result = await admin.login(account, secret, remember.value)
    setToken(result.token, true)
    saveAdminName(result.admin?.username)
    await useAdminThemeStore().reconcile()
    ElMessage.success('登录成功')
    router.replace('/admin')
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.admin-privacy { text-align: center; margin-top: 12px }
.remember-row { display: flex; align-items: center; gap: 8px; margin: 2px 0 10px; font-size: 13px; color: var(--muted); cursor: pointer; user-select: none; }
.remember-row input { width: 15px; height: 15px; accent-color: var(--brand); cursor: pointer; }
</style>
