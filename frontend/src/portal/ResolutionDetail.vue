<template>
  <div :class="mobile ? 'page activity-reader' : resolutionId ? 'case-reader' : 'page'">
    <div v-if="resolutionId" class="community-line activity-banner">
      <h2>{{ item?.title || '议题详情' }}</h2>
      <router-link :to="`/resolutions/${resolutionId}`">独立查看 ›</router-link>
    </div>
    <PageHead v-else-if="!mobile" class="activity-banner" :title="item ? item.title : '议题详情'" />
    <div v-if="loading" class="card" role="status">加载中…</div>
    <div class="card" v-else-if="item">
      <header v-if="mobile">
        <div class="community-line"><strong>业委会议题 · {{ resNo(item.id) }}</strong>
          <b v-if="expired">结果统计中</b><b v-else-if="item.status==='PENDING'">{{ item.approval_mode==='HALF_MAJORITY'?'表决中':'审批中' }}</b><StatusTag v-else :status="item.status" />
        </div>
        <h1>{{ item.title }}</h1>
        <small>发起人 <router-link v-if="item.initiator?.id" :to="'/users/'+item.initiator.id+'/profile'">{{ item.initiator.display_name }}</router-link>
          · {{ formatDateTime(item.submitted_at || item.created_at) }}</small>
        <p v-if="item.vote_deadline">{{ expired?'已截止，结果统计中':'表决截止' }} · {{ formatDateTime(item.vote_deadline) }}</p>
        <p v-if="!share.empty">已参与 {{ share.voted }} / {{ share.expected }} · {{ share.pct }}%</p>
        <p v-if="item.approval_mode==='DESIGNATED'">指定负责人审批</p>
        <router-link :to="{path:'/cyber',state:{articleTitle:item.title}}">请赛博解读 ›</router-link>
      </header>
      <template v-else>
      <div class="community-line">
        <span>业委会议题 · {{ resNo(item.id) }} {{ item.origin_id ? "· 重新发起" : "" }} · 发起人：<router-link v-if="item.initiator?.id" :to="`/users/${item.initiator.id}/profile`">{{ item.initiator.display_name }}</router-link></span>
        <router-link :to="{path:'/cyber',state:{articleTitle:item.title}}">请赛博解读 ›</router-link>
      </div>
      <p class="muted">
        状态：<StatusTag :status="item.status" /> · 审批方式：{{ textOf(APPROVAL_MODE_TEXT, item.approval_mode) }}
        <span v-if="item.created_at"> · 发起 {{ formatDateTime(item.submitted_at || item.created_at) }}</span>
        <span v-if="item.vote_deadline">· 表决截止：{{ formatDateTime(item.vote_deadline) }}</span>
      </p>
      </template>
      <section v-if="item.origin_id || item.reopened_by_id" class="related">
        <template v-if="item.origin_id">
          <strong>重新发起说明</strong>
          <p>{{ item.reissue_reason || '原决议未通过，本次重新发起并独立表决。' }}</p>
          <router-link :to="`/resolutions/${item.origin_id}`">重新发起自 {{ resNo(item.origin_id) }} · 未通过　查看原决议 ›</router-link>
        </template>
        <router-link v-if="item.reopened_by_id" :to="`/resolutions/${item.reopened_by_id}`">
          已由 {{ resNo(item.reopened_by_id) }} 重新发起 <StatusTag v-if="item.reopened_by_status" :status="item.reopened_by_status" />　查看新决议 ›
        </router-link>
      </section>
      <ActivityContent :key="item.id" title="决议正文" :text="item.content" :files="item.attachments" />
      <section v-if="item.vote_counts" class="outcome">
        <div class="community-line">
          <strong>{{ item.status==='PENDING' ? '表决进度' : '表决结果' }}</strong>
          <span v-if="!mobile && !share.empty">已参与 {{ share.voted }} / {{ share.expected }} · {{ share.pct }}%</span>
        </div>
        <VoteBreakdown :counts="item.vote_counts" :base="item.rule?.base" :required="item.rule?.required" />
        <details v-if="item.rule">
          <summary>表决规则</summary>
          <span v-if="item.rule.mode==='ACTIVE'">按有效委员席位计算。</span>
          <span v-else-if="item.rule.mode==='CONFIGURED_CAP'">按核定委员席位计算。</span>
          同意票须超过表决基数的一半。{{ item.status==='PENDING' ? '以截止时统计的基数为准。' : '' }}
        </details>
        <p v-if="item.has_voted">你已参与表决</p>
      </section>
      <div class="mt-12">
        <details v-if="item.approval_mode==='HALF_MAJORITY'" :open="!mobile">
          <summary class="roster-summary">参与人员名单<i class="roster-chevron" aria-hidden="true" /></summary>
          <ParticipantList v-if="roster.count!==null" :items="roster.rows" :count="roster.count" />
          <RosterMore :roster="roster" @more="loadParticipants" />
        </details>
        <p v-else class="muted">无表决参与人</p>
      </div>
      <div v-if="canVote" :class="mobile?'activity-dock':'row'" style="margin-top: 12px">
        <el-button type="success" @click="choose('AGREE')">同意</el-button>
        <el-button type="danger" @click="choose('DISAGREE')">反对</el-button>
        <el-button @click="choose('ABSTAIN')">弃权</el-button>
      </div>
      <div v-else-if="mobile && item.has_voted && item.status==='PENDING' && !expired" class="activity-dock">✓ 您已完成本轮表决</div>
      <div v-else-if="mobile && item.status==='PENDING' && item.can_decide && item.approval_instance_id" class="activity-dock">
        <el-button type="primary" @click="router.push({path:'/tasks',query:{id:item.approval_instance_id}})">去审批并签字</el-button>
      </div>
      <div class="row" v-if="item.approval_instance_id" style="margin-top: 12px">
        <el-button size="small" @click="showTimeline = true">审批过程</el-button>
      </div>
      <div class="row" v-if="isInitiator" style="margin-top: 12px">
        <el-button type="danger" v-if="item.status === 'PENDING' && !expired" @click="withdraw">撤回</el-button>
        <el-button v-if="item.status === 'WITHDRAWN'" type="primary" @click="openResubmit">修改后重新提交</el-button>
        <el-button v-if="item.status === 'REJECTED' && (!mobile || (auth.isChairOrVice && !item.reopened_by_id))" type="primary" @click="newResolution">{{ mobile?'重新发起决议':'新建决议' }}</el-button>
      </div>
      <p v-if="item.status === 'REJECTED'" class="muted">
        该决议已结束（{{ failReason }}），如需再次表决请新建决议。
      </p>
    </div>
    <div class="card" v-else>
      <el-empty description="决议不存在或无权查看" />
      <el-button v-if="mobile" @click="load">重试</el-button>
    </div>

    <el-drawer v-model="confirming" title="确认表决" :direction="mobile?'btt':'rtl'" :size="mobile?'auto':'min(94vw,450px)'" :close-on-click-modal="!sending" :close-on-press-escape="!sending" :show-close="!sending">
      <h3>{{ item?.title }}</h3><p>你的选择为「{{ choices[choice] }}」，提交后不可修改。</p>
      <el-button @click="confirming=false" :disabled="sending">返回修改</el-button>
      <el-button type="primary" :loading="sending" :disabled="!canVote" @click="vote">{{ expired?'已截止':'确认提交' }}</el-button>
    </el-drawer>
    <el-drawer v-model="showTimeline" title="审批过程" :direction="mobile?'btt':'rtl'" :size="mobile?'80%':'min(94vw,640px)'" destroy-on-close>
      <ApprovalTimeline v-if="item?.approval_instance_id" :instance-id="item.approval_instance_id" />
    </el-drawer>

    <el-dialog :fullscreen="mobile" class="activity-editor" v-model="showResubmit" title="重新提交决议" width="min(94vw,560px)">
      <el-input v-if="item?.origin_id" v-model="form.reissue_reason" type="textarea" maxlength="2000" placeholder="重新发起说明（选填）" />
      <el-input v-model="form.title" placeholder="标题" maxlength="200" />
      <el-input v-model="form.content" type="textarea" :rows="5" placeholder="内容" style="margin-top: 10px" />
      <el-select v-model="form.approval_flow_id" placeholder="审批流程" style="margin-top: 10px; width: 100%">
        <el-option v-for="f in flows" :key="f.id" :label="`${f.name}（${f.mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : '指定负责人'}）`" :value="f.id" />
      </el-select>
      <label v-if="mobile && needDeadline">表决截止时间<input type="datetime-local" v-model="form.vote_deadline" /></label>
      <el-date-picker
        v-else-if="needDeadline"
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
import { inject, onBeforeUnmount } from 'vue'
import './parts/mobileActivity.css'
import PageHead from '@/shared/PageHead.vue'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { approvalApi, resolutionApi } from '@/shared/api'
import StatusTag from './StatusTag.vue'
import ApprovalTimeline from './ApprovalTimeline.vue'
import VoteBreakdown from './parts/VoteBreakdown.vue'
import ActivityContent from './parts/ActivityContent.vue'
import ParticipantList from './parts/ParticipantList.vue'
import RosterMore from './parts/RosterMore.vue'
import { createRoster, newRoster } from '../../../shared/participant-roster.mjs'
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
const router = useRouter()
const auth = useAuthStore()
const item = ref(null)
const mobile = inject('mobileParticipation',ref(false))
const now = ref(Date.now())
const expired = computed(() => mobile.value && item.value?.status==='PENDING' &&
  item.value.approval_mode==='HALF_MAJORITY' && (item.value.deadline_passed || !(Date.parse(item.value.vote_deadline)>now.value)))
