<template>
  <ThemeRoot>
    <view class="wb">
      <view class="wb-tabs">
        <button :class="{active: view === 'todo'}" @click="changeView('todo')">待我审批{{ pending ? ' ' + pending : '' }}</button>
        <button :class="{active: view === 'handled'}" @click="changeView('handled')">已处理</button>
      </view>
      <view class="wb-chips">
        <button v-for="(label, key) in filters" :key="key" class="wb-chip" :class="{active: key === kind}" @click="changeKind(key)">{{ label }}</button>
      </view>
      <view v-for="task in items" :key="task.instance_id" class="wb-card" role="button" @click="open(task)">
        <view class="wb-pair">
          <view class="wb-row">
            <image :src="'/static/dashboard/' + (icons[task.subject_type] || 'approval') + '.svg'" class="wb-icon" />
            <text v-if="task.category">{{ task.category }} · </text>{{ labels[task.claim_type || task.subject_type] || '审批事项' }}
          </view>
          <text class="wb-tag" :class="task.status || 'PENDING'">{{ view === 'todo' ? '待我审批' : APPROVAL_STATUS_LABELS[task.status] }}</text>
        </view>
        <view class="wb-pair">
          <text class="wb-title">{{ task.title || task.subject_title }}</text>
          <text v-if="task.amount != null" class="wb-num">{{ cash(task.amount) }}</text>
        </view>
        <view class="wb-meta">
          <text>{{ task.submitter?.display_name || task.submitter_label || '—' }}</text>
          <text>{{ formatDateTime(task.submitted_at) }}</text>
          <text>{{ task.account_name }}</text>
        </view>
        <view v-if="view === 'handled'" class="wb-note">
          我已{{ task.my_action === 'APPROVE' ? '同意' : '拒绝' }} · {{ formatDateTime(task.my_acted_at) }}
          <view v-if="task.my_comment">{{ task.my_comment }}</view>
        </view>
        <view class="wb-tail">
          <view v-if="task.step_order && (!task.status || task.status === 'PENDING')" class="wb-row">
            <view v-if="task.step_count" class="track"><view class="track-fill" :style="{width: (100 * task.step_order / task.step_count) + '%'}" /></view>
            {{ task.step_name }} · {{ task.step_order }}{{ task.step_count ? '/' + task.step_count : '' }}
          </view>
          <text v-else>查看记录</text>
          <text class="wb-link">{{ view === 'todo' ? '去审批' : '审批过程' }} ›</text>
        </view>
      </view>
      <view v-if="error" class="wb-empty" @click="load()">{{ error }} · 点击重试</view>
      <view v-else-if="loading" class="wb-empty">正在加载…</view>
      <view v-else-if="!items.length" class="wb-empty">{{ view === 'todo' ? '暂无待办' : '暂无已处理记录' }}</view>
      <button v-else-if="hasMore" class="wb-button" @click="load(true)">加载更多</button>
      <view v-else class="wb-empty">共 {{ total }} 条</view>
    </view>
  </ThemeRoot>
</template>
<script setup>
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { api } from '@/utils/api'
import { APPROVAL_STATUS_LABELS, formatDateTime } from '@/utils/labels'
import { cash, useWorkList } from '@/utils/workbench'

const filters = { all: '全部', REIMBURSEMENT: '报销', ADVANCE: '备用金', SETTLEMENT: '核销', income_sheet: '收入', historical_expense_batch: '支出', resolution: '决议' }
const labels = { ...filters, REIMBURSEMENT: '报销申请', ADVANCE: '备用金预借', SETTLEMENT: '备用金核销', historical_expense_batch: '历史支出', income_sheet: '收入表' }
const icons = { claim: 'claim', resolution: 'approval', historical_expense_batch: 'upload', income_sheet: 'income' }
const view = ref('todo'), kind = ref('all'), pending = ref(0)
const { items, total, loading, error, hasMore, load } = useWorkList(params =>
  api.tasks({ ...params, view: view.value, summary: 1, ...(kind.value === 'all' ? {} : { kind: kind.value }) }))
async function refresh() {
  await load()
  if (view.value === 'todo' && kind.value === 'all' && !error.value) pending.value = total.value
}
function changeView(value) {
  view.value = value
  changeKind('all')
}
function changeKind(value) {
  kind.value = value
  return refresh()
}
function open(task) {
  uni.navigateTo({ url: '/pages/approvals/detail?id=' + task.instance_id + (view.value === 'handled' ? '&readonly=1' : '') })
}
onShow(refresh)
</script>
<style scoped>
.track { width:86rpx; height:9rpx; border-radius:var(--radius-sm); background:var(--line); overflow:hidden }
.track-fill { height:100%; background:var(--accent) }
.wb-chips { gap:8rpx }
.wb-chips .wb-chip { padding:0 10rpx; flex:1; white-space:nowrap }
</style>
