<template>
  <ThemeRoot auth>
  <view class="auth-page login-aligned" :class="[`login-${themeStore.current}`, { 'is-editing': editing, 'is-paused': !visible, 'is-success': authenticated }]">
  <image class="login-scene" :src="`/static/login/${themeStore.current}-scene.jpg`" mode="aspectFill" aria-hidden="true" />
  <view v-if="terminal" class="login-binary-flow" aria-hidden="true">
    <text class="login-binary-column" style="--flow-x: 4%; --flow-time: 19s; --flow-delay: -7s">01001101011010010100101100110101</text>
    <text class="login-binary-column" style="--flow-x: 14%; --flow-time: 25s; --flow-delay: -18s">10110100101011001011010010110110</text>
    <text class="login-binary-column" style="--flow-x: 24%; --flow-time: 21s; --flow-delay: -3s">00101101001011010110100101001101</text>
    <text class="login-binary-column" style="--flow-x: 34%; --flow-time: 28s; --flow-delay: -14s">11010010110100101100110101001011</text>
    <text class="login-binary-column" style="--flow-x: 44%; --flow-time: 23s; --flow-delay: -20s">01011010010100110110100101101001</text>
    <text class="login-binary-column" style="--flow-x: 54%; --flow-time: 26s; --flow-delay: -9s">10010110100101100101011001010011</text>
    <text class="login-binary-column" style="--flow-x: 64%; --flow-time: 20s; --flow-delay: -16s">01101001011010010110100100101101</text>
    <text class="login-binary-column" style="--flow-x: 74%; --flow-time: 29s; --flow-delay: -4s">10100101101001011001010110100110</text>
    <text class="login-binary-column" style="--flow-x: 84%; --flow-time: 24s; --flow-delay: -12s">00110101001011010010110100101101</text>
    <text class="login-binary-column" style="--flow-x: 94%; --flow-time: 22s; --flow-delay: -19s">11001010011010010110101001011010</text>
  </view>
  <view class="login-brand-art" aria-hidden="true">
    <view class="login-leaf">
      <CyberMaple :theme="themeStore.current" :paused="!visible" />
    </view>
    <image class="login-wordmark" :src="`/static/login/${themeStore.current}-wordmark.png`" mode="aspectFit" />
  </view>
  <view class="auth-brand"><text class="auth-brand-name">赛博红枫</text></view>
  <view class="card login-card">
    <view class="login-heading">
      <text v-if="terminal" aria-hidden="true">&gt; </text>
      <text class="login-title">{{ terminal ? '欢迎接入' : '欢迎回家' }}</text>
      <text v-if="terminal" class="login-cursor" aria-hidden="true">_</text>
    </view>
    <button class="btn login-wechat" :disabled="busy" :loading="wechatBusy" @click="loginWechat">
      <image class="login-wechat-icon" src="/static/login/wechat.png" mode="aspectFit" aria-hidden="true" />
      <text>微信一键登录</text>
    </button>
    <view class="login-divider">其他登录方式</view>
    <view class="login-tabs" role="tablist" aria-label="登录方式">
      <button id="login-tab-code" class="login-tab" :disabled="busy" :class="{ 'is-active': mode === 'code' }" role="tab" :aria-selected="mode === 'code'" aria-controls="login-panel" @click="mode = 'code'">验证码登录</button>
      <button id="login-tab-password" class="login-tab" :disabled="busy" :class="{ 'is-active': mode === 'password' }" role="tab" :aria-selected="mode === 'password'" aria-controls="login-panel" @click="mode = 'password'">密码登录</button>
    </view>
    <view id="login-panel" role="tabpanel" :aria-labelledby="mode === 'code' ? 'login-tab-code' : 'login-tab-password'">
      <template v-if="mode === 'code'">
        <view class="login-field">
          <input :value="phone" type="number" placeholder="手机号" maxlength="11" @input="phone = numericInput($event)"
            @focus="editing = true" @blur="editing = false" :cursor-spacing="64" @confirm="send" />
        </view>
        <view class="login-field">
          <input :value="code" type="number" placeholder="验证码" maxlength="6" @input="code = numericInput($event)"
            :focus="focusCode" @focus="editing = true" @blur="editing = false; focusCode = false" :cursor-spacing="64" @confirm="loginCode" />
          <button class="login-action" :disabled="busy || sending || left > 0" :loading="sending" @click="send">{{ left ? `${left}s 后重发` : '获取验证码' }}</button>
        </view>
      </template>
      <template v-else>
        <view class="login-field">
          <input v-model="identifier" placeholder="账号或手机号" @focus="editing = true" @blur="editing = false" :cursor-spacing="64" />
        </view>
        <view class="login-field">
          <input v-model="password" :password="!reveal" placeholder="密码" @focus="editing = true" @blur="editing = false" :cursor-spacing="64" @confirm="loginPassword" />
          <button class="login-action" :aria-label="reveal ? '隐藏密码' : '显示密码'" @click="reveal = !reveal">
            <view class="login-eye" :class="{ masked: !reveal }" />
          </button>
        </view>
      </template>
    </view>
    <view class="login-options">
      <checkbox-group @change="rememberMe = $event.detail.value.includes('remember')">
        <label class="login-check"><checkbox value="remember" :checked="rememberMe" /><text>记住我（15 天）</text></label>
      </checkbox-group>
      <view class="login-privacy-row">
        <checkbox-group @change="privacyAgreed = $event.detail.value.includes('privacy')">
          <label class="login-check"><checkbox value="privacy" :checked="privacyAgreed" /><text>已阅读并同意</text></label>
        </checkbox-group>
        <button class="login-privacy-link" @click="openPrivacy">《{{ MP_USER_TITLES.privacy }}》</button>
      </view>
    </view>
    <button class="btn btn--secondary login-submit" :disabled="busy" :loading="formBusy" @click="mode === 'code' ? loginCode() : loginPassword()">登录</button>
    <view class="login-footer">
      <text class="link" @click="openAuth('register')">用户注册</text>
      <text class="link" @click="openAuth('reset')">忘记密码</text>
    </view>
  </view>
  </view>
  </ThemeRoot>
