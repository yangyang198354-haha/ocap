<!-- MOD-179 / IFC-398：房屋信息与待我确认的同住人申请。 -->
<template>
  <view>
    <view v-if="subTabs.length > 1" class="sub-tabs">
      <view
        v-for="st in subTabs"
        :key="st.key"
        class="sub-tab"
        :class="{ 'is-active': subTab === st.key }"
        @click="subTab = st.key"
      >
        {{ st.label }}<text v-if="st.count">（{{ st.count }}）</text>
      </view>
    </view>

    <view v-show="subTab === 'identity'">
      <view class="card">
        <view class="title">{{ MP_USER_TITLES.housing }}</view>
        <view class="muted">汇总身份：{{ housing.summary.label }}</view>
        <view class="muted">真实姓名：{{ (housing.real_names || []).join('、') || '—' }}</view>
        <view v-if="!housing.units.length" class="muted">暂无已认证房屋</view>
        <view v-if="!housing.units.length" class="muted">您还没有认证任何专有部分，请先认证产权</view>
        <view v-for="unit in housing.units" :key="unit.unit_id" class="list-item">
          <view class="row">
            <text>{{ unit.specific_part }}</text>
            <text class="muted" style="margin-left: 12rpx">{{ unit.unit_type_label }} · {{ unit.area_display }}</text>
            <text class="muted" style="margin-left: 12rpx">{{ unit.role_label }}</text>
            <button v-if="unit.role === 'RESIDENT'" class="btn btn--compact btn--danger" style="margin-left: 12rpx" @click="leave(unit)">退出</button>
          </view>
          <view v-if="isOwner(unit)">
            <view class="muted">共有产权人：{{ (unit.co_owners || []).join('、') || '无' }}</view>
            <view class="muted">同住人：{{ unit.residents?.length ? '' : '暂无' }}</view>
            <view v-for="r in unit.residents" :key="r.user_id" class="row" style="margin-top: 8rpx">
              <text>{{ r.nickname || r.account_no }}（{{ r.account_no }}）</text>
              <text class="muted">实名：{{ r.real_name || '—' }} · 加入于 {{ formatDateTime(r.joined_at) }}</text>
              <button class="btn btn--compact btn--danger" style="margin-left: 12rpx" @click="removeResident(unit, r)">移除</button>
            </view>
          </view>
        </view>
        <button class="btn" style="margin-top: 16rpx" @click="goCertify">认证产权</button>
      </view>

      <view class="card" id="certify">
        <view class="title">认证产权</view>
        <UnitPicker v-model="pickedUnitId" @change="onUnitPicked" />
        <input v-model="certifyName" class="field mt-16" maxlength="64" placeholder="请输入您本人的姓名（须与业主清册登记的姓名一致）" />
        <button class="btn" style="margin-top: 20rpx" @click="certify">认证</button>
        <view class="muted">本人姓名和当前手机号与清册中同一位业主一致时，可立即认证为产权业主。信息不一致或未绑定手机号时，可前往<text class="link" @click="navigatePortal('/pages/units/index?tab=appeal')">「身份核验」</text>提交认证申请。如需申请成为同住人，请前往<text class="link" @click="navigatePortal('/pages/units/index?tab=applications')">「同住信息」</text>。</view>
      </view>
    </view>

    <PortalDialog v-if="certifyPrompt" :open="true" label="认证产权提示" @close="certifyPrompt = null">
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
          <button class="btn btn--secondary" style="margin-top: 16rpx" @click="goChangePhone">更换手机号</button>
          <button class="btn btn--secondary" style="margin-top: 16rpx" @click="certifyPrompt = null">取消</button>
        </template>
      </view>
    </PortalDialog>

    <view v-if="ownsAnyUnit" v-show="subTab === 'review'" id="review" class="card">
      <view class="title">{{ RESIDENT_REVIEW_TITLE }}<text v-if="toReview.length" class="muted">（{{ toReview.length }}）</text></view>
      <view v-if="!toReview.length" class="muted">暂无待确认的同住人申请</view>
      <view v-for="item in toReview" :key="item.id" class="list-item">
        <text>{{ item.applicant?.nickname || item.applicant?.account_no }} → {{ item.unit?.specific_part }}</text>
        <text class="muted" style="margin-left: 12rpx">{{ formatDateTime(item.created_at) }}</text>
        <view class="row" style="margin-top: 8rpx">
          <button class="btn btn--compact" @click="decideResident(item.id, 'APPROVE')">通过</button>
          <button class="btn btn--compact btn--danger" @click="decideResident(item.id, 'REJECT')">拒绝</button>
        </view>
      </view>
      <view class="title mt-16">已通过记录</view>
      <view v-if="!approved.length" class="muted">暂无已通过的同住人申请</view>
      <view v-for="item in approved" :key="item.id" class="list-item">
        <text>{{ item.applicant?.nickname || item.applicant?.account_no }} → {{ item.unit?.specific_part }}</text>
        <view class="muted">申请人实名：{{ item.applicant_name || '—' }}</view>
        <view class="muted">提交 {{ formatDateTime(item.created_at) }} · 处理 {{ formatDateTime(item.decided_at) || '—' }}</view>
        <view class="muted">处理备注：{{ item.decision_note || '—' }}</view>
      </view>
    </view>
  </view>
</template>

