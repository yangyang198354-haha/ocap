<!-- MOD-179 / IFC-398：同住信息面板，含发起申请与申请记录。 -->
<template>
  <view>
    <view class="page-head"><view class="page-title">{{ MP_USER_TITLES.residents }}</view></view>
    <view class="row card">
      <button class="btn btn--compact" :class="{ 'btn--secondary': active !== 'new' }" @click="active = 'new'">发起申请</button>
      <button class="btn btn--compact" :class="{ 'btn--secondary': active !== 'records' }" @click="active = 'records'">申请记录</button>
    </view>
    <view v-if="active === 'new'" class="card">
      <view class="muted">申请成为同住人须填写本人实名；同住人须先有产权业主，由产权业主审批。</view>
      <UnitPicker v-model="applyUnitId" />
      <input v-model="applicantName" class="field mt-16" maxlength="64" placeholder="本人实名" />
      <view v-if="previousId" class="muted mt-16">重新提交自 #{{ previousId }}</view>
      <button class="btn mt-16" :disabled="saving" @click="applyResident">申请成为同住人</button>
    </view>
    <view v-else class="card">
      <view v-if="!myApplications.length" class="muted">暂无同住人申请</view>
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
import { MP_USER_TITLES } from '@/utils/menu'
import { formatDateTime, statusLabel } from '@/utils/labels'

const emit = defineEmits(['refresh'])

const applyUnitId = ref(null)
const active = ref('new')
const applicantName = ref('')
const previousId = ref(null)
const saving = ref(false)
const myApplications = ref([])

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

const listOf = (data) => data?.results || data || []

async function loadMyApplications() {
  try {
    myApplications.value = listOf(await api.myResidentApplications())
  } catch (e) {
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
    emit('refresh')
  } catch (e) {
    toast(e.message)
  } finally {
    saving.value = false
  }
}

function resubmit(item) {
  applyUnitId.value = item.unit?.unit_id || item.unit?.id || null
  applicantName.value = item.applicant_name || ''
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

onMounted(loadMyApplications)
</script>
