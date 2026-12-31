<template>
  <div class="page">
    <MobileResolutions v-if="mobile" ref="phoneList" :scope="scope" @create="startNew" />
    <template v-else>
    <PageHead :title="PORTAL_TITLES.resolutions" description="业委会议题及平台审批、表决结果">
      <el-button v-if="auth.isChairOrVice" type="primary" @click="startNew">发起决议</el-button>
    </PageHead>
    <form class="community-line" @submit.prevent="search">
      <div><strong class="section-title">{{ sectionTitle }}</strong> · {{ total }}</div>
      <div class="row">
        <el-input style="width:min(58vw,300px)" v-model="query" clearable maxlength="80" placeholder="搜索议题标题、正文" @clear="search" />
        <el-button native-type="submit">搜索</el-button>
      </div>
    </form>
    <div :class="{ 'case-split': wide && items.length }">
      <div class="case-list">

    <div v-if="!items.length" class="card">
      <p v-if="loading" class="muted" role="status">正在加载议事记录</p>
      <el-empty v-else description="暂无议事记录" />
    </div>
    <template v-else>
      <section v-for="group in displayGroups" :key="group.key" class="res-section">
        <h2 v-if="group.title" class="res-section-title">{{ group.title }}（{{ group.items.length }}）</h2>
        <div class="res-grid">
      <article v-for="item in group.items" :key="item.id" class="card res-card" :class="{picked:wide && selected===item.id}" :data-status="item.status">
        <div class="res-top">
          <div>
            <div class="res-idx mono">{{ resNo(item.id) }}</div>
            <button v-if="wide" class="res-title" :aria-pressed="selected===item.id" @click="picked=item.id">{{ item.title }}</button>
            <router-link class="res-title" v-else :to="`/resolutions/${item.id}`">{{ item.title }}</router-link>
          </div>
          <div class="res-state">
            <span v-if="item.status === 'PENDING'" class="res-progress-tag">进行中</span>
            <template v-else-if="item.status === 'APPROVED' || item.status === 'REJECTED'">
              <span class="res-ended-tag">已结束</span>
              <StatusTag :status="item.status" />
            </template>
            <StatusTag v-else :status="item.status" />
          </div>
        </div>
        <template v-if="item.vote_counts">
          <div v-if="part(item).empty" class="vote-legend"><span>暂无表决人</span></div>
          <template v-else>
            <div class="vote-bar" role="img" :aria-label="`已参与 ${part(item).voted} / ${part(item).expected}，同意 ${part(item).agree}，反对 ${part(item).disagree}，弃权 ${part(item).abstain}`">
              <i class="vote-agree" :style="{ width: part(item).agreePct + '%' }" />
              <i class="vote-disagree" :style="{ width: part(item).disagreePct + '%' }" />
              <i class="vote-abstain" :style="{ width: part(item).abstainPct + '%' }" />
            </div>
            <div class="vote-legend">
              <span class="res-participation">已参与 <b class="mono">{{ part(item).voted }} / {{ part(item).expected }} · {{ part(item).pct }}%</b></span>
              <span>同意 <b class="mono">{{ part(item).agree }}</b></span>
              <span>反对 <b class="mono">{{ part(item).disagree }}</b></span>
              <span>弃权 <b class="mono">{{ part(item).abstain }}</b></span>
            </div>
          </template>
        </template>
        <div v-else class="vote-legend"><span>{{ modeText(item.approval_mode) }}：由指定负责人审批</span></div>
        <div v-if="!wide && item.initiator" class="res-foot">
          <span class="res-initiator">
            发起人：<router-link v-if="item.initiator?.id" :to="`/users/${item.initiator.id}/profile`">{{ item.initiator?.display_name || '—' }}</router-link><template v-else>{{ item.initiator?.display_name || '—' }}</template><template v-if="(item.initiator?.labels || []).length"> · {{ item.initiator.labels.join('、') }}</template>
            <span class="mode-tag">{{ modeText(item.approval_mode) }}</span>
          </span>
          <span class="mono">{{ item.vote_deadline ? `截止 ${datetime(item.vote_deadline)}` : '无截止时间' }}</span>
        </div>
      </article>
        </div>
      </section>
    </template>
      </div>
      <ResolutionDetail v-if="wide && selected" :key="selected" :resolution-id="selected" @changed="load" />
    </div>
    <PagerBar panel :total="total" :page="page" :page-size="pageSize"
              @change="gotoPage" @update:page-size="changePageSize" />

    </template>
    <el-dialog class="activity-editor" :fullscreen="mobile" @closed="preview=false" :close-on-click-modal="!mobile" :show-close="!creating" :close-on-press-escape="!creating" v-model="showCreate" title="发起决议" width="min(94vw,560px)">
      <ActivityPreview v-if="mobile && preview" :form="form" :files="files" :audience="audience" :deadline="deadline" :reason="reason" />
      <template v-else>
      <p v-if="limits && limits.vote_min_window_minutes" class="muted">半数以上参与者同意决议：表决窗口不少于 {{ limits.vote_min_window_minutes }} 分钟</p>
      <p v-if="originId" class="muted">重新发起自 {{ resNo(originId) }}（原决议已结束，本决议独立审批）</p>
      <el-input v-if="originId" v-model="reason" type="textarea" :rows="3" maxlength="2000" show-word-limit
        placeholder="重新发起说明（选填），请说明原决议未通过后做了哪些调整" style="margin-bottom:10px" />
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
      <ActivityUpload v-model="files" v-model:busy="uploading" purpose="RESOLUTION" />
      </template>
      <template #footer>
        <div class="form-actions-sticky">
          <el-button :disabled="creating || uploading" @click="mobile && preview ? preview=false : showCreate=false">{{ mobile && preview ? '返回修改':'取消' }}</el-button>
        <el-button type="primary" :disabled="uploading" :loading="creating" @click="mobile ? proceed() : create()">{{ mobile ? (preview?'提交决议':'预览'):'提交' }}</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import ActivityPreview from './parts/ActivityPreview.vue'
