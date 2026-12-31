<template>
  <view>
    <view v-if="subTab === 'appeal'" class="card">
      <view class="title">认证申请</view>
      <view class="muted">姓名与手机号未能通过清册核对时，可选择房屋、填写产权人姓名并添加 1–5 份产权证明（JPG、PNG 或 PDF，单份不超过 10 MB）。点击“提交申请”后，材料将提交给平台管理员审核，仅用于核验站内业主身份。</view>
      <view v-if="prefillUnitId && !previousId">
        <button class="btn btn--secondary mt-16" :disabled="saving" @click="emit('back')">返回核对</button>
      </view>
      <UnitPicker v-else-if="!pickedUnitId || !pickedLabel" v-model="pickedUnitId" @change="onUnitPicked" />
      <view v-if="pickedUnitId && pickedLabel" class="muted mt-16">已带入房屋：{{ pickedLabel }}</view>
      <view v-if="pickedUnitId && pickedLabel && !prefillUnitId" class="link" @click="reselect">重新选择房屋 ›</view>
      <view v-if="previousId" class="muted mt-16">原申请房屋：{{ previousUnit }} · 重新提交自 #{{ previousId }}</view>
      <view class="ui-label">产权人姓名</view>
      <input v-model="ownerName" :disabled="saving" class="field mt-16" maxlength="64" placeholder="产权人名字" />
      <view class="ui-label">产权证明 · {{ proofs.length }} / {{ MAX_PROOFS }}</view>
      <button class="btn btn--secondary mt-16" :disabled="saving" @click="chooseProof">选择产权证明</button>

      <view v-for="(file, index) in proofs" :key="file.path" class="list-item row">
        <text>{{ file.name }}</text>
        <button class="btn btn--compact btn--secondary" :disabled="saving" @click="proofs.splice(index, 1)">移除</button>
      </view>
      <button class="btn mt-16" :disabled="saving" @click="submitAppeal">提交申请</button>
    </view>

    <view v-else-if="subTab === 'mine'" class="card">
      <view class="title">产权证明审核</view>
      <view v-if="recordState === 'error'" class="link" @click="loadMyAppeals">加载失败，点击重试</view>
      <view v-else-if="recordState === 'loading'" class="muted">正在加载…</view>
      <view v-else-if="!myAppeals.length" class="muted">暂无认证申请</view>
      <view v-for="item in myAppeals" :key="item.id" class="list-item">
        <text>{{ item.unit?.specific_part }}</text>
        <text class="muted" style="margin-left: 12rpx">{{ statusLabel('appeal', item.status) }}</text>
        <view class="muted">提交 {{ formatDateTime(item.submitted_at) }}<text v-if="item.decided_at"> · 处理 {{ formatDateTime(item.decided_at) }}</text></view>
        <view v-if="item.withdrawn_at" class="muted">撤回 {{ formatDateTime(item.withdrawn_at) }}</view>
        <view v-if="item.previous_appeal_id" class="muted">重新提交自 #{{ item.previous_appeal_id }}</view>
        <view v-if="item.decided_at" class="muted">处理备注：{{ item.decision_note || '—' }}</view>
        <view v-if="item.status === 'REJECTED' && item.reject_reason" class="muted">驳回原因：{{ item.reject_reason }}</view>
        <button v-if="item.status === 'PENDING'" class="btn btn--danger btn--compact mt-16" @click="withdraw(item)">撤回</button>
        <button v-if="item.status === 'WITHDRAWN'" class="btn btn--compact mt-16" @click="resubmit(item)">重新提交</button>
      </view>
    </view>
  </view>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import UnitPicker from '@/components/UnitPicker.vue'
import { api } from '@/utils/api'
import { formatDateTime, statusLabel } from '@/utils/labels'

const props = defineProps({
  records:Boolean,
  prefillName: { type: String, default: '' },
  prefillUnitId: { type: Number, default: null },
  prefillUnitLabel: { type: String, default: '' }
})
const emit = defineEmits(['submitted', 'back'])

