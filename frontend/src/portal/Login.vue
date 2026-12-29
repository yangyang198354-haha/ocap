<template>
  <AuthShell surface="portal" :wide="wide">
    <div v-if="!wide" class="login-gate">
      <el-button type="primary" @click="openSheet('code')">手机验证码登录</el-button>
      <p>使用绑定的手机号接收验证码</p>
      <LoginOptions v-model:agreed="agreed" v-model:remember="form.remember" @privacy="openPrivacy" />
      <div class="login-alternatives">
        <button type="button" @click="openSheet('password')">密码登录</button>
        <router-link :to="{path:'/register', query:route.query.redirect ? {redirect:route.query.redirect} : {}}">新用户注册</router-link>
      </div>
    </div>
    <component :is="wide ? 'div' : 'dialog'" ref="sheet" class="login-fields"
               :aria-label="tab === 'code' ? '手机验证码登录' : '密码登录'" @click.self="onBackdrop">
      <button v-if="!wide" type="button" class="login-close" aria-label="关闭" @click="closeSheet">×</button>
      <el-tabs v-model="tab">
        <el-tab-pane label="验证码" name="code">
          <form v-if="tab === 'code'" id="portal-sms-login" method="post" @submit.prevent="loginCode">
            <label class="login-label" for="portal-sms-phone">手机号</label>
            <el-input id="portal-sms-phone" v-model="form.phone" name="phone" type="tel" autocomplete="tel" placeholder="请输入手机号" aria-label="手机号" maxlength="11">
              <template v-if="wide" #prefix><UiIcon name="user" /></template>
            </el-input>
            <label class="login-label" for="portal-sms-code">验证码</label>
            <div class="login-code">
              <el-input id="portal-sms-code" v-model="form.code" name="sms_code" inputmode="numeric" autocomplete="one-time-code" placeholder="请输入短信验证码" aria-label="短信验证码" maxlength="6">
                <template v-if="wide" #prefix><UiIcon name="doc" /></template>
              </el-input>
              <el-button :disabled="counting > 0 || sending" @click="sendCode">{{ counting ? `${counting}s` : '获取验证码' }}</el-button>
            </div>
            <LoginOptions v-if="!wide" v-model:agreed="agreed" v-model:remember="form.remember" @privacy="openPrivacy" />
            <el-checkbox v-else v-model="form.remember">记住登录状态 15 天</el-checkbox>
            <el-button type="primary" native-type="submit" :loading="loading">登录<span v-if="wide" aria-hidden="true">　→</span></el-button>
          </form>
        </el-tab-pane>
        <el-tab-pane label="密码" name="password">
          <form v-if="tab === 'password'" id="portal-password-login" method="post" @submit.prevent="loginPassword">
            <label class="login-label" for="portal-login-identifier">手机号或红枫号</label>
            <el-input id="portal-login-identifier" v-model="form.identifier" name="identifier" autocomplete="username" placeholder="手机号或红枫号" aria-label="手机号或红枫号">
              <template v-if="wide" #prefix><UiIcon name="user" /></template>
            </el-input>
            <label class="login-label" for="portal-login-password">登录密码</label>
            <el-input id="portal-login-password" v-model="form.password" name="password" type="password" autocomplete="current-password" placeholder="请输入登录密码" aria-label="密码" show-password>
              <template v-if="wide" #prefix><UiIcon name="key" /></template>
            </el-input>
            <LoginOptions v-if="!wide" v-model:agreed="agreed" v-model:remember="form.remember" @privacy="openPrivacy" />
            <el-checkbox v-else v-model="form.remember">记住登录状态 15 天</el-checkbox>
            <el-button type="primary" native-type="submit" :loading="loading">登录<span v-if="wide" aria-hidden="true">　→</span></el-button>
          </form>
        </el-tab-pane>
      </el-tabs>
      <div class="login-links">
        <router-link :to="{path:'/register', query:route.query.redirect ? {redirect:route.query.redirect} : {}}">用户注册</router-link>
        <router-link to="/forgot-password">忘记密码</router-link>
        <a v-if="wide && wechatUrl" :href="wechatUrl">微信扫码登录</a>
      </div>
    </component>
    <dialog v-if="!wide" ref="privacy" class="login-privacy" @close="reading = false" aria-label="隐私政策">
      <form method="dialog"><button class="login-close" aria-label="关闭">×</button></form>
      <h2>隐私政策</h2>
      <section v-for="section in reading ? PRIVACY_SECTIONS : []" :key="section.title">
        <h3>{{ section.title }}</h3>
        <p>{{ section.text }}</p>
      </section>
    </dialog>
  </AuthShell>