import { ElMessageBox } from 'element-plus'
import MobileResolutions from './parts/MobileResolutions.vue'
import { inject } from 'vue'
import ActivityUpload from './parts/ActivityUpload.vue'
import ResolutionDetail from './ResolutionDetail.vue'
import { useIsWide } from '@/layout/useBreakpoint'
import PageHead from '@/shared/PageHead.vue'
import { PORTAL_TITLES } from '@/layout/menus'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { approvalApi, meApi, resolutionApi } from '@/shared/api'
import StatusTag from './StatusTag.vue'
import PagerBar from '@/shared/PagerBar.vue'
import { useAuthStore } from '@/stores/auth'
import { datetime, errorText } from '@/shared/format'
import { usePaging } from '@/shared/usePaging'
import { participationShare } from '@/shared/voteShare'

// 分区由路由 props 决定（MOD-124 / IFC-324）：public 公开决议 / mine 我发起的 / todo 待我表决
const props = defineProps({ section: { type: String, default: 'public' } })
const SECTION_TITLES = { public: '议事记录', mine: '我发起的', todo: '待我表决' }
const route = useRoute()
const auth = useAuthStore()
const mobile = inject('mobileParticipation', ref(false))
const phoneList = ref(null)
const creating = ref(false)
watch(mobile, active => { if (!active) load() })
const scope = computed(() => (SECTION_TITLES[props.section] ? props.section : 'public'))
const sectionTitle = computed(() => SECTION_TITLES[scope.value])
const wide = useIsWide('(min-width: 1100px)')
const query = ref('')
const keyword = ref('')
const picked = ref(null)
const filters = computed(() => keyword.value
  ? { scope:scope.value, discovery:1, source:'COMMITTEE', q:keyword.value }
  : { scope:scope.value })
const selected = computed(() => items.value.find(item => item.id===picked.value)?.id ?? displayGroups.value[0]?.items[0]?.id)
function search() {
  keyword.value = query.value.trim()
  picked.value = null
  clear()
  load()
}
const { items, total, page, pageSize, loading, reload, goto, setPageSize, clear } = usePaging({
  fetch: ({ scope: s, ...params }) => resolutionApi.list(s, params), filters, paginateArrays: true
})
const limits = ref(null)
const flows = ref([])
const showCreate = ref(false)
const originId = ref(null)
const files = ref([])
const uploading = ref(false)
const form = reactive({ title: '', content: '', approval_flow_id: null, vote_deadline: null })
const reason = ref('')
const needDeadline = computed(() => flows.value.find((f) => f.id === form.approval_flow_id)?.mode === 'HALF_MAJORITY')

// 卡片展示用：编号由 id 派生（接口无决议编号字段）；比例见 shared/voteShare
const resNo = (id) => `R-${String(id).padStart(4, '0')}`
const modeText = (mode) => (mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : mode === 'DESIGNATED' ? '指定负责人' : mode)
const part = (item) => participationShare(item)