const canVote = computed(() => item.value?.approval_mode==='HALF_MAJORITY' && item.value.status==='PENDING' &&
  auth.isCommittee && !item.value.has_voted && !item.value.deadline_passed && !expired.value &&
  (mobile.value ? item.value.can_vote===true : item.value.can_vote!==false))
let clock, disposed = false
onBeforeUnmount(() => { disposed = true; clearInterval(clock) })
const roster = reactive(newRoster())
const { load: loadParticipants, reset: resetParticipants } = createRoster(roster, params =>
  resolutionApi.participants(id.value, params))
const flows = ref([])
const showResubmit = ref(false)
const showTimeline = ref(false)
const form = reactive({ title: '', content: '', approval_flow_id: null, vote_deadline: null })

const isInitiator = computed(() => !!item.value?.initiator?.id && auth.me?.profile?.id === item.value.initiator?.id)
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
    if (disposed || id.value !== current) return
    item.value = data
    now.value = Date.now()
    clearInterval(clock)
    if (mobile.value && item.value.status==='PENDING' && item.value.approval_mode==='HALF_MAJORITY' && !expired.value) clock = setInterval(() => {
      now.value = Date.now()
      if (expired.value) clearInterval(clock)
    },1000)
  } catch (e) {
    ElMessage.error(errorText(e))
    return
  } finally {
    loading.value = false
  }
  resetParticipants()
  if (item.value.approval_mode === 'HALF_MAJORITY') await loadParticipants()
}

