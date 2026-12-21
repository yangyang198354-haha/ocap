<template>
  <div :class="resolutionId ? 'case-reader' : 'page'">
    <div v-if="resolutionId" class="community-line">
      <h2>{{ item?.title || '决议详情' }}</h2>
      <router-link :to="`/resolutions/${resolutionId}`">独立查看 ›</router-link>
    </div>
    <PageHead v-else :title="item ? item.title : '决议详情'" />
    <div v-if="loading" class="card" role="status">加载中…</div>
    <div class="card" v-else-if="item">
      <div class="community-line">
        <span>{{ resNo(item.id) }} · <router-link v-if="item.initiator?.id" :to="`/users/${item.initiator.id}/profile`">{{ item.initiator.display_name }}</router-link></span>
        <router-link :to="{path:'/cyber',state:{articleTitle:item.title}}">请赛博解读 ›</router-link>
      </div>
      <p class="muted">
        状态：<StatusTag :status="item.status" /> · 审批方式：{{ textOf(APPROVAL_MODE_TEXT, item.approval_mode) }}
        <span v-if="item.vote_deadline">· 表决截止：{{ formatDateTime(item.vote_deadline) }}</span>
      </p>
      <p style="white-space: pre-wrap">{{ item.content }}</p>
      <div class="row" v-if="item.attachments?.length">
        <el-link v-for="a in item.attachments" :key="a.id" @click="preview(a)">
          {{ a.name }}
        </el-link>
      </div>
      <div v-if="item.vote_counts && !share.empty" class="community-stack">
        <strong>已参与 {{ share.voted }} / {{ share.expected }} · {{ share.pct }}%</strong>
        <div class="community-meter"><i :style="{width:share.agreePct+'%'}" /><i :style="{width:share.disagreePct+'%',background:'var(--danger)'}" /><i :style="{width:share.abstainPct+'%',background:'var(--muted)'}" /></div>
      </div>
      <p v-if="item.has_voted">你已参与表决</p>
      <div v-if="item.vote_counts" class="row" style="margin-top: 12px">
        <el-tag>同意 {{ item.vote_counts.agree }}</el-tag>
        <el-tag type="danger">反对 {{ item.vote_counts.disagree }}</el-tag>
        <el-tag type="info">弃权 {{ item.vote_counts.abstain }}</el-tag>
      </div>
      <div v-if="item.participation" class="participation-line mt-12">
        发起人：<router-link v-if="item.initiator?.id" :to="`/users/${item.initiator.id}/profile`">{{ item.initiator?.display_name }}</router-link><template v-else>{{ item.initiator?.display_name }}</template> · 已参与 {{ item.participation.voted }} / {{ item.participation.expected }}
      </div>
      <div class="mt-12">
        <ParticipantList :items="participants" :mode="item.approval_mode" />
      </div>
      <div class="row" v-if="item.approval_mode === 'HALF_MAJORITY' && item.status === 'PENDING' && auth.isCommittee && item.can_vote !== false && !item.has_voted && !item.deadline_passed" style="margin-top: 12px">
        <el-button type="success" @click="choose('AGREE')">同意</el-button>
        <el-button type="danger" @click="choose('DISAGREE')">反对</el-button>
        <el-button @click="choose('ABSTAIN')">弃权</el-button>
      </div>
      <div class="row" v-if="item.approval_instance_id" style="margin-top: 12px">
        <el-button size="small" @click="showTimeline = true">审批过程</el-button>
      </div>
      <div class="row" v-if="isInitiator" style="margin-top: 12px">
        <el-button type="danger" v-if="item.status === 'PENDING'" @click="withdraw">撤回</el-button>
        <el-button v-if="item.status === 'WITHDRAWN'" type="primary" @click="openResubmit">修改后重新提交</el-button>
        <el-button v-if="item.status === 'REJECTED'" type="primary" @click="newResolution">新建决议</el-button>
      </div>
      <p v-if="item.status === 'REJECTED'" class="muted">
        该决议已结束（{{ failReason }}），如需再次表决请新建决议。
      </p>
      <p v-if="item.origin_id" class="muted">
        重新发起自 <router-link :to="`/resolutions/${item.origin_id}`">{{ resNo(item.origin_id) }}</router-link>
      </p>
      <p v-if="item.reopened_by_id" class="muted">
        已由 <router-link :to="`/resolutions/${item.reopened_by_id}`">{{ resNo(item.reopened_by_id) }}</router-link> 重新发起
      </p>
    </div>
    <div class="card" v-else>
      <el-empty description="决议不存在或无权查看" />
    </div>

    <el-drawer v-model="showFile" :title="fileName" size="min(94vw,760px)" destroy-on-close @closed="release">
      <a :href="fileUrl" :download="fileName">下载附件</a>
      <img v-if="mime.startsWith('image/')" :src="fileUrl" :alt="fileName" style="width:100%" />
      <iframe v-else-if="mime==='application/pdf'" :src="fileUrl" title="附件预览" style="width:100%;height:75vh;border:0" />
      <p v-else>此文件请下载后查看。</p>
    </el-drawer>
    <el-drawer v-model="confirming" title="确认表决" size="min(94vw,450px)">
      <h3>{{ item?.title }}</h3><p>你的选择为「{{ choices[choice] }}」，提交后不可修改。</p>
      <el-button @click="confirming=false" :disabled="sending">返回修改</el-button>
      <el-button type="primary" :loading="sending" @click="vote">确认提交</el-button>
    </el-drawer>
    <el-drawer v-model="showTimeline" title="审批过程" size="min(94vw,640px)" destroy-on-close>
      <ApprovalTimeline v-if="item?.approval_instance_id" :instance-id="item.approval_instance_id" />
    </el-drawer>

    <el-dialog v-model="showResubmit" title="重新提交决议" width="min(94vw,560px)">
      <el-input v-model="form.title" placeholder="标题" maxlength="200" />
      <el-input v-model="form.content" type="textarea" :rows="5" placeholder="内容" style="margin-top: 10px" />
      <el-select v-model="form.approval_flow_id" placeholder="审批流程" style="margin-top: 10px; width: 100%">
        <el-option v-for="f in flows" :key="f.id" :label="`${f.name}（${f.mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : '指定负责人'}）`" :value="f.id" />
      </el-select>
      <el-date-picker
        v-if="needDeadline"
        v-model="form.vote_deadline"
        type="datetime"
        placeholder="表决截止时间（半数以上参与者同意必填）"
        style="margin-top: 10px; width: 100%"
      />
      <template #footer>
        <el-button @click="showResubmit = false">取消</el-button>
        <el-button type="primary" @click="resubmit">提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { inject } from 'vue'