// REQ-FUNC-278 / REQ-FUNC-280：公开决议按进行中/已结束分区；其余分区保持单列表
const displayGroups = computed(() => {
  if (scope.value !== 'public') return [{ key: 'all', title: '', items: items.value }]
  return [
    { key: 'active', title: '进行中', items: items.value.filter((item) => item.status === 'PENDING') },
    { key: 'ended', title: '已结束', items: items.value.filter((item) => item.status !== 'PENDING') }
  ].filter((group) => group.items.length)
})

async function load() {
  try {
    await reload()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function changePageSize(size) {
  try {
    await setPageSize(size)
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function gotoPage(n) {
  if (n < 1 || n > Math.max(1, Math.ceil(total.value / pageSize.value)) || n === page.value) return
  try {
    await goto(n)
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

function startNew() {
  originId.value = null
  reason.value = ''
  files.value = []
  Object.assign(form,{title:'',content:'',approval_flow_id:null,vote_deadline:null})
  showCreate.value = true
}

const audience = computed(() => flows.value.find(f=>f.id===form.approval_flow_id)?.name)
const deadline = computed(() => needDeadline.value ? form.vote_deadline : null)
const preview = ref(false)
async function proceed() {
  if (creating.value || uploading.value || !auth.isChairOrVice) return
  if (!form.title.trim()) return ElMessage.warning('请填写标题')
  if (!form.content.trim()) return ElMessage.warning('请填写决议内容')
  if (!audience.value) return ElMessage.warning('请选择审批流程')
  if (needDeadline.value && !(Date.parse(deadline.value)>Date.now()+(limits.value?.vote_min_window_minutes || 0)*60000)) {
    return ElMessage.warning('请选择符合时间要求的截止时间')
  }
  if (!preview.value) {
    preview.value = true
    document.querySelector('.activity-editor')?.scrollTo?.(0,0)
    return
  }
  if (await ElMessageBox.confirm(form.title+' · '+audience.value,'确认提交决议',{confirmButtonText:'确认提交决议',cancelButtonText:'返回'}).catch(()=>false)) await create()
}

async function create() {
  if (uploading.value || creating.value) return
  creating.value = true
  try {
    const body = { title: form.title, content: form.content, approval_flow_id: form.approval_flow_id,
      attachment_ids: files.value.map(f=>f.id),
      ...(originId.value ? {reissue_reason: reason.value.trim()} : {}),
      origin_id: originId.value || undefined }
    if (needDeadline.value) body.vote_deadline = form.vote_deadline ? new Date(form.vote_deadline).toISOString() : null
    await resolutionApi.create(body)
    files.value = []
    reason.value = ''
    originId.value = null
    showCreate.value = false
    ElMessage.success('已提交审批')
    if (mobile.value) phoneList.value?.refresh()
    else load()
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally { creating.value = false }
}

// 从失败议题详情跳转而来：带 origin 参数预填并直接打开发起框（REQ-FUNC-271/273）
async function prefillFromOrigin() {
  const id = Number(route.query.origin)
  if (!id || (mobile.value && !auth.isChairOrVice)) return
  try {
    const origin = await resolutionApi.detail(id)
    if (Number(route.query.origin) !== id) return
    if (mobile.value && (origin.status!=='REJECTED' || origin.reopened_by_id || origin.initiator?.id!==auth.me?.profile?.id)) return
    reason.value = ''
    files.value = []
    form.approval_flow_id = form.vote_deadline = null
    form.title = origin.title
    form.content = origin.content
    originId.value = id
    showCreate.value = true
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

// 兄弟路由复用同一实例，分区变化时重新加载
watch(() => route.query.origin, prefillFromOrigin)
watch(scope, () => {
  if (mobile.value) return
  query.value = keyword.value = ''
  picked.value = null
  clear()
  load()
})

onMounted(async () => {
  await auth.fetchMe().catch(() => null)
  if (!mobile.value) load()
  prefillFromOrigin()
  try {
    limits.value = await meApi.limits()
  } catch (e) {
    limits.value = null
  }
  try {
    const data = await approvalApi.flows('RESOLUTION')
    flows.value = data.results || data || []
  } catch (e) {
    flows.value = []
  }
})
</script>

<style scoped>
.res-section-title { margin: 4px 2px 10px; font-size: var(--text-section-title); line-height: var(--leading-section-title); font-weight: var(--weight-card-title); color: var(--muted); }
.res-section + .res-section { margin-top: 8px; }
</style>
