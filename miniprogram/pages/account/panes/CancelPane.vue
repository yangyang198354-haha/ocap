<template>
  <view class="wb">
    <UiState v-if="loading || failed" :loading="loading" :error="failed" @retry="load" />
    <view v-else class="wb-card">
      <view class="wb-title">账号注销</view>
      <view class="ui-label">注销后将无法登录此账号</view>
      <view class="ui-help">历史记录将保留。注销前请确认已处理完待办事务。</view>
      <template v-if="!bound">
        <view class="ui-help">注销需要验证本人手机号，请先绑定手机。</view>
        <button class="wb-button" @click="bind">绑定手机</button>
      </template>
      <template v-else-if="!checking">
        <view class="ui-help">下一步将验证已绑定的手机 {{ bound }}，最后还需本人确认。</view>
        <button class="wb-button" @click="back">保留账号</button>
        <button class="wb-button danger mt-16" @click="checking=true">继续注销</button>
      </template>
      <template v-else>
        <view class="ui-label">核验已绑定的手机 {{ bound }}</view>
        <input :value="phone" @input="phone=numericInput($event)" class="wb-field" type="number" maxlength="11" placeholder="已绑定的手机号" />
        <view class="ui-row">
          <input :value="code" @input="code=numericInput($event)" class="wb-field ui-grow" type="number" maxlength="6" placeholder="验证码" />
          <CodeButton purpose="CANCEL" :target="phone" label="发送注销验证码" :disabled="busy" @error="issue=$event" />
        </view>
        <view v-if="issue" class="ui-error">{{ issue }}</view>
        <view class="wb-grid mt-16">
          <button class="wb-button" :disabled="busy" @click="back">取消</button>
          <button class="wb-button danger" :disabled="busy" @click="cancelAccount">确认注销</button>
        </view>
      </template>
    </view>
  </view>
</template>
<script setup>
import { numericInput } from '@/utils/sms'
import { ref,onMounted } from 'vue'
import { api } from '@/utils/api'
import { confirmDanger } from '@/utils/confirm'
import { useAuthStore } from '@/store/auth'
import UiState from '@/components/UiState.vue'
import CodeButton from '@/components/CodeButton.vue'
const auth=useAuthStore()
const phone=ref(''),code=ref(''),bound=ref(''),checking=ref(false),busy=ref(false),issue=ref(''),loading=ref(true),failed=ref('')
function bind() { uni.redirectTo({url:'/pages/phone/index'}) }
function back() { uni.navigateBack({delta:1}) }
async function load() {
  loading.value=true
  failed.value=''
  try {
    await auth.fetchMe()
    bound.value=auth.me?.profile?.phone || ''
    phone.value=/^\d{11}$/.test(bound.value) ? bound.value : ''
  } catch { failed.value='无法读取账号状态' }
  finally { loading.value=false }
}
async function cancelAccount() {
  if (busy.value) return
  if (!/^\d{11}$/.test(phone.value)) { issue.value='请输入已绑定的手机号'; return }
  if (!/^\d{6}$/.test(code.value)) { issue.value='请输入 6 位验证码'; return }
  busy.value=true
  issue.value=''
  try {
    if (!(await confirmDanger('cancelAccount'))) return
    await api.cancelAccount(phone.value,code.value)
    auth.clear()
    uni.reLaunch({url:'/pages/login/index'})
  } catch(e) { issue.value=e.message || '注销失败，请重试' }
  finally { busy.value=false }
}
onMounted(load)
</script>
