<template>
  <view class="wizard">
    <view class="steps">
      <text :class="{ active:stage === 'select' }">① 选择房屋</text> ›
      <text :class="{ active:stage === 'check' || stage === 'proof' }">② 核验身份</text> ›
      <text :class="{ active:stage === 'done' }">③ 办理结果</text>
    </view>
    <view class="ui-indent">
      <view class="ui-track"><view class="ui-fill" :style="{width:stage==='select'?'33%':stage==='done'?'100%':'66%'}" /></view>
    </view>
    <view v-if="stage === 'select'" class="card">
      <view class="title">选择房屋</view>
      <UnitPicker v-model="pickedUnitId" @change="onUnitPicked" />
    </view>
    <view v-if="stage === 'check'" id="certify" class="card">
      <view class="muted">业主身份核验</view>
      <view class="title">{{ pickedUnitLabel }}</view>
      <view class="link ui-row ui-section" @click="reselect">重新选择 ›</view>
      <view class="mt-16">本人姓名</view>
      <input v-model="certifyName" :disabled="busy" class="field mt-16" maxlength="64" placeholder="请输入本人姓名" />
      <view class="muted mt-16">绑定手机 · {{ phone }}</view>
      <view class="muted mt-16">核验仅用于确定站内身份和权限，不确认房屋产权归属。请填写业主清册登记的姓名。信息不一致或未绑定手机号时，可直接提交产权证明。</view>
      <button class="btn btn--secondary mt-16" :disabled="busy" @click="goAppeal">提交证明材料</button>
    </view>
    <AppealPane v-if="stage === 'proof'" :prefill-name="certifyName.trim()" :prefill-unit-id="pickedUnitId"
      :prefill-unit-label="pickedUnitLabel" @back="stage = 'check'" @submitted="done('已提交证明，等待管理员审核')" />
    <view v-if="stage === 'done'" class="card">
      <view class="title">{{ result }}</view>
      <view class="muted">{{ pickedUnitLabel }}</view>
      <InviteEntry v-if="certified" label="邀请邻居或家人加入 ›"/>
    </view>
    <view v-if="stage !== 'proof'" class="dock">
      <button v-if="stage === 'done'" class="btn" @click="finish">{{ certified ? '查看我的房屋' : '查看认证记录' }}</button>
      <button v-else class="btn" :disabled="busy" @click="next">{{ stage === 'select' ? '下一步' : '提交核验' }}</button>
    </view>
    <PortalDialog v-if="certifyPrompt" :open="true" label="核验业主身份提示" @close="certifyPrompt = null">
      <view class="card">
        <template v-if="certifyPrompt === 'bind'">
          <view class="title">绑定手机号，可能可免资料快速认证</view>
          <view class="muted">绑定与业主清册登记一致的手机号后，系统会自动核对。若该手机号已在其他账号注册，将与原账号合并（以原账号为主）。</view>
          <button class="btn" style="margin-top: 16rpx" @click="goBindPhone">去绑定手机号</button>
          <button class="btn btn--secondary" style="margin-top: 16rpx" @click="goAppeal">上传产权证明申请认证</button>
          <button class="btn btn--secondary" style="margin-top: 16rpx" @click="certifyPrompt = null">取消</button>
        </template>
        <template v-else>
          <view class="title">未能通过业主清册核对</view>
          <view class="muted">姓名与手机号未通过业主清册核对。可上传产权证明提交人工审核；如手机号已更换，也可更换为清册登记的手机号后重试。</view>
          <button class="btn" style="margin-top: 16rpx" @click="goAppeal">上传产权证明申请认证</button>
          <button class="btn btn--secondary" style="margin-top: 16rpx" @click="goBindPhone">更换手机号</button>
          <button class="btn btn--secondary" style="margin-top: 16rpx" @click="certifyPrompt = null">取消</button>
        </template>
      </view>
    </PortalDialog>
  </view>
</template>
<script setup>
import InviteEntry from '@/components/InviteEntry.vue'
import { computed, onMounted, ref } from 'vue'
import PortalDialog from '@/components/PortalDialog.vue'
import UnitPicker from '@/components/UnitPicker.vue'
import AppealPane from './AppealPane.vue'
import { api } from '@/utils/api'
import { maskPhone, housingUrl } from '@/utils/menu'
import { ROLE_LABELS } from '@/utils/labels'
import { useAuthStore } from '@/store/auth'
const props = defineProps({ prefill:Object })
const auth = useAuthStore()
const stage = ref(props.prefill ? 'check' : 'select')
const busy = ref(false)
const certified = ref(false)
const result = ref('')
const pickedUnitId = ref(props.prefill?.unitId || null)
const pickedUnitLabel = ref(props.prefill?.unitLabel || '')
const certifyName = ref(props.prefill?.name || '')
const certifyPrompt = ref('')
const phone = computed(() => maskPhone(auth.me?.profile?.phone))
const toast = title => uni.showToast({ title, icon:'none' })

function onUnitPicked(payload) {
  pickedUnitLabel.value = payload?.specific_part || payload?.label || ''
}

function certifyReturnQuery() {
  const params = ['return=units-certify', `unit_id=${pickedUnitId.value}`, `name=${encodeURIComponent(certifyName.value.trim())}`]
  if (pickedUnitLabel.value) params.push(`unit=${encodeURIComponent(pickedUnitLabel.value)}`)
  return params.join('&')
}

function goBindPhone() {
  certifyPrompt.value = null
  uni.navigateTo({ url: `/pages/phone/index?${certifyReturnQuery()}` })
}

function reselect() {
  if (busy.value) return
  pickedUnitId.value = null
  pickedUnitLabel.value = ''
  stage.value = 'select'
}
function goAppeal() {
  certifyPrompt.value = ''
  stage.value = 'proof'
}
function done(text) {
  result.value = text
  stage.value = 'done'
}
function finish() {
  uni.redirectTo({ url:housingUrl(certified.value ? '' : 'records') })
}
async function next() {
  if (busy.value) return
  if (!pickedUnitId.value) return toast('请先选择房号')
  if (stage.value === 'select') { stage.value = 'check'; return }
  const name = certifyName.value.trim()
  if (!name) return toast('请输入姓名')
  busy.value = true
  try {
    if (!auth.me) await auth.fetchMe()
    if (!auth.me?.profile?.phone) { certifyPrompt.value = 'bind'; return }
    const data = await api.certify(pickedUnitId.value, name)
    certified.value = true
    done('认证成功，身份：' + (ROLE_LABELS[data.role] || data.role))
    toast(result.value)
    await auth.fetchMe().catch(() => null)
  } catch (e) {
    if (e.code === 'OWNER_NOT_MATCHED') certifyPrompt.value = 'mismatch'
    else toast(e.message)
  } finally { busy.value = false }
}
onMounted(() => {
  if (props.prefill?.name) return next()
  if (!auth.me) auth.fetchMe().catch(() => null)
})
</script>
<style scoped>
.steps { display:flex; justify-content:space-around; margin:var(--ui-gap) var(--ui-gutter); font-size:var(--ui-note); color:var(--muted); }
.active,.link { color:var(--accent-text); font-weight:650; }
.wizard { padding-bottom:calc(96px + env(safe-area-inset-bottom)); }
.dock { position:fixed; bottom:0; left:0; right:0; padding:10px var(--ui-gutter) calc(10px + env(safe-area-inset-bottom)); background:var(--bg); border-top:1px solid var(--line); }
</style>