</template>

<script setup>
import { shareDestination } from '@/utils/share'
import CyberMaple from '@/components/CyberMaple.vue'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { computed, onBeforeUnmount, ref } from 'vue'
import { onHide, onShow } from '@dcloudio/uni-app'
import { isRememberedSession } from '@/utils/http'
import { MP_USER_TITLES } from '@/utils/menu'
import { PRIVACY_URL } from '@/utils/privacy'
import manifest from '@/manifest.json'
import { api } from '@/utils/api'
import { numericInput, showSmsCodeSent } from '@/utils/sms'
import { useAuthStore } from '@/store/auth'
import { useThemeStore } from '@/store/theme'

const auth = useAuthStore()
const mode = ref('code')
const phone = ref('')
const code = ref('')
const identifier = ref('')
const password = ref('')
const left = ref(0)
const rememberMe = ref(false)
const privacyAgreed = ref(false)
const sending = ref(false)
const themeStore = useThemeStore()
const terminal = computed(() => themeStore.current === 'terminal')
const visible = ref(true)
const editing = ref(false)
const reveal = ref(false)
const focusCode = ref(false)
const authenticated = ref(false)
const wechatBusy = ref(false)
const formBusy = ref(false)
const busy = computed(() => wechatBusy.value || formBusy.value)
let timer
onBeforeUnmount(() => clearInterval(timer))

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

function openPrivacy() { uni.navigateTo({ url: PRIVACY_URL }) }
function openAuth(mode) { uni.navigateTo({ url: `/pages/auth/index?mode=${mode}` }) }
function checkPrivacy() {
  if (privacyAgreed.value) return true
  toast(`请阅读并同意《${MP_USER_TITLES.privacy}》`)
  return false
}

onHide(() => {
  visible.value = editing.value = reveal.value = focusCode.value = false
})
onShow(async () => {
  visible.value = true
  if (!isRememberedSession()) return
  try {
    await auth.fetchMe('login')
    await themeStore.reconcileAfterLogin(auth.sync)
    uni.reLaunch({ url: shareDestination() })
  } catch (e) { toast(e.message) }
})