</template>

<script setup>
import { onMounted, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authApi } from '@/shared/api'
import { SMS_CODE_SENT } from '../../../shared/sms.mjs'
import { useAuthStore } from '@/stores/auth'
import { errorText } from '@/shared/format'
import { useThemeStore } from '@/theme/store'
import AuthShell from '@/brand/LoginShell.vue'
import { useIsWide } from '@/layout/useBreakpoint'
import LoginOptions from './LoginOptions.vue'
import UiIcon from './UiIcon.vue'
import { PRIVACY_SECTIONS } from './me/privacyContent'

const wide = useIsWide()
const agreed = ref(false)
const sheet = ref(null)
const privacy = ref(null)
const reading = ref(false)
const sending = ref(false)

function openPrivacy() {
  reading.value = true
  privacy.value.showModal()
}

// 原生对话框位于浏览器顶层，消息也需挂载到对话框内。
function notify(type, message) {
  ElMessage[type](sheet.value?.open ? { message, appendTo: sheet.value } : message)
}

function openSheet(method) {
  tab.value = method
  sheet.value.showModal()
}
function onBackdrop(event) {
  if (wide.value) return
  const rect = sheet.value.getBoundingClientRect()
  if (event.clientY < rect.top || event.clientX < rect.left || event.clientX > rect.right) closeSheet()
}
function closeSheet() {
  if (!wide.value) sheet.value.close()
}

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const themeStore = useThemeStore()
const tab = ref('code')
const loading = ref(false)
const counting = ref(0)
const wechatUrl = ref('')
const form = reactive({ phone: '', code: '', identifier: '', password: '', remember: false })

let timer
onBeforeUnmount(() => clearTimeout(timer))
function tick() {
  clearTimeout(timer)
  counting.value = Number(sessionStorage.getItem('ocap_code_countdown') || 0)
  if (counting.value <= 0) return
  timer = setTimeout(() => {
    counting.value -= 1
    sessionStorage.setItem('ocap_code_countdown', String(counting.value))
    tick()
  }, 1000)
}

async function sendCode() {
  if (sending.value || counting.value > 0) return
  sending.value = true
  try {
    await authApi.sendCode(form.phone, 'LOGIN')
    counting.value = 60
    sessionStorage.setItem('ocap_code_countdown', '60')
    tick()
    notify('success', SMS_CODE_SENT)
  } catch (e) {
    notify('error', errorText(e))
  } finally {
    sending.value = false
  }
}

async function done(result) {
  auth.setAuth(result.token, result.user)
  // IFC-441：身份未随登录响应返回时先补齐，首页首帧即最终结构，避免游客态二次渲染
  await auth.ensureMe().catch(() => null)
  // 先对账账号级风格再跳转，登录页保持原风格直到新账号风格就绪（ADR-027 第 4 条）
  await themeStore.reconcileAfterLogin()
  router.replace(route.query.redirect || '/')
}

async function run(fn) {
  if (loading.value) return
  if (!wide.value && !agreed.value) {
    notify('warning', '请先阅读并同意隐私政策')
    return
  }
  loading.value = true
  try {
    await done(await fn())
  } catch (e) {
    notify('error', errorText(e))
  } finally {
    loading.value = false
  }
}

const loginCode = () => run(() => authApi.loginByCode(form.phone, form.code, form.remember))
function loginPassword(event) {
  // 密码管理器填入的值可能没有触发 Vue 的 input 事件。
  const fields = event ? new FormData(event.currentTarget) : null
  const identifier = fields?.get('identifier') ?? form.identifier
  const password = fields?.get('password') ?? form.password
  return run(() => authApi.loginByPassword(identifier, password, form.remember))
}

onMounted(tick)
watch(wide, async desktop => {
  if (!desktop || wechatUrl.value) return
  try {
    if (/^\/join#[a-f0-9]{32}$/.test(route.query.redirect)) sessionStorage.setItem('inviteReturn',route.query.redirect)
    else sessionStorage.removeItem('inviteReturn')
    const params = await authApi.wechatWebParams()
    const appid = params.appid || params.app_id
    if (!appid) return
    // redirect_uri 由服务端配置并随参数返回（IFC-028），前端不得自带
    const redirect = encodeURIComponent(params.redirect_uri)
    wechatUrl.value = `https://open.weixin.qq.com/connect/qrconnect?appid=${appid}&redirect_uri=${redirect}&response_type=code&scope=snsapi_login&state=${params.state}#wechat_redirect`
  } catch (e) {
    /* 未配置微信开放平台时隐藏入口 */
  }
}, { immediate: true })
</script>
