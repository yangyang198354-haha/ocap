<template>
  <ThemeRoot>
    <view class="page-head"><view class="page-title">审批待办</view></view>
    <view class="card">
      <view class="row">
        <button class="btn btn--compact" :class="{ 'btn--secondary': view !== 'todo' }" @click="changeView('todo')">待办</button>
        <button class="btn btn--compact" :class="{ 'btn--secondary': view !== 'handled' }" @click="changeView('handled')">已处理</button>
        <picker :range="scopes" range-key="label" :value="scopeIndex" @change="changeScope">
          <view class="field">{{ scopes[scopeIndex].label }}</view>
        </picker>
      </view>
    </view>
    <view class="card">
      <view class="title">事项列表</view>
      <view v-if="loading && !items.length" class="muted">正在加载…</view>
      <view v-else-if="error" class="muted">{{ error }} <text class="link" @click="load(page)">重试</text></view>
      <view v-else-if="!items.length" class="muted">{{ view === 'handled' ? '暂无已处理记录' : '暂无待办' }}</view>
      <view v-for="task in items" :key="task.instance_id" class="list-item">
        <view>{{ task.title || task.subject_title || task.subject_type }}</view>
        <view class="muted">提交人：{{ task.submitter?.display_name || task.submitter_label || '—' }} · {{ formatDateTime(task.submitted_at) }}</view>
        <view v-if="task.step_order && (view === 'todo' || task.status === 'PENDING')" class="muted">
          当前第 {{ task.step_order }} 步 · {{ task.step_name }}（{{ STEP_STRATEGY_LABELS[task.step_strategy] || task.step_strategy }}）
        </view>
        <template v-if="view === 'handled'">
          <view class="muted">我的处理：{{ task.my_action === 'APPROVE' ? '同意' : '拒绝' }} · {{ formatDateTime(task.my_acted_at) }}</view>
          <view class="muted">审批意见：{{ task.my_comment || '—' }}</view>
          <view class="muted">整单状态：{{ task.status === 'PENDING' ? '审批中' : (APPROVAL_STATUS_LABELS[task.status] || task.status) }}</view>
        </template>
        <view class="row mt-16">
          <button class="btn btn--compact btn--secondary" @click="open(task)">{{ view === 'handled' ? '审批过程' : '查看进度' }}</button>
          <template v-if="view === 'todo'">
            <button class="btn btn--compact" @click="open(task, 'APPROVE')">同意</button>
            <button class="btn btn--compact btn--danger" @click="open(task, 'REJECT')">拒绝</button>
          </template>
        </view>
      </view>
    </view>
    <PagerBar :total="total" :page="page" :page-size="pageSize" @page="load" @size="resize" />
    <ApprovalDialog :target="approval" @close="approval = null" />
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import PagerBar from '@/components/PagerBar.vue'
import ApprovalDialog from '@/components/ApprovalDialog.vue'
import { api } from '@/utils/api'
import { APPROVAL_STATUS_LABELS, STEP_STRATEGY_LABELS, formatDateTime } from '@/utils/labels'
import { useNumberedPaging } from '@/utils/paging'

const scopes = [
  { label: '全部类型', value: '' }, { label: '决议', value: 'RESOLUTION' },
  { label: '报销/备用金', value: 'EXPENSE' }, { label: '收入表', value: 'INCOME' }
]
const view = ref('todo')
const approval = ref(null)
const scopeIndex = ref(0)
const { items, total, page, pageSize, loading, error, load, resize } = useNumberedPaging(params => {
  const scope = scopes[scopeIndex.value].value
  return api.tasks({ ...params, view: view.value, ...(scope ? { scope } : {}) })
})

function changeView(value) {
  if (view.value === value) return
  view.value = value
  return load()
}

function changeScope(event) {
  scopeIndex.value = Number(event.detail.value)
  return load()
}

function open(task, action) {
  if (action) return uni.navigateTo({ url: `/pages/approvals/detail?id=${task.instance_id}&action=${action}` })
  approval.value = { id: task.instance_id }
}

onShow(() => load(page.value))
</script>
