<template>
  <view class="wb" :class="{ 'wb-form': canDecide }">
    <view v-if="!timeline && !error" class="card">
      <view class="title">审批详情</view>
      <view class="muted">正在加载审批过程…</view>
    </view>
    <template v-if="!pendingAction || !canDecide">
    <view v-if="timeline" class="wb-card">
      <view class="row" style="justify-content: space-between">
        <view class="title">{{ timeline.subject_title }}</view>
        <text class="muted">{{ textOf(APPROVAL_STATUS_LABELS, timeline.status) }}</text>
      </view>
      <view v-if="timeline.submitter?.display_name || timeline.submitter_label" class="muted">提交人：{{ timeline.submitter?.display_name || timeline.submitter_label }}</view>
      <view class="muted">提交于 {{ formatDateTime(timeline.submitted_at) }}</view>
      <view class="muted">审批轮次：{{ timeline.revision }}</view>
      <button v-if="timeline.has_signatures" class="btn" :disabled="exporting" @click="downloadPdf">下载 / 打开签字 PDF</button>
      <view v-if="timeline.has_signatures" class="muted">可通过文件菜单保存，再使用支持PDF的工具打印。</view>
    </view>
    <view v-if="doc" class="wb-card">
      <view class="wb-title">{{ doc.type_label }}</view>
      <view v-for="field in fields" :key="field[0]" class="wb-pair">
        <text class="wb-note">{{ field[0] }}</text><text>{{ field[1] }}</text>
      </view>
      <view v-for="file in doc.attachments" :key="file.id" class="wb-link" @click="previewFile(file)">查看凭证 · {{ file.name }} ›</view>
      <view v-if="doc.detail_count" class="wb-label">明细 · 共 {{ doc.detail_count }} 条</view>
      <view v-for="(line, i) in docLines" :key="i" class="wb-tail">{{ line }}</view>
      <button v-if="docLines.length < doc.detail_count" class="wb-button" :disabled="busy" @click="moreLines">更多明细</button>
    </view>
    <view v-if="timeline" class="wb-card">
    <view class="wb-title" style="margin-bottom:24rpx">审批进度</view>
    <view v-for="step in timeline.steps" :key="step.order" class="wb-step" :class="step.status">
      <view class="row" style="justify-content: space-between">
        <text class="title">第 {{ step.order }} 步 · {{ step.name }}</text>
        <text class="muted">{{ textOf(STEP_STATUS_LABELS, step.status) }}</text>
      </view>
      <view class="muted">{{ textOf(STEP_STRATEGY_LABELS, step.strategy) }} · 到达：{{ step.reached_at ? formatDateTime(step.reached_at) : '未开始' }}</view>
      <view v-for="(action, index) in step.actions" :key="index" class="list-item">
        <view>
          <text>{{ action.actor_label }} · {{ textOf(APPROVAL_ACTION_LABELS, action.action) }}</text>
          <view class="muted">{{ formatDateTime(action.acted_at) }}</view>
          <view v-if="action.comment" class="muted">备注：{{ action.comment }}</view>
          <image v-if="action.signature_preview" :src="action.signature_preview" class="signature-preview" mode="aspectFit" />
          <view v-else-if="action.signature_status === 'LEGACY_UNSIGNED'" class="muted">历史记录未采集签字</view>
        </view>
      </view>
    </view>

    </view>
    <view v-if="canDecide" class="wb-dock">
      <button class="wb-button danger" @click="pendingAction = 'REJECT'">拒绝</button>
      <button class="wb-button main" @click="pendingAction = 'APPROVE'">同意并签名</button>
    </view>
    </template>
    <ApprovalSignature v-if="canDecide && pendingAction" :key="`${timeline.id}-${timeline.current_step_order}-${pendingAction}`" :timeline="timeline" :action="pendingAction" @cancel="pendingAction = ''" @done="decisionDone" @refresh="load" />
    <view v-if="error" class="card muted">{{ error }}</view>
  </view>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { previewFile, toast } from '@/utils/workbench'
import { api } from '@/utils/api'
import {
  APPROVAL_ACTION_LABELS, APPROVAL_STATUS_LABELS, STEP_STATUS_LABELS, STEP_STRATEGY_LABELS, formatDateTime
} from '@/utils/labels'
import ApprovalSignature from '@/components/ApprovalSignature.vue'
import { openApprovalPdf } from '@/utils/approvalPdf'

const textOf = (table, code) => table[code] || code

const props = defineProps({
  instanceId: { type: [Number, String], required: true },
  action: { type: String, default: '' },
  readonly: Boolean
})
const timeline = ref(null)
const doc = computed(() => timeline.value?.document)
const fields = computed(() => (doc.value?.fields || []).filter(pair => pair[1] !== ''))
const docLines = computed(() => (doc.value?.details || []).map(line => line.filter(pair => pair[1]).map(pair => pair.join(' ')).join(' · ')))
const busy = ref(false)
async function moreLines() {
  if (busy.value) return
  busy.value = true
  try {
    const response = await api.instance(props.instanceId, { document: 1, offset: docLines.value.length })
    if (response.status !== timeline.value.status || !response.document) return load()
    doc.value.details.push(...response.document.details)
  } catch (e) { toast(e.message) }
  finally { busy.value = false }
}
const canDecide = ref(false)
const pendingAction = ref(['APPROVE', 'REJECT'].includes(props.action) ? props.action : ''), error = ref(''), exporting = ref(false)

async function load() {
  try {
    error.value = ''
    timeline.value = await api.instance(props.instanceId, { document: 1 })
    canDecide.value = !props.readonly && timeline.value.can_decide === true
  } catch (e) {
    timeline.value = null
    canDecide.value = false
    error.value = e?.message || '审批过程加载失败'
  }
}

function decisionDone(value) {
  timeline.value = { ...value, document: doc.value }; canDecide.value = value.can_decide === true; pendingAction.value = ''
  uni.showToast({ title: '已处理', icon: 'none' })
}
async function downloadPdf() {
  if (exporting.value) return
  exporting.value = true
  try { await openApprovalPdf(props.instanceId) }
  catch (e) { uni.showToast({ title: e.message, icon: 'none' }) }
  finally { exporting.value = false }
}

onMounted(load)
</script>
<style scoped>.signature-preview { display: block; width: 280px; height: 112px; background: white; }</style>
