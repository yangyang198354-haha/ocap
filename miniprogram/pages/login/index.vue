<template>
  <ThemeRoot auth>
  <view class="auth-page login-aligned" :class="[`login-${themeStore.current}`, { 'is-paused': !visible }]">
  <view v-if="registered" class="wb registration-result">
    <view class="wb-card">
      <view class="ui-heading">注册成功</view>
      <view class="ui-help">已为你生成红枫号，可在「我的」中查看或修改。</view>
      <MapleId :profile="registered" @saved="Object.assign(registered, $event)" />
      <view class="ui-help">设置密码后，可使用手机号或红枫号登录。也可以稍后在「账号安全」中设置。</view>
      <button v-if="!settingPassword" class="btn mt-16" @click="settingPassword = true">设置登录密码</button>
      <PasswordPane v-else first @saved="finishRegistration" />
      <button class="btn btn--secondary mt-16" @click="finishRegistration">暂不设置，直接进入</button>
    </view>
  </view>
  <template v-else>
  <view class="login-hero">
    <image class="login-scene" :src="scene" mode="aspectFill" aria-hidden="true" />
    <view v-if="!terminal" class="login-land" aria-hidden="true">
      <image class="login-landscape" :src="scene" mode="scaleToFill" />
    </view>
    <view v-else class="login-binary-flow" aria-hidden="true">
      <view v-for="column in columns" :key="column.x" class="login-binary-column" :style="column.style">
        <text>{{ column.bits }}</text><text class="rain-head">{{ column.head }}</text>
      </view>
    </view>
  <view class="login-brand-art" aria-hidden="true">
    <view class="login-leaf">
      <CyberMaple :theme="themeStore.current" :paused="!visible" />
    </view>
    <image class="login-wordmark" :src="`/static/login/${themeStore.current}-wordmark.png`" mode="aspectFit" />
  </view>
  <view class="auth-brand"><text class="auth-brand-name">赛博红枫</text></view>
    <view class="login-heading">
      <text v-if="terminal" aria-hidden="true">&gt; </text>
      <text class="login-title">{{ terminal ? '欢迎接入' : '欢迎回家' }}</text>
      <text v-if="terminal" class="login-cursor" aria-hidden="true">_</text>
    </view>
  </view>
  <view v-if="mode" class="login-shade" @click="switchMode('')" />
  <view class="login-card" :class="{ 'login-sheet': mode }">
    <template v-if="!mode">
    <button class="btn login-wechat" :disabled="busy" :loading="wechatBusy" @click="loginWechat">
      <image class="login-wechat-icon" src="/static/login/wechat.png" mode="aspectFit" aria-hidden="true" />
      <text>微信一键登录</text>
    </button>
      <view class="login-hint">首次使用微信登录将自动注册</view>
    </template>
    <view v-else id="login-panel">
      <view class="login-sheet-title">
        <text>{{ titles[mode] }}</text>
        <button class="login-action" aria-label="关闭" :disabled="busy" @click="switchMode('')">×</button>
      </view>
      <template v-if="mode !== 'password'">
        <view class="login-field">
          <input :value="phone" type="number" placeholder="手机号" maxlength="11" @input="phone = numericInput($event)"
            :cursor-spacing="64" @confirm="send" />
        </view>
        <view class="login-field">
          <input :value="code" type="number" placeholder="验证码" maxlength="6" @input="code = numericInput($event)"
            :focus="focusCode" @blur="focusCode = false" :cursor-spacing="64" @confirm="loginCode" />
          <button class="login-action" :disabled="busy || sending || left > 0" :loading="sending" @click="send">{{ left ? `${left}s 后重发` : '获取验证码' }}</button>
        </view>
        <view v-if="mode === 'register'" class="login-field">
          <input v-model="email" placeholder="邮箱（选填，用于找回密码）" />
        </view>
      </template>
      <template v-else>
        <view class="login-field">
          <input v-model="identifier" placeholder="手机号或红枫号" :cursor-spacing="64" />
        </view>
        <view class="login-field">
          <input v-model="password" :password="!reveal" placeholder="密码" :cursor-spacing="64" @confirm="loginPassword" />
          <button class="login-action" :aria-label="reveal ? '隐藏密码' : '显示密码'" :aria-pressed="reveal" @click="reveal = !reveal">
            <view class="login-eye" :style="reveal ? icons.eye : icons.eyeOff" aria-hidden="true" />
          </button>
        </view>
      </template>
    </view>
    <view class="login-options">
      <view class="login-privacy-row">
        <checkbox-group @change="privacyAgreed = $event.detail.value.includes('privacy')">
          <label class="login-check"><checkbox value="privacy" :checked="privacyAgreed" /><text>已阅读并同意</text></label>
        </checkbox-group>
        <button class="login-privacy-link" @click="openPrivacy">《{{ MP_USER_TITLES.privacy }}》</button>
      </view>
      <checkbox-group @change="rememberMe = $event.detail.value.includes('remember')">
        <label class="login-check"><checkbox value="remember" :checked="rememberMe" /><text>15 天内自动登录</text></label>
      </checkbox-group>
    </view>
    <template v-if="!mode">
      <view class="login-tabs">
        <button id="login-tab-code" class="login-tab" :disabled="busy" @click="switchMode('code')">手机验证码登录</button>
        <button id="login-tab-password" class="login-tab" :disabled="busy" @click="switchMode('password')">密码登录</button>
      </view>
      <button class="login-action login-register" :disabled="busy" @click="switchMode('register')">新用户注册</button>
    </template>
    <template v-else>
      <button class="btn login-submit" :disabled="busy" :loading="formBusy" @click="submit">{{ mode === 'register' ? '注册并登录' : '登录' }}</button>
      <view class="login-footer">
        <text class="link" @click="switchMode(mode === 'code' ? 'password' : 'code')">{{ mode === 'code' ? '密码登录' : '手机验证码登录' }}</text>
        <text v-if="mode === 'password'" class="link" @click="openAuth('reset')">忘记密码</text>
        <text v-else-if="mode === 'code'" class="link" @click="switchMode('register')">新用户注册</text>
      </view>
    </template>
  </view>
  <view v-if="pendingConsent" class="login-shade consent">
    <view class="consent-card">
      <view class="ui-heading">{{ MP_USER_TITLES.privacy }}提示</view>
      <view class="mt-16">请先阅读并同意<text class="link" @click="openPrivacy">《{{ MP_USER_TITLES.privacy }}》</text></view>
      <button class="btn mt-16" @click="accept">同意并{{ pendingConsent }}</button>
      <button class="btn btn--secondary mt-16" @click="pendingConsent = ''">暂不同意</button>
    </view>
  </view>
  </template>
  </view>
  </ThemeRoot>