async function send() {
  if (busy.value || sending.value || left.value || !checkPrivacy()) return
  sending.value = true
  try {
    await api.sendCode(phone.value, 'LOGIN')
    showSmsCodeSent()
    focusCode.value = visible.value && mode.value === 'code'
    left.value = 60
    timer = setInterval(() => {
      left.value -= 1
      if (left.value <= 0) clearInterval(timer)
    }, 1000)
  } catch (e) {
    toast(e.message)
  } finally {
    sending.value = false
  }
}

// 登录响应的 is_new 为 true（仅新建账号的那一次登录）才进入头像昵称设置页（REQ-FUNC-065 / IFC-027）
async function afterLogin(result, remembered, source) {
  authenticated.value = true
  auth.setAuth(result.token, null, remembered)
  await auth.fetchMe('login')
  // 先对账账号级风格再跳转（ADR-027 第 4 条）
  await themeStore.reconcileAfterLogin(auth.sync)
  // 仅本次微信新建账号有效，跨完善资料页传递，不写入本地存储。
  auth.pendingPhoneGuide = source === 'wechat' && result.is_new === true && !auth.me?.profile?.phone
  uni.reLaunch({ url: result.is_new === true ? shareDestination('/pages/profile-setup/index') : shareDestination() })
}

async function submitForm(request) {
  if (busy.value || !checkPrivacy()) return
  formBusy.value = true
  const remembered = rememberMe.value
  try {
    await afterLogin(await request(remembered), remembered)
  } catch (e) {
    authenticated.value = false
    toast(e.message)
  } finally {
    formBusy.value = false
  }
}

function loginCode() {
  return submitForm(remembered => api.loginByCode(phone.value, code.value, remembered, privacyAgreed.value))
}

function loginPassword() {
  return submitForm(remembered => api.loginByPassword(identifier.value, password.value, remembered, privacyAgreed.value))
}

function getWechatCode() {
  return new Promise((resolve, reject) => {
    uni.login({
      provider: 'weixin',
      success: result => resolve(typeof result?.code === 'string' ? result.code.trim() : ''),
      fail: () => reject(new Error('微信登录失败，请重试'))
    })
  })
}

async function loginWechat() {
  if (busy.value || !checkPrivacy()) return
  const expected = manifest['mp-weixin'].appid
  let miniProgram
  try {
    miniProgram = uni.getAccountInfoSync?.()?.miniProgram
  } catch { /* 旧版运行环境仍由服务端验证登录凭证 */ }
  const actual = miniProgram?.appId
  if (miniProgram?.envVersion === 'develop' && actual && expected && actual !== expected) {
    uni.showModal({
      title: '小程序 AppID 不匹配',
      content: `当前 AppID 尾号为 ${actual.slice(-4)}，应为 ${expected.slice(-4)}。请在微信开发者工具中使用项目配置的 AppID，或改用短信登录。`,
      showCancel: false
    })
    return
  }
  wechatBusy.value = true
  const remembered = rememberMe.value
  try {
    let previousCode
    for (let attempt = 0; attempt < 2; attempt++) {
      if (!checkPrivacy()) return
      const wxCode = await getWechatCode()
      if (!checkPrivacy()) return
      if (!wxCode || wxCode.length > 128 || wxCode === previousCode) {
        console.warn('[微信登录] 取码失败', wxCode === previousCode ? '重复凭证' : '凭证格式异常')
        toast('未获取有效微信凭证，请重新登录')
        return
      }
      let result
      try {
        result = await api.loginByWechat(wxCode, remembered, privacyAgreed.value)
      } catch (e) {
        if (e.status !== 400 || e.code !== 'WECHAT_CODE_INVALID') throw e
        // 只输出已知错误分类，不记录微信凭证、请求体或原始异常。
        const stage = e.message === '微信服务暂不可用' ? 'code2session'
          : e.message === '微信登录凭证无效' ? 'validate' : 'unknown'
        console.warn('[微信登录] WECHAT_CODE_INVALID', { stage, attempt: attempt + 1 })
        if (attempt === 1) {
          toast('微信凭证无效，请重新登录或使用短信验证码')
          return
        }
        previousCode = wxCode
        continue
      }
      await afterLogin(result, remembered, 'wechat')
      return
    }
  } catch (e) {
    authenticated.value = false
    toast(e.message)
  } finally {
    wechatBusy.value = false
  }
}
</script>

<style>
@import './login-aligned.css';
</style>
