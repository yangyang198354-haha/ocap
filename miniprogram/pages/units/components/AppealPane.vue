<!-- MOD-179 / IFC-398：身份核验下的“认证申请”和“我的申请”页签。 -->
<template>
  <view>
    <view class="sub-tabs">
      <view class="sub-tab" :class="{ 'is-active': subTab === 'appeal' }" @click="subTab = 'appeal'">认证申请</view>
      <view class="sub-tab" :class="{ 'is-active': subTab === 'mine' }" @click="subTab = 'mine'">我的申请</view>
    </view>

    <view v-show="subTab === 'appeal'" class="card">
      <view class="title">认证申请</view>
      <view class="muted">姓名与手机号未能通过清册核对时，可选择房屋、填写产权人姓名并添加 1–5 份产权证明（JPG、PNG 或 PDF，单份不超过 10 MB）。点击“提交申请”后，材料将一并提交给管理员审核。</view>
      <UnitPicker v-model="pickedUnitId" @change="onUnitPicked" />
      <view v-if="pickedUnitId && pickedLabel" class="muted mt-16">已带入房屋：{{ pickedLabel }}</view>
      <view v-if="previousId" class="muted mt-16">原申请房屋：{{ previousUnit }} · 重新提交自 #{{ previousId }}</view>
      <input v-model="ownerName" class="field mt-16" maxlength="64" placeholder="产权人名字" />
      <button class="btn btn--secondary mt-16" :disabled="saving" @click="chooseProof">选择产权证明</button>
      <view v-if="proofs.length" class="muted mt-16">已选 {{ proofs.length }} 份（最多 {{ MAX_PROOFS }} 份）</view>
      <view v-for="(file, index) in proofs" :key="file.path" class="list-item row">
        <text>{{ file.name }}</text>
        <button class="btn btn--compact btn--secondary" :disabled="saving" @click="proofs.splice(index, 1)">移除</button>
      </view>
      <button class="btn mt-16" :disabled="saving" @click="submitAppeal">提交申请</button>
    </view>

    <view v-show="subTab === 'mine'" class="card">
      <view class="title">我的申请</view>
      <view v-if="!myAppeals.length" class="muted">暂无认证申请</view>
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
  prefillName: { type: String, default: '' },
  prefillUnitId: { type: Number, default: null },
  prefillUnitLabel: { type: String, default: '' }
})
const emit = defineEmits(['submitted'])

const subTab = ref('appeal')
const pickedUnitId = ref(props.prefillUnitId || null)
const pickedLabel = ref(props.prefillUnitLabel || '')
const ownerName = ref('')
const proofs = ref([])
const previousId = ref(null)
const previousUnit = ref('')
const saving = ref(false)
const myAppeals = ref([])
const MAX_PROOFS = 5

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

const listOf = (data) => data?.results || data || []

function onUnitPicked(payload) {
  pickedLabel.value = payload?.specific_part || payload?.label || ''
}

watch(pickedUnitId, (value) => {
  if (!value) pickedLabel.value = ''
})

async function loadMyAppeals() {
  try {
    myAppeals.value = listOf(await api.myAppeals())
  } catch (e) {
    toast(e.message)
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

onMounted(loadMyAppeals)
</script>

<style scoped>
.sub-tabs { display: flex; gap: 8rpx; margin-bottom: 16rpx; }
.sub-tab {
  flex: 1; text-align: center; padding: 16rpx 0; font-size: 26rpx; color: var(--muted);
  background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-md);
}
.sub-tab.is-active { color: var(--accent-text); font-weight: 650; border-color: currentColor; }
</style>
