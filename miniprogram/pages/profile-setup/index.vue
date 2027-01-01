<template>
  <ThemeRoot auth>
    <view class="guide" :class="'guide-' + theme.current">
      <view class="guide-panel">
        <view v-if="step === 1" class="stage">
          <AvatarChooser :src="avatarUrl" :disabled="saving" @select="avatarUrl = $event">
            <view class="portrait">
              <image class="photo" :class="{ placeholder: !avatarUrl }" :src="avatarUrl || '/static/login/' + theme.current + '-maple.png'" mode="aspectFill" />
              <view class="badge"><view class="camera" /></view>
            </view>
            <text class="action">{{ avatarUrl ? '更换头像' : '选择头像' }}</text>
          </AvatarChooser>
          <view class="heading">欢迎加入赛博红枫</view>
          <view class="summary">设置一张社区名片，让邻居认识你。</view>
          <form @submit="save">
            <view class="caption">
              <text>社区昵称</text>
              <button class="action" :disabled="saving" @click="focusNickname = true">使用微信昵称</button>
            </view>
            <view class="entry">
              <input v-model="nickname" name="nickname" type="nickname" maxlength="30" placeholder="输入昵称"
                     :disabled="saving" :focus="focusNickname" @blur="nicknameBlur" />
              <text>{{ nickname.length }}/30</text>
            </view>
            <view class="note">头像和昵称均为选填，可在「我的」中修改。</view>
            <view v-if="issue" class="ui-error">{{ issue }}</view>
            <button class="primary" form-type="submit" :disabled="saving || (!nickname.trim() && !avatarUrl)">{{ saving ? '保存中…' : '保存并继续' }}</button>
          </form>
          <button class="secondary" :disabled="saving" @click="skip">稍后设置</button>
        </view>

        <view v-if="phoneStarted && step !== 3" v-show="step === 2" class="stage">
          <button class="previous" aria-label="返回完善资料" :disabled="saving" @click="move(1)">‹ 返回</button>
          <view class="portrait"><view class="mobile">✓</view></view>
          <view class="heading">绑定手机号</view>
          <view class="summary">绑定手机号后，可更方便地关联房屋。<view>也可以用手机号和验证码登录。</view></view>
          <view class="caption">手机号码</view>
          <view class="entry">
            <text>+86</text>
            <input type="number" maxlength="11" :value="phone" placeholder="11 位手机号" :disabled="saving"
                   @input="phone = digits($event); code = ''; issue = ''" />
          </view>
          <view class="entry">
            <input type="number" maxlength="6" :value="code" placeholder="6 位验证码" :disabled="saving"
                   :focus="focusCode" @blur="focusCode = false" @input="code = digits($event); issue = ''" />
            <CodeButton inline purpose="BIND_PHONE" label="获取验证码" :target="phone"
                        :disabled="saving || !validPhone" @sent="sent" @error="issue = $event" />
          </view>
          <view class="note">如该号码已有账号，合并前会请你确认。</view>
          <view v-if="issue" class="ui-error">{{ issue }}</view>
          <button class="primary" :disabled="saving || !canBind" @click="bind(false)">{{ saving ? '验证中…' : '验证并绑定' }}</button>
          <button class="secondary" :disabled="saving" @click="later">暂时跳过</button>
        </view>

        <view v-if="step === 3" class="stage">
          <view class="portrait success">{{ units.length ? '⌂' : '✓' }}</view>
          <view class="heading">{{ heading }}</view>
          <view class="summary">{{ summary }}</view>
          <InviteEntry v-if="auth.ownerUnits?.length" label="邀请邻居或家人加入 ›"/>
          <view v-if="units.length">
            <button v-for="unit in units" :key="unit.unit_id" class="unit" :disabled="saving"
                    :class="{ chosen: selected.includes(unit.unit_id) }" @click="toggle(unit.unit_id)">
              {{ selected.includes(unit.unit_id) ? '☑' : '☐' }} {{ unit.specific_part }} · {{ unit.unit_type_label }}
            </button>
            <button class="primary" :disabled="saving || !selected.length" @click="confirmUnits">确认是我的房屋</button>
            <button class="secondary" :disabled="saving" @click="finish">暂不确认，继续</button>
          </view>
          <view v-else>
            <button v-if="retryMatch" class="secondary" :disabled="saving" @click="retryUnits">重新读取房屋</button>
            <button class="primary" :disabled="saving" @click="finish">{{ destination === '/pages/index/index' ? '进入首页' : '返回分享详情' }}</button>
          </view>
          <view v-if="issue" class="ui-error">{{ issue }}</view>
        </view>
      </view>
      <view class="progress" :aria-label="'第' + step + '步，共三步'">
        <view v-for="n in [1, 2, 3]" :key="n" class="dot" :class="{ current: step === n }" />
      </view>
      <image class="skyline" :src="'/static/profile/' + theme.current + '.jpg'" mode="widthFix" aria-hidden="true" />
    </view>
  </ThemeRoot>
</template>

<script setup>
import InviteEntry from '@/components/InviteEntry.vue'
import { computed, ref } from 'vue'
import ThemeRoot from '@/components/ThemeRoot.vue'
import AvatarChooser from '@/components/AvatarChooser.vue'
import CodeButton from '@/components/CodeButton.vue'
import { useThemeStore } from '@/store/theme'
import { useAuthStore } from '@/store/auth'
import { shareDestination } from '@/utils/share'
import { api } from '@/utils/api'
import { numericInput } from '@/utils/sms'

