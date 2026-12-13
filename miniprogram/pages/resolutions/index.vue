<template>
  <ThemeRoot>
  <view>
    <view class="page-head">
      <view class="row">
        <view class="page-title">{{ titles[scope] }}</view>
        <button v-if="auth.isChairOrVice" class="btn btn--compact" @click="creating = true">发起决议</button>
      </view>
    </view>
    <view class="card row">
      <button v-for="(label, key) in tabs" :key="key" class="btn btn--compact"
        :class="{ 'btn--secondary': key !== scope }" @click="selectScope(key)">{{ label }}</button>
    </view>
    <PortalDialog v-if="creating && auth.isChairOrVice" open label="发起决议" @close="closeForm">
      <ResolutionForm :origin="origin" @cancel="closeForm" @saved="created" />
    </PortalDialog>
    <view v-if="loading && !items.length" class="card muted">正在加载决议</view>
    <view v-else-if="error" class="card muted">{{ error }} <text class="link" @click="load(page)">重试</text></view>
    <view v-else-if="!items.length" class="card muted">暂无决议</view>
    <view v-for="group in groups" :key="group.label">
    <view v-if="group.label" class="card title">{{ group.label }}</view>
    <view v-for="item in group.rows" :key="item.id" class="card res-card" @click="open(item)">
      <view class="res-idx">{{ resNo(item.id) }}</view>
      <view class="row">
        <text class="res-title">{{ item.title }}</text>
        <StatusTag class="muted-gap" :status="item.status" />
      </view>
      <template v-if="item.vote_counts">
        <view class="vote-bar">
          <view class="vote-agree" :style="{ width: share(item).agreePct + '%' }" />
          <view class="vote-disagree" :style="{ width: share(item).disagreePct + '%' }" />
          <view class="vote-abstain" :style="{ width: share(item).abstainPct + '%' }" />
        </view>
        <view class="vote-legend">
          <text>同意 {{ share(item).agree }}</text>
          <text>反对 {{ share(item).disagree }}</text>
          <text>弃权 {{ share(item).abstain }}</text>
        </view>
      </template>
      <view v-else class="vote-legend"><text>{{ modeText(item.approval_mode) }}：由指定负责人审批</text></view>
      <view class="res-foot">
        <text>{{ (item.initiator?.labels || []).join('、') || '发起人' }}<text class="mode-tag">{{ modeText(item.approval_mode) }}</text></text>
        <text v-if="item.vote_deadline">截止 {{ String(item.vote_deadline).replace('T', ' ').slice(0, 16) }}</text>
      </view>
    </view>
    </view>
    <PagerBar :total="total" :page="page" :page-size="pageSize" @page="load" @size="resize" />
  </view>
  </ThemeRoot>
</template>

<script setup>
import ThemeRoot from '@/components/ThemeRoot.vue'
import StatusTag from '@/components/StatusTag.vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import { computed, ref } from 'vue'
import PagerBar from '@/components/PagerBar.vue'
import PortalDialog from '@/components/PortalDialog.vue'
import { useAuthStore } from '@/store/auth'
import ResolutionForm from './ResolutionForm.vue'
import { api } from '@/utils/api'
import { useNumberedPaging } from '@/utils/paging'
import { voteShare } from '@/utils/voteShare'

const auth = useAuthStore()
const scope = ref('public')
const creating = ref(false)
const origin = ref(null)
const titles = { public: '决议公开', mine: '我发起的', todo: '待我表决' }
const tabs = { public: '公开决议', mine: titles.mine, todo: titles.todo }
const { items, total, page, pageSize, loading, error, load, resize } = useNumberedPaging(params => api.resolutions(scope.value, params))
const groups = computed(() => scope.value === 'public' ? [
  { label: '进行中', rows: items.value.filter(item => item.status === 'PENDING') },
  { label: '已结束', rows: items.value.filter(item => item.status !== 'PENDING') }
].filter(group => group.rows.length) : [{ label: '', rows: items.value }])

// 卡片展示用：编号由 id 派生（接口无决议编号字段）；比例同 Web 的 voteShare
const resNo = (id) => `R-${String(id).padStart(4, '0')}`
const modeText = (mode) => (mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : mode === 'DESIGNATED' ? '指定负责人' : mode)
const share = (item) => voteShare(item.vote_counts)

function selectScope(key) {
  if (key === scope.value) return
  scope.value = key
  return load()
}

function closeForm() {
  creating.value = false
  origin.value = null
}

function created() {
  closeForm()
  scope.value = 'mine'
  return load()
}

function open(item) {
  uni.navigateTo({ url: `/pages/resolutions/detail?id=${item.id}` })
}

onLoad(async (query) => {
  if (Object.hasOwn(tabs, query?.scope)) scope.value = query.scope
  if (query?.origin) {
    try {
      origin.value = await api.resolution(query.origin)
      creating.value = true
    } catch (reason) {
      uni.showToast({ title: reason.message, icon: 'none' })
    }
  }
})
onShow(() => {
  auth.fetchMe().catch(() => null)
  return load(page.value)
})
</script>
