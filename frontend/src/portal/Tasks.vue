<template>
  <MobileTasks v-if="mobile" />
  <div v-else class="page business-page">
    <WorkNav />
    <div class="task-heading">
      <BusinessArt name="desk-approval" />
      <PageHead title="审批待办" description="查看待处理事项、审批进度与已处理记录" />
    </div>
    <section class="card business-panel business-summary business-enter task-toolbar">
      <el-tabs v-model="view" @tab-change="resetAndLoad">
        <el-tab-pane label="待办" name="todo" />
        <el-tab-pane label="已处理" name="handled" />
      </el-tabs>
      <el-select v-model="scope" placeholder="全部类型" clearable style="width: 180px" @change="resetAndLoad">
        <el-option label="决议" value="RESOLUTION" />
        <el-option label="报销/备用金" value="EXPENSE" />
        <el-option label="收入表" value="INCOME" />
      </el-select>
    </section>
    <div class="approval-layout" :class="{split:wide && active}">
    <section class="card business-panel" aria-label="事项列表">
      <template v-if="wide && tasks.length">
        <button v-for="entry in tasks" :key="entry.instance_id" class="choice"
                :aria-pressed="entry === active" @click="selectedId=entry.instance_id">
          <small>{{ entry.category || textOf(FLOW_SCOPE_TEXT,entry.scope) }} · {{ formatDateTime(entry.submitted_at) }}</small>
          <strong>{{ entry.title || entry.subject_title }}</strong>
          <span class="community-line">{{ entry.submitter?.display_name || entry.submitter_label }}
            <b v-if="entry.amount!=null">¥{{ entry.amount }}</b>
          </span>
        </button>
      </template>
      <template v-else>
      <h2 class="title title-flat">事项列表</h2>
      <el-empty v-if="!tasks.length" :description="view === 'handled' ? '暂无已处理记录' : '暂无待办'" />
      <div v-for="task in narrowTasks" :key="task.instance_id" class="list-item business-record task-record">
        <div class="row" style="justify-content: space-between">
          <div>
            <strong>{{ task.title || task.subject_title || textOf(FLOW_SCOPE_TEXT, task.scope) }}</strong>
            <span class="muted" style="margin-left: 8px">{{ textOf(FLOW_SCOPE_TEXT, task.scope) }} · {{ formatDateTime(task.submitted_at) }}</span>
            <div class="person-row">
              <AuthImage :src="task.submitter?.avatar_url" :alt="task.submitter_label" :size="24" />
              <span class="muted">提交人：{{ task.submitter?.display_name || task.submitter_label }}</span>
            </div>
            <div v-if="task.step_order && (view === 'todo' || task.status === 'PENDING')" class="muted">当前第 {{ task.step_order }} 步 · {{ task.step_name }}（{{ textOf(STEP_STRATEGY_LABELS, task.step_strategy) }}）</div>
            <template v-if="view === 'handled'">
              <div class="muted">我的处理：{{ textOf(APPROVAL_ACTION_LABELS, task.my_action) }} · {{ formatDateTime(task.my_acted_at) }}</div>
              <div class="muted">审批意见：{{ task.my_comment || '—' }}</div>
              <div class="muted">整单状态：<el-tag size="small">{{ task.status === 'PENDING' ? '审批中' : textOf(APPROVAL_STATUS_LABELS, task.status) }}</el-tag></div>
            </template>
          </div>
          <div class="row">
            <el-button size="small" link @click="openTimeline(task)">{{ view === 'handled' ? '审批过程' : '查看进度' }}</el-button>
            <template v-if="view === 'todo'">
              <el-button size="small" type="success" @click="openDecide(task, 'APPROVE')">同意</el-button>
              <el-button size="small" type="danger" @click="openDecide(task, 'REJECT')">拒绝</el-button>
            </template>
          </div>
        </div>
      </div>
      </template>
    </section>
    <section v-if="wide && active" :key="active.instance_id" class="card personal-stack personal-enter task-detail">
      <ApprovalDocument :id="active.instance_id" />
      <h3>审批进度</h3>
      <ApprovalTimeline :instance-id="active.instance_id" />
      <div v-if="view==='handled'" class="personal-hint">
        我的处理 · {{ textOf(APPROVAL_ACTION_LABELS, active.my_action) }}　{{ active.my_comment || '—' }}
      </div>
      <div v-else class="decision">
        <el-input v-model="comment" maxlength="500" placeholder="审批意见，签字前可修改" />
        <el-button type="danger" plain @click="openDecide(active,'REJECT')">拒绝</el-button>
        <el-button type="primary" @click="openDecide(active,'APPROVE')">同意并签字</el-button>
      </div>
    </section>
    </div>
    <PagerBar panel :total="total" :page="page" :page-size="pageSize" @change="gotoPage" @update:page-size="setPageSize" />

    <el-dialog v-model="showDecide" :title="pendingAction === 'APPROVE' ? '通过审批并签字' : '拒绝审批并签字'" width="min(640px, 94vw)" :close-on-click-modal="!deciding" :close-on-press-escape="!deciding" :show-close="!deciding">
      <ApprovalSignature v-if="showDecide && currentTask" :key="`${currentTask.instance_id}-${pendingAction}`" :instance-id="currentTask.instance_id" :initial-comment="comment" :action="pendingAction" @busy="deciding = $event" @cancel="showDecide = false" @done="decisionDone" />
    </el-dialog>

    <el-dialog v-model="showTimeline" title="审批过程" width="640px">
      <ApprovalTimeline v-if="timelineId" :instance-id="timelineId" />
    </el-dialog>
  </div>