import PageHead from '@/shared/PageHead.vue'
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { attachmentApi, approvalApi, resolutionApi } from '@/shared/api'
import StatusTag from './StatusTag.vue'
import ApprovalTimeline from './ApprovalTimeline.vue'
import ParticipantList from './parts/ParticipantList.vue'
import { participationShare } from '@/shared/voteShare'
import { useAuthStore } from '@/stores/auth'
import { errorText, formatDateTime } from '@/shared/format'
import { APPROVAL_MODE_TEXT, textOf } from '@/shared/labels'
import { confirmDanger } from '@/shared/confirm'

const refreshInbox = inject('refreshInbox', () => {})
const route = useRoute()
const props = defineProps({ resolutionId: Number })
const emit = defineEmits(['changed'])
const id = computed(() => props.resolutionId || route.params.id)
const loading = ref(true)
const share = computed(() => participationShare(item.value))
const confirming = ref(false)
const sending = ref(false)
const choice = ref('')
const choices = {AGREE:'同意', DISAGREE:'反对', ABSTAIN:'弃权'}
function choose(value) {
  choice.value = value
  confirming.value = true
}
const showFile = ref(false)
const fileUrl = ref('')
const fileName = ref('')
const mime = ref('')
let fileRequest = 0
function release() {
  fileRequest++
  if (fileUrl.value) URL.revokeObjectURL(fileUrl.value)
  fileUrl.value = ''
}
onUnmounted(release)
async function preview(a) {
  release()
  const request = fileRequest
  try {
    const blob = await attachmentApi.download(a.id)
    if (request !== fileRequest) return
    fileName.value = a.name
    mime.value = ['image/jpeg','image/png','application/pdf'].includes(blob.type) ? blob.type : 'application/octet-stream'
    fileUrl.value = URL.createObjectURL(new Blob([blob], {type:mime.value}))
    showFile.value = true
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}
const router = useRouter()
const auth = useAuthStore()
const item = ref(null)
const participants = ref([])
const flows = ref([])
const showResubmit = ref(false)
const showTimeline = ref(false)
const form = reactive({ title: '', content: '', approval_flow_id: null, vote_deadline: null })

const isInitiator = computed(() => item.value && auth.me?.profile?.id === item.value.initiator?.id)
const needDeadline = computed(() => flows.value.find((f) => f.id === form.approval_flow_id)?.mode === 'HALF_MAJORITY')
// REQ-FUNC-275：失败原因区分“表决未过半 / 审批人拒绝”
const failReason = computed(() => (item.value?.approval_mode === 'HALF_MAJORITY' ? '表决未过半' : '审批人拒绝'))
const resNo = (id) => `R-${String(id).padStart(4, '0')}`

// REQ-FUNC-271：失败的决议只能新建，原单只读留痕
function newResolution() {
  router.push({ path: '/resolutions/mine', query: { origin: item.value.id } })
}

async function load() {
  try {
    const current = id.value
    const data = await resolutionApi.detail(current, { discovery: 1 })
    if (id.value !== current) return
    item.value = data
  } catch (e) {
    ElMessage.error(errorText(e))
    return
  } finally {
    loading.value = false
  }
  await loadParticipants()
}

// 参与人列表（MOD-149）：失败不影响详情显示，按"暂无人参与"降级
async function loadParticipants() {
  participants.value = []
  if (item.value?.approval_mode !== 'HALF_MAJORITY') return
  try {
    const current = id.value
    const data = await resolutionApi.participants(current)
    if (id.value === current) participants.value = data?.results || []
  } catch (e) {
    participants.value = []
  }
}

async function vote() {
  if (sending.value || !confirming.value) return
  sending.value = true
  try {
    await resolutionApi.vote(id.value, choice.value)
    refreshInbox()
    confirming.value = false
    ElMessage.success('已提交意见')
    emit('changed')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally {
    sending.value = false
  }
}

async function withdraw() {
  if (!(await confirmDanger('withdrawResolution'))) return
  try {
    await resolutionApi.withdraw(id.value)
    ElMessage.success('已撤回')
    emit('changed')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function openResubmit() {
  Object.assign(form, { title: item.value.title, content: item.value.content, approval_flow_id: null, vote_deadline: null })
  try {
    const data = await approvalApi.flows('RESOLUTION')
    flows.value = data.results || data || []
  } catch (e) {
    flows.value = []
  }
  showResubmit.value = true
}

async function resubmit() {
  const body = { title: form.title, content: form.content, approval_flow_id: form.approval_flow_id }
  if (needDeadline.value) body.vote_deadline = form.vote_deadline ? new Date(form.vote_deadline).toISOString() : null
  try {
    await resolutionApi.resubmit(id.value, body)
    showResubmit.value = false
    ElMessage.success('已重新提交')
    emit('changed')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

watch(id, () => {
  item.value = null
  loading.value = true
  confirming.value = showTimeline.value = showFile.value = showResubmit.value = false
  load()
})
onMounted(async () => {
  if (!props.resolutionId) await auth.fetchMe().catch(() => null)
  load()
})
</script>
