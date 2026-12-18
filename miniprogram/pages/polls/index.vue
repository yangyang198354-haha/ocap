<template>
  <ThemeRoot>
    <view class="page-head row">
      <view class="page-title">{{ kind === 'REP_VOTE' ? '业主代表表决' : POLLS_TITLE }}</view>
      <button v-if="auth.isChairOrVice" class="btn btn--compact" @click="creating = true">发起</button>
    </view>
    <PortalDialog v-if="creating && auth.isChairOrVice" open label="发起投票/调查" @close="creating = false">
      <PollForm @cancel="creating = false" @saved="created" />
    </PortalDialog>
    <view class="card muted">截止后统一汇总；截止前任何人（含发起人）不可查看结果。</view>
    <view class="card">
      <view class="poll-filters">
        <view v-for="filter in filters" :key="filter.key" role="button" class="feed-tab"
              :class="{ selected: status === filter.key }" @click="selectStatus(filter.key)">{{ filter.label }}</view>
      </view>
      <view v-if="loading && !items.length" class="muted">正在加载…</view>
      <view v-else-if="error" class="muted">{{ error }} <text class="link" @click="load(page)">重试</text></view>
      <view v-else-if="!items.length" class="muted">暂无相关记录</view>
      <view v-for="item in items" :key="item.id" class="list-item" @click="open(item)">
        <text>{{ item.title }}</text>
        <StatusTag class="muted-gap" :status="item.status" />
        <view v-if="item.deadline" class="muted">截止 {{ formatDateTime(item.deadline) }}</view>
      </view>
    </view>
    <PagerBar :total="total" :page="page" :page-size="pageSize" @page="load" @size="resize" />
  </ThemeRoot>
</template>

<script setup>
import { POLLS_TITLE } from '../../../shared/portal-titles.mjs'
import { ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import StatusTag from '@/components/StatusTag.vue'
import PagerBar from '@/components/PagerBar.vue'
import PortalDialog from '@/components/PortalDialog.vue'
import { api } from '@/utils/api'
import { formatDateTime } from '@/utils/labels'
import { useNumberedPaging } from '@/utils/paging'
import { useAuthStore } from '@/store/auth'
import PollForm from './PollForm.vue'

const auth = useAuthStore()
const creating = ref(false)
const filters = [{ key: '', label: '全部' }, { key: 'OPEN', label: '进行中' }, { key: 'CLOSED', label: '已结束' }]
const status = ref('')
const kind = ref('')
onLoad(options => {
  creating.value = options?.create === '1'
  if (filters.some(f => f.key === options?.status)) status.value = options.status
  if (['SURVEY', 'REP_VOTE'].includes(options?.kind)) kind.value = options.kind
})
function selectStatus(key) {
  status.value = key
  return load(1)
}
const { items, total, page, pageSize, loading, error, load, resize } = useNumberedPaging(params => api.polls({
  ...params, ...(status.value ? { status: status.value } : {}), ...(kind.value ? { kind: kind.value } : {})
}))

function open(item) {
  uni.navigateTo({ url: '/pages/polls/detail?id=' + item.id })
}

function created() {
  status.value = ''
  kind.value = ''
  creating.value = false
  return load()
}

onShow(() => {
  auth.fetchMe().catch(() => null)
  return load(page.value)
})
</script>

<style scoped>
.poll-filters { display:flex; gap:20px; margin-bottom:12px }
</style>