const subTab = ref(props.records ? 'mine' : 'appeal')
const pickedUnitId = ref(props.prefillUnitId || null)
const pickedLabel = ref(props.prefillUnitLabel || '')
const ownerName = ref('')
const proofs = ref([])
const previousId = ref(null)
const previousUnit = ref('')
const saving = ref(false)
const recordState = ref('loading')
const myAppeals = ref([])
const MAX_PROOFS = 5

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

const listOf = (data) => data?.results || data || []

function reselect() {
  if (saving.value) return
  pickedUnitId.value = null
  pickedLabel.value = ''
}
function onUnitPicked(payload) {
  pickedLabel.value = payload?.specific_part || payload?.label || ''
}

watch(pickedUnitId, (value) => {
  if (!value) pickedLabel.value = ''
})

async function loadMyAppeals() {
  recordState.value = 'loading'
  myAppeals.value = []
  try {
    myAppeals.value = listOf(await api.myAppeals())
    recordState.value = 'ready'
  } catch {
    recordState.value = 'error'
  }
}

function chooseProof() {
  const remaining = MAX_PROOFS - proofs.value.length
  if (remaining <= 0) return toast('最多选择 5 份产权证明')
  const accept = ({ tempFiles }) => {
    for (const file of tempFiles.slice(0, remaining)) {
      const path = file.path || file.tempFilePath
      if (!path || proofs.value.some((entry) => entry.path === path)) continue
      if (file.size > 10 * 1024 * 1024) {
        toast('单份产权证明不得超过 10 MB')
        continue
      }
      proofs.value.push({ path, name: file.name || path.split('/').pop(), id: null })
    }
  }
  if (uni.chooseMessageFile) {
    uni.chooseMessageFile({ count: remaining, type: 'file', extension: ['jpg', 'jpeg', 'png', 'pdf'], success: accept })
  } else {
    uni.chooseImage({ count: remaining, success: accept })
  }
}

async function submitAppeal() {
  if (saving.value) return
  if (!pickedUnitId.value) return toast('请先选择房号')
  const name = ownerName.value.trim()
  if (!name) return toast('请输入产权人名字')
  if (!proofs.value.length) return toast('请先选择产权证明')
  saving.value = true
  try {
    for (const file of proofs.value) {
      if (!file.id) file.id = (await api.upload(file.path, 'APPEAL_PROOF')).id
    }
    await api.createAppeal({
      unit_id: pickedUnitId.value,
      owner_name: name,
      proof_ids: proofs.value.map((file) => file.id),
      ...(previousId.value ? { previous_appeal_id: previousId.value } : {})
    })
    toast('认证申请已提交')
    proofs.value = []
    pickedUnitId.value = null
    pickedLabel.value = ''
    ownerName.value = ''
    previousId.value = null
    previousUnit.value = ''
    if (props.prefillUnitId) { emit('submitted'); return }
    await loadMyAppeals()
    subTab.value = 'mine'
    emit('submitted')
  } catch (e) {
    toast(e.message)
  } finally {
    saving.value = false
  }
}

function resubmit(item) {
  previousId.value = item.id
  pickedUnitId.value = item.unit?.unit_id || null
  pickedLabel.value = item.unit?.specific_part || ''
  previousUnit.value = item.unit?.specific_part || ''
  ownerName.value = ''
  proofs.value = []
  subTab.value = 'appeal'
}

function withdraw(item) {
  uni.showModal({
    title: '撤回认证申请',
    content: '撤回后无法恢复这条认证申请，可修改信息后重新提交。确认撤回？',
    confirmText: '确认撤回',
    success: async ({ confirm }) => {
      if (!confirm) return
      try {
        await api.withdrawAppeal(item.id)
        await loadMyAppeals()
        toast('已撤回')
      } catch (error) {
        toast(error.message)
      }
    }
  })
}

// 认证产权未匹配时带入姓名，切换到“认证申请”。
watch(() => props.prefillName, (name) => {
  if (!name) return
  ownerName.value = name
  subTab.value = 'appeal'
}, { immediate: true })

onMounted(() => { if (props.records) loadMyAppeals() })
</script>
