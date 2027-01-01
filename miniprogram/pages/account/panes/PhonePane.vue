<!-- MOD-182：绑定手机面板（自 pages/phone/index.vue 抽出，供独立页与“个人资料”页 Tab 共用） -->
<template>
  <view class="wb">
    <UiState v-if="loading || failed" :loading="loading" :error="failed" @retry="load" />
    <view v-else-if="finished" class="wb-card">
      <view class="ui-heading">手机已绑定</view>
      <view class="ui-help">{{ auth.me?.profile?.phone }}</view>
      <button class="wb-button" @click="finished=false">继续管理</button>
    </view>
    <view v-else class="wb-card">
      <view class="ui-between">
        <text class="wb-title">绑定手机</text>
        <text v-if="hasPhone" class="wb-note">换绑 · {{ second ? '2 / 2' : '1 / 2' }}</text>
      </view>
      <view v-if="hasPhone" class="ui-track"><view class="ui-fill" :style="{width:second?'100%':'50%'}" /></view>
      <view v-if="!hasPhone">
        <view class="ui-help">绑定后可用于自动关联房屋和账号注销。已注册的手机号会合并账号，保留该手机号原账号。</view>
        <view class="ui-label">手机号码</view>
        <input :value="phone" @input="phone=numericInput($event);code=''" placeholder="手机号" type="number" maxlength="11" class="wb-field" />
        <view class="ui-row">
          <input :value="code" @input="code=numericInput($event)" placeholder="验证码" type="number" maxlength="6" class="wb-field ui-grow" />
          <CodeButton purpose="BIND_PHONE" :target="phone" label="发送验证码" :disabled="saving" @error="issue=$event" />
        </view>
      </view>
      <template v-else>
        <view v-show="!second">
          <view class="ui-label">填写原手机号 · {{ auth.me?.profile?.phone }}</view>
          <view class="ui-help">需要原手机号和新手机号各自的验证码，提交时一并核验。</view>
          <input :value="oldPhone" @input="oldPhone=numericInput($event);oldCode=''" placeholder="原手机号" type="number" maxlength="11" class="wb-field" />
          <view class="ui-row">
            <input :value="oldCode" @input="oldCode=numericInput($event)" placeholder="原号验证码" type="number" maxlength="6" class="wb-field ui-grow" />
            <CodeButton purpose="CHANGE_PHONE" :target="oldPhone" label="发送原号验证码" @error="issue=$event" />
          </view>
        </view>
        <view v-show="second">
          <view class="ui-label">填写新手机号</view>
          <view class="ui-help">若新手机号已注册，将合并账号，以新手机号原账号为主，身份取高。</view>
          <input :value="newPhone" @input="newPhone=numericInput($event);newCode=''" placeholder="新手机号" type="number" maxlength="11" class="wb-field" />
          <view class="ui-row">
            <input :value="newCode" @input="newCode=numericInput($event)" placeholder="新号验证码" type="number" maxlength="6" class="wb-field ui-grow" />
            <CodeButton purpose="CHANGE_PHONE" :target="newPhone" label="发送新号验证码" :disabled="saving" @error="issue=$event" />
          </view>
        </view>
      </template>
      <view v-if="issue" class="ui-error">{{ issue }}</view>
      <view class="wb-grid mt-16">
        <button v-if="second" class="wb-button" :disabled="saving" @click="second=false;issue=''">上一步</button>
        <button class="wb-button main" :disabled="saving" @click="submit">{{ saving ? '提交中…' : !hasPhone ? '绑定' : second ? '确认更换' : '下一步' }}</button>
      </view>
    </view>
  </view>
</template>

<script setup>
import { numericInput } from '@/utils/sms'
import { computed, onMounted, ref } from 'vue'
import { api } from '@/utils/api'
import CodeButton from '@/components/CodeButton.vue'
import UiState from '@/components/UiState.vue'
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

const second=ref(false),saving=ref(false),issue=ref(''),finished=ref(false)
const loading=ref(true),failed=ref('')
async function load() {
  loading.value=true
  failed.value=''
  try { await auth.fetchMe() }
  catch { failed.value='无法读取绑定信息' }
  finally { loading.value=false }
}

// 合并成功时旧令牌已失效，换用返回的新令牌（IFC-071/072）
async function done(result) {
  if (result.merged && result.token) {
    auth.setAuth(result.token, null)
    toast('账号已合并')
  } else {
    toast('已完成')
  }
  finished.value=true
  phone.value=code.value=oldPhone.value=oldCode.value=newPhone.value=newCode.value=''
  second.value=false
  await auth.fetchMe().catch(()=>{failed.value='绑定已完成，请刷新资料'})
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

async function submit() {
  if (saving.value) return
  const target=!hasPhone.value ? phone.value : second.value ? newPhone.value : oldPhone.value
  const sms=!hasPhone.value ? code.value : second.value ? newCode.value : oldCode.value
  if (!/^\d{11}$/.test(target)) { issue.value='请输入 11 位手机号'; return }
  if (!/^\d{6}$/.test(sms)) { issue.value='请输入 6 位验证码'; return }
  issue.value=''
  if (hasPhone.value && !second.value) { second.value=true; return }
  if (hasPhone.value && oldPhone.value===newPhone.value) { issue.value='请填写不同的新手机号'; return }
  saving.value=true
  try {
    await done(hasPhone.value ? await api.changePhone(oldPhone.value,newPhone.value,oldCode.value,newCode.value)
      : await api.bindPhone(phone.value,code.value))
  } catch(e) { issue.value=e.message || '绑定未完成，请重试' }
  finally { saving.value=false }
}
onMounted(load)
</script>