</template>

<script setup>
import { shareDestination } from '@/utils/share'
import CyberMaple from '@/components/CyberMaple.vue'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { computed, onBeforeUnmount, ref } from 'vue'
import MapleId from '@/components/MapleId.vue'
import PasswordPane from '../account/panes/PasswordPane.vue'
import { onHide, onShow, onLoad } from '@dcloudio/uni-app'
import { isRememberedSession } from '@/utils/http'
import { MP_USER_TITLES } from '@/utils/menu'
import { PRIVACY_URL } from '@/utils/privacy'
import manifest from '@/manifest.json'
import { api } from '@/utils/api'
import { numericInput, showSmsCodeSent } from '@/utils/sms'
import { useAuthStore } from '@/store/auth'
import { useThemeStore } from '@/store/theme'
import { useAccountTheme } from '@/utils/accountTheme'

const auth = useAuthStore()
const mode = ref('')
const titles = { code: '手机验证码登录', password: '密码登录', register: '手机号注册' }
const email = ref('')
const registered = ref(null)
const settingPassword = ref(false)
const pendingConsent = ref('')
let resume
let pendingUnits = false
onLoad(query => { if (query?.mode === 'register') mode.value = 'register' })

function switchMode(next) {
  if (busy.value || sending.value) return
  if (next === 'register' || mode.value === 'register') code.value = ''
  reveal.value = focusCode.value = false
  mode.value = next
}

