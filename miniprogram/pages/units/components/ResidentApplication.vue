<template>
  <view>
    <view v-if="active==='select' || active==='new'" class="ui-indent mt-16">
      <view class="ui-track"><view class="ui-fill" :style="{width:active==='select'?'50%':'100%'}" /></view>
    </view>
    <view v-if="active === 'select'" class="card">
      <view class="title">① 选择房屋</view>
      <UnitPicker v-model="applyUnitId" @change="choose" />
      <button class="btn mt-16" @click="next">下一步</button>
    </view>
    <view v-else-if="active === 'new'" class="card">
      <view class="title">② 确认同住申请</view>
      <view>{{ address }}</view>
      <view class="link ui-row ui-section" @click="reselect">重新选择 ›</view>
      <view class="muted">申请成为同住人须填写本人实名；同住人须先有产权业主，由产权业主审批。</view>

      <view class="ui-label">申请人姓名</view>
      <input v-model="applicantName" :disabled="saving" class="field mt-16" maxlength="64" placeholder="本人实名" />
      <view v-if="previousId" class="muted mt-16">重新提交自 #{{ previousId }}</view>
      <button class="btn mt-16" :disabled="saving" @click="applyResident">申请成为同住人</button>
    </view>
    <view v-else class="card">
      <view class="title">同住申请记录</view>
      <view v-if="recordState === 'error'" class="link" @click="loadMyApplications">加载失败，点击重试</view>
      <view v-else-if="recordState === 'loading'" class="muted">正在加载…</view>
      <view v-else-if="!myApplications.length" class="muted">暂无同住人申请</view>
      <view v-for="item in myApplications" :key="item.id" class="list-item">
        <text>{{ item.unit?.specific_part }}</text>
        <text class="muted" style="margin-left: 12rpx">{{ statusLabel('application', item.status) }}</text>
        <view class="muted">实名：{{ item.applicant_name || '—' }}</view>
        <view class="muted">提交 {{ formatDateTime(item.created_at) }}<text v-if="item.decided_at"> · 处理 {{ formatDateTime(item.decided_at) }}</text></view>
        <view v-if="item.withdrawn_at" class="muted">撤回 {{ formatDateTime(item.withdrawn_at) }}</view>
        <view v-if="item.previous_application_id" class="muted">重新提交自 #{{ item.previous_application_id }}</view>
        <view v-if="item.decided_at" class="muted">处理备注：{{ item.decision_note || '—' }}</view>
        <view v-if="item.reject_reason" class="muted">驳回原因：{{ item.reject_reason }}</view>
        <button v-if="item.status === 'PENDING'" class="btn btn--danger btn--compact mt-16" @click="withdraw(item)">撤回</button>
        <button v-if="item.status === 'WITHDRAWN'" class="btn btn--compact mt-16" @click="resubmit(item)">重新提交</button>
      </view>
    </view>
  </view>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import UnitPicker from '@/components/UnitPicker.vue'
import { api } from '@/utils/api'

import { formatDateTime, statusLabel } from '@/utils/labels'

const props = defineProps({ records:Boolean })

const applyUnitId = ref(null)
const active = ref(props.records ? 'records' : 'select')
const address = ref('')
function choose(unit) { address.value = unit.specific_part }
function next() {
  if (!applyUnitId.value) return toast('请先选择房号')
  active.value = 'new'
}
function reselect() {
  if (saving.value) return
  applyUnitId.value = null
  address.value = ''
  active.value = 'select'
}
const applicantName = ref('')
const previousId = ref(null)
const saving = ref(false)
const recordState = ref('loading')
const myApplications = ref([])

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

const listOf = (data) => data?.results || data || []

async function loadMyApplications() {
  recordState.value = 'loading'
  myApplications.value = []
  try {
    myApplications.value = listOf(await api.myResidentApplications())
    recordState.value = 'ready'
  } catch (e) {
    recordState.value = 'error'
    toast(e.message)
  }
}

async function applyResident() {
  if (saving.value) return
  if (!applyUnitId.value) return toast('请先选择房号')
  const name = applicantName.value.trim()
  if (!name) return toast('请输入本人实名')
  saving.value = true
  try {
    await api.createResidentApplication({
      unit_id: applyUnitId.value,
      applicant_name: name,
      ...(previousId.value ? { previous_application_id: previousId.value } : {})
    })
    toast('申请已提交，等待产权业主审批')
    applyUnitId.value = null
    applicantName.value = ''
    previousId.value = null
    await loadMyApplications()
    active.value = 'records'
  } catch (e) {
    toast(e.message)
  } finally {
    saving.value = false
  }
}

function resubmit(item) {
  applyUnitId.value = item.unit?.unit_id || null
  applicantName.value = item.applicant_name || ''
  address.value = item.unit?.specific_part || ''
  previousId.value = item.id
  active.value = 'new'
}

function withdraw(item) {
  uni.showModal({
    title: '撤回申请',
    content: '撤回后该申请不可恢复，可修改信息后重新提交。确认撤回？',
    confirmText: '确认撤回',
    success: async ({ confirm }) => {
      if (!confirm) return
      try {
        await api.withdrawResidentApplication(item.id)
        await loadMyApplications()
        toast('已撤回')
      } catch (error) {
        toast(error.message)
      }
    }
  })
}

onMounted(() => { if (props.records) loadMyApplications() })
</script>
