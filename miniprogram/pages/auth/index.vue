<template>
  <ThemeRoot auth>
    <view class="page-head"><view class="page-title">{{ reset ? '找回密码' : '手机号注册' }}</view></view>
    <view v-if="complete" class="card">
      <view class="title">密码已重置</view>
      <view class="muted">请使用账号或手机号和新密码重新登录。</view>
      <button class="btn mt-16" @click="back">返回登录</button>
    </view>
    <view v-else class="card">
      <view v-if="reset" class="muted">通过注册时填写的邮箱或已验证邮箱找回密码。未绑定邮箱时，可使用手机号验证码登录后设置密码。</view>
      <input v-if="reset" v-model="form.email" class="field mt-16" placeholder="注册邮箱或已验证邮箱" />
      <input v-else v-model="form.phone" class="field" placeholder="手机号" inputmode="numeric" maxlength="11" />
      <view class="row mt-16">
        <input v-model="form.code" class="field verification-code" :placeholder="reset ? '6 位邮箱验证码' : '验证码'" inputmode="numeric" maxlength="6" />
        <button class="btn btn--compact btn--secondary" :disabled="sending || left > 0" @click="send">{{ left ? left + 's' : '获取验证码' }}</button>
      </view>
      <template v-if="reset">
        <input v-model="form.password" class="field mt-16" password maxlength="128" placeholder="新密码（须包含字母和数字）" />
        <input v-model="form.confirm" class="field mt-16" password maxlength="128" placeholder="再次输入新密码" />
      </template>
      <input v-else v-model="form.email" class="field mt-16" placeholder="邮箱（选填，用于找回密码）" />
      <button class="btn mt-16" :disabled="saving" @click="submit">{{ reset ? '重置密码' : '注册并登录' }}</button>
      <view class="link mt-16" @click="back">返回登录</view>
    </view>
  </ThemeRoot>
</template>

<script setup>
import { onBeforeUnmount, reactive, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { api } from '@/utils/api'
import { showSmsCodeSent } from '@/utils/sms'
import { useAuthStore } from '@/store/auth'
import { useThemeStore } from '@/store/theme'

const reset = ref(false)
const complete = ref(false)
const saving = ref(false)
const sending = ref(false)
const left = ref(0)
const form = reactive({ phone: '', email: '', code: '', password: '', confirm: '' })
const auth = useAuthStore()
const theme = useThemeStore()
let timer

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

function back() {
  uni.reLaunch({ url: '/pages/login/index' })
}

async function send() {
  if (sending.value || left.value) return
  const email = form.email.trim()
  const phone = form.phone.trim()
  if (reset.value && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return toast('请输入有效邮箱')
  if (!reset.value && !/^\d{11}$/.test(phone)) return toast('请输入有效手机号')
  sending.value = true
  try {
    const data = await (reset.value ? api.sendCode(email, 'PASSWORD_RESET', 'EMAIL') : api.sendCode(phone, 'REGISTER'))
    left.value = data?.resend_after || 60
    timer = setInterval(() => { if (--left.value <= 0) clearInterval(timer) }, 1000)
    if (reset.value) toast('验证码已发送，请查看邮箱')
    else showSmsCodeSent()
  } catch (error) {
    toast(error.message)
  } finally {
    sending.value = false
  }
}

async function submit() {
  if (saving.value) return
  if (!/^\d{6}$/.test(form.code)) return toast(reset.value ? '请输入 6 位邮箱验证码' : '请输入 6 位验证码')
  if (reset.value && (!form.password || form.password !== form.confirm)) return toast('两次输入的密码不一致')
  if (!reset.value && !/^\d{11}$/.test(form.phone.trim())) return toast('请输入有效手机号')
  saving.value = true
  try {
    if (reset.value) {
      await api.resetPassword(form.email.trim(), form.code, form.password, form.confirm)
      form.password = form.confirm = form.code = ''
      complete.value = true
    } else {
      const result = await api.register(form.phone.trim(), form.code, form.email.trim() || undefined)
      auth.setAuth(result.token, result.user)
      await auth.fetchMe().catch(() => null)
      await theme.reconcileAfterLogin()
      toast('注册成功')
      uni.reLaunch({ url: result.registry_match?.pending ? '/pages/units/index' : '/pages/index/index' })
    }
  } catch (error) {
    toast(error.message)
  } finally {
    saving.value = false
  }
}

onLoad(query => {
  reset.value = query?.mode === 'reset'
  if (reset.value) uni.setNavigationBarTitle({ title: '找回密码' })
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<style scoped>
.verification-code { flex: 1; min-width: 90px; }
</style>