<script setup>
import { RESIDENT_REVIEW_TITLE } from '../../../../shared/portal-titles.mjs'
import { computed, onMounted, ref, watch } from 'vue'
import PortalDialog from '@/components/PortalDialog.vue'
import UnitPicker from '@/components/UnitPicker.vue'
import { api } from '@/utils/api'
import { MP_USER_TITLES, navigatePortal } from '@/utils/menu'
import { confirmDanger } from '@/utils/confirm'
import { ROLE_LABELS, formatDateTime } from '@/utils/labels'
import { useAuthStore } from '@/store/auth'

const props = defineProps({
  housing: { type: Object, required: true },
  ownsAnyUnit: { type: Boolean, default: false },
  initialReview: { type: Boolean, default: false },
  prefill: { type: Object, default: null }
})
const emit = defineEmits(['refresh', 'appeal'])

const auth = useAuthStore()
const pickedUnitId = ref(null)
const pickedUnitLabel = ref('')
const certifyName = ref('')
const certifyPrompt = ref(null)
const toReview = ref([])
const approved = ref([])
const subTab = ref('identity')
const hasPhone = computed(() => Boolean(auth.me?.profile?.phone))

watch(pickedUnitId, (value) => {
  if (!value) pickedUnitLabel.value = ''
})

const isOwner = (unit) => unit.role === 'HEAD' || unit.role === 'OWNER'
const subTabs = computed(() => {
  const tabs = [{ key: 'identity', label: MP_USER_TITLES.housing }]
  if (props.ownsAnyUnit) tabs.push({ key: 'review', label: RESIDENT_REVIEW_TITLE, count: toReview.value.length })
  return tabs
})

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

const listOf = (data) => data?.results || data || []

function goCertify() {
  subTab.value = 'identity'
  uni.pageScrollTo?.({ selector: '#certify' })
}

async function loadReview() {
  if (!props.ownsAnyUnit) return
  const history = api.approvedResidentApplications().then(listOf).catch(() => [])
  try {
    toReview.value = listOf(await api.residentApplicationsToReview())
  } catch (e) {
    toast(e.message)
  }
  approved.value = await history
}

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

function goChangePhone() {
  certifyPrompt.value = null
  uni.navigateTo({ url: `/pages/phone/index?${certifyReturnQuery()}` })
}

function goAppeal() {
  const payload = { name: certifyName.value.trim(), unitId: pickedUnitId.value, unitLabel: pickedUnitLabel.value }
  certifyPrompt.value = null
  emit('appeal', payload)
}

async function submitCertify(name) {
  try {
    const result = await api.certify(pickedUnitId.value, name)
    toast(`认证成功，身份：${ROLE_LABELS[result.role] || result.role}`)
    await auth.fetchMe()
    emit('refresh')
  } catch (e) {
    if (e?.code === 'OWNER_NOT_MATCHED') {
      certifyPrompt.value = 'mismatch'
      return
    }
    toast(e.message)
  }
}

async function certify() {
  if (!pickedUnitId.value) return toast('请先选择房号')
  const name = certifyName.value.trim()
  if (!name) return toast('请输入姓名')
  if (!auth.me) await auth.fetchMe().catch(() => null)
  if (!hasPhone.value) {
    certifyPrompt.value = 'bind'
    return
  }
  await submitCertify(name)
}

async function decideResident(id, decision) {
  try {
    await api.decideResidentApplication(id, decision)
    toast('已处理')
    await loadReview()
    emit('refresh')
  } catch (e) {
    toast(e.message)
  }
}

async function removeResident(unit, resident) {
  if (!(await confirmDanger('removeResident', { name: resident.nickname || resident.account_no }))) return
  try {
    await api.removeResident(unit.unit_id, resident.user_id)
    toast('已移除')
    emit('refresh')
  } catch (e) {
    toast(e.message)
  }
}

async function leave(unit) {
  if (!(await confirmDanger('leaveUnit', { name: unit.specific_part }))) return
  try {
    await api.leaveUnit(unit.unit_id)
    toast('已退出')
    await auth.fetchMe()
    emit('refresh')
  } catch (e) {
    toast(e.message)
  }
}

function applyInitialReview() {
  if (props.initialReview && props.ownsAnyUnit) subTab.value = 'review'
  else if (!props.ownsAnyUnit && subTab.value === 'review') subTab.value = 'identity'
}

watch(() => props.initialReview, applyInitialReview)
watch(() => props.ownsAnyUnit, (owns) => {
  applyInitialReview()
  if (owns) loadReview()
})
onMounted(async () => {
  if (!auth.me) await auth.fetchMe().catch(() => null)
  await loadReview()
  applyInitialReview()
  if (props.prefill?.unitId) {
    pickedUnitId.value = props.prefill.unitId
    certifyName.value = props.prefill.name || ''
    pickedUnitLabel.value = props.prefill.unitLabel || ''
    if (props.prefill.name) await certify()
  }
})
</script>

<style scoped>
.sub-tabs { display: flex; gap: 8rpx; margin-bottom: 16rpx; }
.sub-tab {
  flex: 1; text-align: center; padding: 16rpx 0; font-size: 26rpx; color: var(--muted);
  background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-md);
}
.sub-tab.is-active { color: var(--accent-text); font-weight: 650; border-color: currentColor; }
</style>
