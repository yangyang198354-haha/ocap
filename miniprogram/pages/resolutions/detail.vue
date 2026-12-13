<template>
  <ThemeRoot>
  <view>
    <view class="card" v-if="item">
      <view class="title">{{ item.title }}</view>
      <view class="muted">
        <StatusTag :status="item.status" /> · {{ item.approval_mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : '指定负责人' }}
        <text v-if="item.vote_deadline"> · 表决截止：{{ formatDateTime(item.vote_deadline) }}</text>
      </view>
      <view style="margin-top: 16rpx; white-space: pre-wrap">{{ item.content }}</view>
      <button v-for="file in item.attachments || []" :key="file.id" class="btn btn--compact btn--secondary mt-16" @click="openAttachment(file)">{{ file.name }}</button>
      <view v-if="item.vote_counts" class="row mt-16">
        <text>同意 {{ item.vote_counts.agree }}</text><text>反对 {{ item.vote_counts.disagree }}</text><text>弃权 {{ item.vote_counts.abstain }}</text>
      </view>
      <view v-if="item.participation" class="muted mt-16">发起人：{{ item.initiator?.display_name || '—' }} · 已参与 {{ item.participation.voted }} / {{ item.participation.expected }}</view>
      <view v-if="item.approval_mode === 'HALF_MAJORITY'" class="mt-16">
        <view class="title">表决参与人</view>
        <view v-if="!participants.length" class="muted">暂无人参与</view>
        <view v-for="person in participants" :key="person.id || person.user?.id" class="muted">{{ person.display_name || person.nickname || person.user?.nickname }} {{ formatDateTime(person.voted_at) }}</view>
      </view>
      <button v-if="item.approval_instance_id" class="btn mt-16" @click="openApproval">审批过程</button>
      <view v-if="item.status === 'PENDING' && item.approval_mode === 'HALF_MAJORITY' && auth.isCommittee" class="row" style="margin-top: 24rpx">
        <button size="mini" @click="vote('AGREE')">同意</button>
        <button size="mini" @click="vote('DISAGREE')">反对</button>
        <button size="mini" @click="vote('ABSTAIN')">弃权</button>
      </view>
      <view v-if="isInitiator" class="row mt-16">
        <button v-if="item.status === 'PENDING'" class="btn btn--compact btn--danger" @click="withdraw">撤回</button>
        <button v-if="item.status === 'WITHDRAWN'" class="btn btn--compact" @click="editing = true">修改后重新提交</button>
        <button v-if="item.status === 'REJECTED'" class="btn btn--compact" @click="reissue">新建决议</button>
      </view>
    </view>
    <PortalDialog v-if="editing && isInitiator" open label="重新提交决议" @close="editing = false">
      <ResolutionForm :withdrawn="item" @cancel="editing = false" @saved="resubmitted" />
    </PortalDialog>
    <view class="card" v-if="!item">
      <view class="muted">决议不存在或无权查看</view>
    </view>
    <ApprovalDialog :target="approval" @close="approval = null" />
  </view>
  </ThemeRoot>
</template>

<script setup>
import ThemeRoot from '@/components/ThemeRoot.vue'
import StatusTag from '@/components/StatusTag.vue'
import PortalDialog from '@/components/PortalDialog.vue'
import ApprovalDialog from '@/components/ApprovalDialog.vue'
import { computed, ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import { api } from '@/utils/api'
import { apiUrl, getToken } from '@/utils/http'
import { useAuthStore } from '@/store/auth'
import { formatDateTime } from '@/utils/labels'
import ResolutionForm from './ResolutionForm.vue'

const auth = useAuthStore()
const item = ref(null)
const id = ref('')
const editing = ref(false)
const approval = ref(null)
const participants = ref([])
const isInitiator = computed(() => Boolean(item.value?.initiator?.id && item.value.initiator.id === auth.me?.profile?.id))
function openApproval() { approval.value = { id: item.value.approval_instance_id } }

async function load() {
  try {
    item.value = await api.resolution(id.value)
    if (item.value.approval_mode === 'HALF_MAJORITY') {
      const data = await api.resolutionParticipants(id.value).catch(() => [])
      participants.value = data.results || data
    }
  } catch (e) {
    uni.showToast({ title: e.message, icon: 'none' })
  }
}

function openAttachment(file) {
  uni.downloadFile({
    url: apiUrl(`/attachments/${file.id}/download`),
    header: { Authorization: `Bearer ${getToken()}` },
    success: ({ statusCode, tempFilePath }) => {
      if (statusCode !== 200) return uni.showToast({ title: '附件下载失败', icon: 'none' })
      if (/\.(jpe?g|png)$/i.test(file.name)) uni.previewImage({ urls: [tempFilePath] })
      else uni.openDocument({ filePath: tempFilePath, showMenu: true })
    },
    fail: () => uni.showToast({ title: '附件下载失败', icon: 'none' })
  })
}

function withdraw() {
  uni.showModal({
    title: '撤回决议',
    content: '确认撤回这条决议？',
    confirmText: '确认撤回',
    success: async ({ confirm }) => {
      if (!confirm) return
      try {
        await api.withdrawResolution(id.value)
        await load()
      } catch (error) {
        uni.showToast({ title: error.message, icon: 'none' })
      }
    }
  })
}

function reissue() {
  uni.navigateTo({ url: `/pages/resolutions/index?origin=${id.value}` })
}

function resubmitted() {
  editing.value = false
  return load()
}

async function vote(choice) {
  try {
    await api.vote(id.value, choice)
    uni.showToast({ title: '已提交', icon: 'none' })
    load()
  } catch (e) {
    uni.showToast({ title: e.message, icon: 'none' })
  }
}

onLoad((query) => {
  id.value = query.id
  auth.fetchMe().catch(() => null)
  load()
})
</script>