async function vote() {
  now.value = Date.now()
  if (sending.value || !confirming.value || !canVote.value) return
  sending.value = true
  const target = id.value
  try {
    await resolutionApi.vote(target, choice.value, mobile.value ? item.value.revision : undefined)
    if (disposed || target!==id.value) return
    if (mobile.value) Object.assign(item.value,{can_vote:false,has_voted:true})
    refreshInbox()
    confirming.value = false
    ElMessage.success('已提交意见')
    emit('changed')
    load()
  } catch (e) {
    if (disposed || target!==id.value) return
    if (mobile.value && ['STALE_REVISION','ALREADY_VOTED','ALREADY_DECIDED','VOTE_CLOSED','FORBIDDEN'].includes(e.code)) {
      confirming.value = false
      item.value.can_vote = false
      await load()
      refreshInbox()
    }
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
  Object.assign(form, { title: item.value.title, content: item.value.content, reissue_reason:item.value.reissue_reason || "", approval_flow_id: null, vote_deadline: null })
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
  if (item.value.origin_id) body.reissue_reason = form.reissue_reason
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
  resetParticipants()
  item.value = null
  loading.value = true
  confirming.value = showTimeline.value = showResubmit.value = false
  load()
})
onMounted(async () => {
  if (!props.resolutionId) await auth.fetchMe().catch(() => null)
  load()
})
</script>

<style scoped>
.related{display:grid;gap:8px;background:var(--tint);padding:16px;border-radius:var(--radius-md);margin:14px 0}
.related p{margin:0;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.75}
.related a{color:var(--accent-text,var(--accent));padding:6px 0}
.outcome{border-block:1px solid var(--line);padding:16px 0}
summary{cursor:pointer;font-weight:650;padding:12px 0}
</style>