</template>

<script setup>
import MobileTasks from './parts/MobileTasks.vue'
import './parts/mobileWork.css'
import BusinessArt from './parts/BusinessArt.vue'
import { inject } from 'vue'
import { useRoute } from 'vue-router'
import { watch } from 'vue'
import { useIsWide } from '@/layout/useBreakpoint'
import WorkNav from './parts/WorkNav.vue'
import ApprovalDocument from './parts/ApprovalDocument.vue'
import PageHead from '@/shared/PageHead.vue'
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { approvalApi } from '@/shared/api'
import ApprovalTimeline from './ApprovalTimeline.vue'
import ApprovalSignature from './ApprovalSignature.vue'
import AuthImage from './parts/AuthImage.vue'
import PagerBar from '@/shared/PagerBar.vue'
import { errorText, formatDateTime } from '@/shared/format'
import { APPROVAL_ACTION_LABELS, APPROVAL_STATUS_LABELS, FLOW_SCOPE_TEXT, STEP_STRATEGY_LABELS, textOf } from '@/shared/labels'
import { useInboxStore } from '@/stores/inbox'
import { usePaging } from '@/shared/usePaging'

const mobile = inject('mobileWork',ref(false))
const refreshInbox = inject('refreshInbox', () => {})
const inbox = useInboxStore()
const scope = ref('')
const route=useRoute()
const wide=useIsWide('(min-width: 1100px)')
const selectedId=ref(Number(route?.query?.id))
const comment=ref('')
const view = ref(route?.query?.view==='handled'?'handled':'todo')
const filters = computed(() => ({ scope: scope.value || undefined, view: view.value }))
const { items: tasks, total, page, pageSize, reload, goto, setPageSize, resetAndLoad: pagingReset } = usePaging({
  fetch: ({ scope: s, view: v, ...params }) => approvalApi.tasks(s, { ...params, view: v, ...(wide.value?{summary:1}:{}) }), filters
})

const active=computed(()=>tasks.value.find(t=>t.instance_id===selectedId.value) || tasks.value[0])
watch(active,()=>{comment.value=''})
const showDecide = ref(false)
const showTimeline = ref(false)
const currentTask = ref(null)
const pendingAction = ref('APPROVE')
const deciding = ref(false)
const timelineId = ref(null)

async function load() {
  try {
    await reload()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function resetAndLoad() {
  try {
    await pagingReset()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function gotoPage(n) {
  try {
    await goto(n)
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

function openDecide(task, action) {
  currentTask.value = task
  pendingAction.value = action
  showDecide.value = true
}

function openTimeline(task) {
  timelineId.value = task.instance_id
  showTimeline.value = true
}

async function decisionDone() {
  showDecide.value = false
  refreshInbox()
  const i=tasks.value.indexOf(currentTask.value)
  selectedId.value=tasks.value[i+1]?.instance_id
  ElMessage.success('已处理')
  await load()
  if(!tasks.value.length && page.value>1) await gotoPage(page.value-1)
}

// 从消息中心直接定位任务，包括窄屏和第二页以后的记录。
const narrowTasks = computed(() => {
  const match = tasks.value.find(t => t.instance_id === selectedId.value)
  return match ? [match, ...tasks.value.filter(t => t !== match)] : tasks.value
})
async function enter() {
  if (mobile.value) return
  selectedId.value = Number(route?.query?.id)
  view.value = route?.query?.view === 'handled' ? 'handled' : 'todo'
  scope.value = ''
  page.value = 1
  if (selectedId.value && view.value === 'todo') {
    const index = inbox.inbox.list.find(t => t.key === 'approval:' + selectedId.value)?.index
    if (index != null) page.value = Math.floor(index / pageSize.value) + 1
  }
  await load()
}
watch(() => route?.query?.id, enter)
watch(mobile, enter)
onMounted(enter)
</script>

<style scoped>
.task-heading { display:flex; align-items:center; gap:12px }
.task-heading .business-art { width:40px; height:40px }
.task-heading .page-head { flex:1; min-width:0; margin:0 }
.split { display:grid;grid-template-columns:minmax(260px,32%) minmax(0,1fr);gap:18px;align-items:start }
.split > section { max-height:max(400px,calc(100dvh - 360px));overflow:auto }
.choice { display:grid;gap:9px;width:100%;text-align:left;padding:16px 12px;margin-bottom:6px;background:none;color:var(--text);border:1px solid transparent;border-radius:var(--radius-sm);font:inherit;cursor:pointer;overflow-wrap:anywhere }
.choice small { color:var(--muted) }
.choice:hover,.choice[aria-pressed=true]{background:var(--glass);border-color:var(--accent)}
.decision { position:sticky;bottom:0;background:var(--surface);padding:14px 0;display:flex;gap:10px;border-top:1px solid var(--line) }
.task-detail { min-width:0;scrollbar-width:thin }

.task-toolbar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
.task-record { padding-inline: 10px; border-radius: var(--radius-sm); }
.person-row { display: flex; align-items: center; gap: 6px; margin-top: 4px; }
</style>
