<!-- MOD-182：绑定手机面板（自 pages/phone/index.vue 抽出，供独立页与“个人资料”页 Tab 共用） -->
<template>
  <view>
    <view class="card" v-if="!hasPhone">
      <view class="title">绑定手机</view>
      <view class="muted">仅微信登录的账号需要先绑定手机号才能做业主认证、注销等操作。若该手机号已注册，两个账号将合并（以该手机号原账号为主）。</view>
      <input v-model="phone" placeholder="手机号" maxlength="11" class="field mt-16" />
      <view class="row" style="margin-top: 16rpx">
        <input v-model="code" placeholder="验证码" maxlength="6" class="field" style="flex: 1" />
        <button size="mini" @click="sendCode('BIND_PHONE', phone)">发送验证码</button>
      </view>
      <button class="btn" style="margin-top: 24rpx" @click="bind">绑定</button>
    </view>
    <view class="card" v-else>
      <view class="title">绑定手机</view>
      <view class="muted">需要原手机号和新手机号各自的验证码。新手机号若已属于其他账号，两个账号将合并（以新手机号原账号为主，身份取高）。</view>
      <input v-model="oldPhone" placeholder="原手机号" maxlength="11" class="field mt-16" />
      <view class="row" style="margin-top: 16rpx">
        <input v-model="oldCode" placeholder="原号验证码" maxlength="6" class="field" style="flex: 1" />
        <button size="mini" @click="sendCode('CHANGE_PHONE', oldPhone)">发送原号验证码</button>
      </view>
      <input v-model="newPhone" placeholder="新手机号" maxlength="11" class="field mt-16" />
      <view class="row" style="margin-top: 16rpx">
        <input v-model="newCode" placeholder="新号验证码" maxlength="6" class="field" style="flex: 1" />
        <button size="mini" @click="sendCode('CHANGE_PHONE', newPhone)">发送新号验证码</button>
      </view>
      <button class="btn" style="margin-top: 24rpx" @click="change">更换</button>
    </view>
  </view>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api } from '@/utils/api'
import { showSmsCodeSent } from '@/utils/sms'
import { useAuthStore } from '@/store/auth'

const props = defineProps({ returnContext: { type: Object, default: null } })
const auth = useAuthStore()
const phone = ref('')
const code = ref('')
const oldPhone = ref('')
const oldCode = ref('')
const newPhone = ref('')
const newCode = ref('')
const hasPhone = computed(() => Boolean(auth.me?.profile?.phone))

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

async function sendCode(purpose, target) {
  try {
    await api.sendMeCode(purpose, target)
    showSmsCodeSent()
  } catch (e) {
    toast(e.message)
  }
}

// 合并成功时旧令牌已失效，换用返回的新令牌（IFC-071/072）
async function done(result) {
  if (result.merged && result.token) {
    auth.setAuth(result.token, null)
    toast('账号已合并')
  } else {
    toast('已完成')
  }
  await auth.fetchMe()
  // 从认证产权页进入：绑定/换绑成功后回到认证流程，自动重试原房屋认证；失败时页面会提示改走资料申请
  if (props.returnContext?.unitId) {
    const ctx = props.returnContext
    const params = ['tab=identity', 'certify=1', `unit_id=${ctx.unitId}`, `name=${encodeURIComponent(ctx.name || '')}`]
    if (ctx.unitLabel) params.push(`unit=${encodeURIComponent(ctx.unitLabel)}`)
    uni.navigateTo({ url: `/pages/units/index?${params.join('&')}` })
    return
  }
  // 首次绑定手机号匹配到清册专有部分：进入"我的房屋"页由用户确认后绑定（REQ-FUNC-233/234/236）
  if (!result.merged && result.registry_match?.pending) uni.navigateTo({ url: '/pages/units/index' })
}

async function bind() {
  try {
    await done(await api.bindPhone(phone.value, code.value))
  } catch (e) {
    toast(e.message)
  }
}

async function change() {
  try {
    await done(await api.changePhone(oldPhone.value, newPhone.value, oldCode.value, newCode.value))
  } catch (e) {
    toast(e.message)
  }
}

onMounted(async () => {
  try {
    await auth.fetchMe()
  } catch (e) {
    /* 未登录由 http 统一跳转 */
  }
})
</script>
