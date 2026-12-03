<template>
  <ThemeRoot>
  <view>
    <view v-if="!timeline" class="card">
      <view class="title">审批详情</view>
      <view class="muted">正在加载审批过程…</view>
    </view>
    <view v-if="timeline" class="card">
      <view class="row" style="justify-content: space-between">
        <view class="title">{{ timeline.subject_title }}</view>
        <text class="muted">{{ textOf(APPROVAL_STATUS_LABELS, timeline.status) }}</text>
      </view>
      <view class="muted">提交于 {{ formatDateTime(timeline.submitted_at) }}</view>
      <view class="muted">审批轮次：{{ timeline.revision }}</view>
      <button v-if="timeline.has_signatures" class="btn" :disabled="exporting" @click="downloadPdf">下载 / 打开签字 PDF</button>
      <view v-if="timeline.has_signatures" class="muted">可通过文件菜单保存，再使用支持PDF的工具打印。</view>
    </view>
    <view v-for="step in timeline?.steps || []" :key="step.order" class="card">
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

    <view v-if="canDecide" class="card">
      <view class="title">审批处理</view>
      <view class="row" style="margin-top: 16rpx">
        <button class="btn" @click="pendingAction = 'APPROVE'">通过并签字</button>
        <button class="btn btn--danger" style="margin-left: 16rpx" @click="pendingAction = 'REJECT'">拒绝并签字</button>
      </view>
    </view>
    <ApprovalSignature v-if="canDecide && pendingAction" :key="`${timeline.id}-${timeline.current_step_order}-${pendingAction}`" :timeline="timeline" :action="pendingAction" @cancel="pendingAction = ''" @done="decisionDone" @refresh="load" />
    <view v-if="error" class="card muted">{{ error }}</view>
  </view>
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { api } from '@/utils/api'
import {
  APPROVAL_ACTION_LABELS, APPROVAL_STATUS_LABELS, STEP_STATUS_LABELS, STEP_STRATEGY_LABELS, formatDateTime
} from '@/utils/labels'
import ThemeRoot from '@/components/ThemeRoot.vue'
import ApprovalSignature from '@/components/ApprovalSignature.vue'
import { openApprovalPdf } from '@/utils/approvalPdf'

const textOf = (table, code) => table[code] || code

const instanceId = ref(null)
const timeline = ref(null)
const canDecide = ref(false)
const pendingAction = ref(''), error = ref(''), exporting = ref(false)

async function load() {
  try {
    timeline.value = await api.instance(instanceId.value)
    canDecide.value = timeline.value.can_decide === true
  } catch (e) {
    timeline.value = null
    canDecide.value = false
    error.value = e?.message || '审批过程加载失败'
  }
}

function decisionDone(value) {
  timeline.value = value; canDecide.value = value.can_decide === true; pendingAction.value = ''
  uni.showToast({ title: '已处理', icon: 'none' })
}
async function downloadPdf() {
  if (exporting.value) return
  exporting.value = true
  try { await openApprovalPdf(instanceId.value) }
  catch (e) { uni.showToast({ title: e.message, icon: 'none' }) }
  finally { exporting.value = false }
}

onLoad((options) => {
  instanceId.value = Number(options?.id || 0)
  if (['APPROVE', 'REJECT'].includes(options?.action)) pendingAction.value = options.action
  load()
})
</script>
<style scoped>.signature-preview { display: block; width: 280px; height: 112px; background: white; }</style>