const auth = useAuthStore()
const theme = useThemeStore()
// 等微信完成页面入栈后再取分享参数。
const destination = computed(() => shareDestination())
const step = ref(1), saving = ref(false), issue = ref('')
const nickname = ref(''), avatarUrl = ref(''), focusNickname = ref(false)
const phoneStarted = ref(false), phone = ref(''), code = ref(''), focusCode = ref(false)
const validPhone = computed(() => /^1[3-9]\d{9}$/.test(phone.value))
const canBind = computed(() => validPhone.value && /^\d{6}$/.test(code.value))
const heading = ref(''), summary = ref(''), units = ref([]), selected = ref([]), retryMatch = ref(false)

function move(n) {
  issue.value = ''
  step.value = n
  uni.setNavigationBarTitle?.({ title: ['完善资料', '绑定手机号', '完成设置'][n - 1] })
  uni.pageScrollTo?.({ scrollTop: 0, duration: 0 })
}
function finish() {
  auth.pendingPhoneGuide = false
  uni.reLaunch({ url: destination.value })
}
function next() {
  if (!auth.pendingPhoneGuide || auth.me?.profile?.phone) return finish()
  phoneStarted.value = true
  move(2)
}
function skip() { if (!saving.value) next() }
function nicknameBlur(event) {
  focusNickname.value = false
  if (typeof event.detail?.value === 'string') nickname.value = event.detail.value
}

let savedAvatar = ''
async function save(event) {
  event?.preventDefault?.()
  if (saving.value) return
  nickname.value = (event?.detail?.value?.nickname ?? nickname.value).trim()
  if (!nickname.value && !avatarUrl.value) return
  saving.value = true
  issue.value = ''
  try {
    const avatar = avatarUrl.value && avatarUrl.value !== savedAvatar ? await api.upload(avatarUrl.value, 'AVATAR') : null
    await api.updateProfile({
      ...(nickname.value ? { nickname: nickname.value } : {}),
      ...(avatar ? { avatar_attachment_id: avatar.id } : {})
    })
    savedAvatar = avatarUrl.value
    next()
  } catch (e) {
    issue.value = e.message || '保存失败，可重试或稍后完善'
    uni.showToast({ title: issue.value, icon: 'none' })
  } finally { saving.value = false }
}

function digits(event) { return numericInput(event).replace(/\D/g, '') }
function sent(target) {
  if (phone.value === target && step.value === 2) {
    code.value = ''
    focusCode.value = true
  }
}
function complete(title, text) {
  auth.pendingPhoneGuide = false
  heading.value = title
  summary.value = text
  move(3)
}
function later() { complete('欢迎加入赛博红枫', '以后可以在「我的」中绑定手机号。') }

async function bind(confirmMerge) {
  if (saving.value || !canBind.value) return
  saving.value = true
  issue.value = ''
  try {
    const result = await api.bindPhoneGuided(phone.value, code.value, confirmMerge)
    if (result.requires_merge_confirmation) {
      const number = phone.value
      const sms = code.value
      uni.showModal({
        title: '确认合并账号？',
        content: '手机号 ' + number.slice(0, 3) + ' **** ' + number.slice(-4) + ' 已注册。合并后保留该手机号的原账号，当前微信将关联到该账号。',
        confirmText: '确认合并',
        success: res => {
          if (res.confirm && step.value === 2 && number === phone.value && sms === code.value) bind(true)
        }
      })
      return
    }
    phone.value = code.value = ''
    if (result.merged) {
      auth.setAuth(result.token, null)
      complete('账号已合并', '已保留手机号原账号，可在「我的」中查看。')
      await theme.reconcileAfterLogin()
    } else if (result.registry_match?.pending) {
      complete('手机号已绑定', '正在加载待确认的房屋…')
      await loadUnits()
    } else {
      complete('手机号已绑定', '暂无待确认房屋，您可以稍后在「我的房屋」中申请关联。')
    }
    await auth.fetchMe().catch(() => {})
  } catch (e) {
    issue.value = e.message || '绑定未完成，请重试'
  } finally { saving.value = false }
}

async function retryUnits() {
  saving.value = true
  try { await loadUnits() }
  finally { saving.value = false }
}
async function loadUnits() {
  issue.value = ''
  try {
    const data = await api.registryMatches()
    units.value = data.pending ? data.units || [] : []
    selected.value = units.value.length === 1 ? [units.value[0].unit_id] : []
    retryMatch.value = false
    heading.value = units.value.length ? '找到 ' + units.value.length + ' 套房屋' : '手机号已绑定'
    summary.value = units.value.length ? '请核对房屋信息，仅勾选您名下的房屋。' : '暂无待确认房屋，可在「我的房屋」中查看。'
  } catch {
    retryMatch.value = true
    summary.value = '暂时无法读取房屋，可重试或稍后前往「我的房屋」。'
  }
}
function toggle(id) {
  selected.value = selected.value.includes(id) ? selected.value.filter(v => v !== id) : [...selected.value, id]
}
function confirmUnits() {
  if (saving.value || !selected.value.length) return
  const ids = [...selected.value]
  const names = units.value.filter(u => ids.includes(u.unit_id)).map(u => u.specific_part)
  uni.showModal({
    title: '确认房屋信息',
    content: '请确认以下房屋属于您：' + names.join('、'),
    confirmText: '确认关联',
    success: async res => {
      if (!res.confirm || saving.value) return
      saving.value = true
      issue.value = ''
      try {
        const data = await api.confirmRegistryMatches(ids)
        units.value = []
        heading.value = data.failed ? '房屋关联结果' : '房屋关联成功'
        summary.value = '成功 ' + data.succeeded + ' 套' + (data.failed ? '，未成功 ' + data.failed + ' 套' : '') + '。可在「我的房屋」中查看。'
        await auth.fetchMe().catch(() => {})
      } catch (e) { issue.value = e.message || '房屋关联未完成，请重试' }
      finally { saving.value = false }
    }
  })
}
</script>

<style scoped src="./guide.css"></style>