function finishRegistration() {
  uni.reLaunch({ url: pendingUnits && shareDestination()==='/pages/index/index' ? '/pages/units/index' : shareDestination() })
}
const phone = ref('')
const code = ref('')
const identifier = ref('')
const password = ref('')
const left = ref(0)
const rememberMe = ref(false)
const privacyAgreed = ref(false)
const sending = ref(false)
const themeStore = useThemeStore()
const { icons } = useAccountTheme()
const terminal = computed(() => themeStore.current === 'terminal')
const scene = computed(() => '/static/login/' + themeStore.current + '-portrait.jpg')
const bit = () => Math.random() < .5 ? '0' : '1'
const columns = computed(() => terminal.value ? Array.from({ length: 24 }, (_, x) => ({
  x, style: { left: (x * 4 + 2) + '%', animationDelay: -(x * 7 % 13) + 's', animationDuration: (6 + x % 7) + 's' },
  bits: Array.from({ length: 10 + x % 12 }, bit).join(''), head: bit()
})) : [])
const visible = ref(true)
const reveal = ref(false)
const focusCode = ref(false)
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
function accept() {
  privacyAgreed.value = true
  pendingConsent.value = ''
  resume()
}

function checkPrivacy(action = loginWechat, label = '登录') {
  if (privacyAgreed.value) return true
  resume = action
  pendingConsent.value = label
  return false
}

onHide(() => {
  visible.value = reveal.value = focusCode.value = false
})
onShow(async () => {
  visible.value = true
  if (registered.value || !isRememberedSession()) return
  try {
    await auth.fetchMe('login')
    await themeStore.reconcileAfterLogin(auth.sync)
    uni.reLaunch({ url: shareDestination() })
  } catch (e) { toast(e.message) }
})

async function send() {
  if (busy.value || sending.value || left.value || !checkPrivacy(send, '获取验证码')) return
  sending.value = true
  try {
    await api.sendCode(phone.value, mode.value === 'register' ? 'REGISTER' : 'LOGIN')
    showSmsCodeSent()
    focusCode.value = visible.value && !!mode.value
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
  auth.setAuth(result.token, source === 'register' ? result.user : null, remembered)
  if (source === 'register') {
    pendingUnits = !!result.registry_match?.pending
    registered.value = { ...result.user, phone: phone.value }
    await auth.fetchMe('login').catch(() => null)
    await themeStore.reconcileAfterLogin(auth.sync)
    return
  }
  await auth.fetchMe('login')
  // 先对账账号级风格再跳转（ADR-027 第 4 条）
  await themeStore.reconcileAfterLogin(auth.sync)
  // 仅本次微信新建账号进入资料页的绑手机步骤，不持久化。
  auth.pendingPhoneGuide = source === 'wechat' && result.is_new === true && !auth.me?.profile?.phone
  uni.reLaunch({ url: result.is_new === true ? shareDestination('/pages/profile-setup/index') : shareDestination() })
}

function submit() {
  return mode.value === 'password' ? loginPassword() : loginCode()
}

async function submitForm(request, source) {
  if (busy.value || !checkPrivacy(() => submitForm(request, source), source === 'register' ? '注册' : '登录')) return
  formBusy.value = true
  const remembered = rememberMe.value
  try {
    await afterLogin(await request(remembered), remembered, source)
  } catch (e) {
    toast(e.message)
  } finally {
    formBusy.value = false
  }
}

function loginCode() {
  if (mode.value === 'register') {
    return submitForm(remembered => api.register(phone.value, code.value, email.value.trim() || undefined, remembered, privacyAgreed.value), 'register')
  }
  return submitForm(remembered => api.loginByCode(phone.value, code.value, remembered, privacyAgreed.value))
}

function loginPassword() {
  if (/^[0-9]{10}$/.test(identifier.value.trim())) return toast('请输入手机号或红枫号')
  return submitForm(remembered => api.loginByPassword(identifier.value.trim(), password.value, remembered, privacyAgreed.value))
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

function offerSms() {
  uni.showModal({
    title: '微信登录暂时不可用', content: '可以重新尝试，或通过手机验证码登录。',
    confirmText: '短信登录', cancelText: '重试',
    success: result => {
      if (result.confirm) switchMode('code')
      else if (result.cancel) loginWechat()
    }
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
        offerSms()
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
          offerSms()
          return
        }
        previousCode = wxCode
        continue
      }
      await afterLogin(result, remembered, 'wechat')
      return
    }
  } catch (e) {
    toast(e.message)
    if (!e.status || e.status >= 500) offerSms()
  } finally {
    wechatBusy.value = false
  }
}
</script>

<style>
@import './login-aligned.css';
</style>
