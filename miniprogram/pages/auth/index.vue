<template>
  <ThemeRoot auth>
    <view class="wb">
    <view class="wb-hero reset-hero">
      <image class="reset-sky" mode="scaleToFill" aria-hidden="true" :src="'/static/me/'+theme.current+'.jpg'" />
      <view class="wb-note">赛博红枫</view>
      <view class="ui-heading">找回密码</view>
      <view class="wb-note">验证邮箱后设置新密码</view>
    </view>
    <view v-if="complete" class="wb-card">
      <view class="title">密码已重置</view>
      <view class="muted">请使用手机号或红枫号和新密码重新登录。</view>
      <button class="btn mt-16" @click="back">返回登录</button>
    </view>
    <view v-else class="wb-card">
      <view class="muted">通过注册时填写的邮箱或已验证邮箱找回密码。未绑定邮箱时，可使用手机号验证码登录后设置密码。</view>
      <view class="muted">邮箱用于发送验证码和验证账号。<text class="link" @click="openPrivacy">阅读{{ PRIVACY_BOOK }}</text></view>
      <view class="ui-label">邮箱地址</view>
      <input v-model="form.email" class="field mt-16" placeholder="注册邮箱或已验证邮箱" />
      <view class="row mt-16">
        <input :value="form.code" @input="form.code=numericInput($event)" class="field verification-code" placeholder="6 位邮箱验证码" type="number" maxlength="6" />
        <button class="btn btn--compact btn--secondary" :disabled="sending || left > 0" @click="send">{{ left ? left + 's' : '获取验证码' }}</button>
      </view>
        <input v-model="form.password" class="field mt-16" password maxlength="128" placeholder="新密码（须包含字母和数字）" />
        <input v-model="form.confirm" class="field mt-16" password maxlength="128" placeholder="再次输入新密码" />
      <view v-if="issue" class="ui-error">{{ issue }}</view>
      <button class="wb-button main mt-16" :disabled="saving" @click="submit">重置密码</button>
      <view class="ui-inline mt-16" @click="back">返回登录</view>
    </view>
    </view>
  </ThemeRoot>
</template>

<script setup>
import { PRIVACY_BOOK, PRIVACY_URL } from '@/utils/privacy'
import { numericInput } from '@/utils/sms'
import { onBeforeUnmount, reactive, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { api } from '@/utils/api'
import { useThemeStore } from '@/store/theme'

const issue = ref('')
const complete = ref(false)
const saving = ref(false)
const sending = ref(false)
const left = ref(0)
const form = reactive({ email: '', code: '', password: '', confirm: '' })
const theme = useThemeStore()
let timer

function toast(title) {
  issue.value = title
  uni.showToast({ title, icon: 'none' })
}

function openPrivacy() { uni.navigateTo({ url: PRIVACY_URL }) }

function back() {
  uni.reLaunch({ url: '/pages/login/index' })
}

async function send() {
  if (sending.value || left.value) return
  issue.value=''
  const email = form.email.trim()
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return toast('请输入有效邮箱')
  sending.value = true
  try {
    const data = await api.sendCode(email, 'PASSWORD_RESET', 'EMAIL')
    left.value = data?.resend_after || 60
    timer = setInterval(() => { if (--left.value <= 0) clearInterval(timer) }, 1000)
    uni.showToast({title:'验证码已发送，请查看邮箱',icon:'none'})

  } catch (error) {
    toast(error.message)
  } finally {
    sending.value = false
  }
}

async function submit() {
  if (saving.value) return
  issue.value=''
  if (!/^\d{6}$/.test(form.code)) return toast('请输入 6 位邮箱验证码')
  if (!form.password || form.password !== form.confirm) return toast('两次输入的密码不一致')
  saving.value = true
  try {
    await api.resetPassword(form.email.trim(), form.code, form.password, form.confirm)
    form.password = form.confirm = form.code = ''
    complete.value = true
  } catch (error) {
    toast(error.message)
  } finally {
    saving.value = false
  }
}

onLoad(query => {
  if (query?.mode !== 'reset') return uni.reLaunch({ url: '/pages/login/index?mode=register' })
  uni.setNavigationBarTitle({ title: '找回密码' })
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<style scoped>
.reset-hero { isolation:isolate; }
.reset-sky { position:absolute; inset:0; width:100%; height:100%; z-index:-1; }
.verification-code { flex: 1; min-width: 90px; }
</style>
