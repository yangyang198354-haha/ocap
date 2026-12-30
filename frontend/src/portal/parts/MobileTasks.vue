<template>
  <div class="page phone-work">
    <template v-if="id">
      <section v-if="failure" class="card" role="alert">{{ failure }} <el-button @click="read">重试</el-button></section>
      <p v-else-if="!record" role="status">正在加载单据与审批过程…</p>
      <template v-else>
        <section v-if="record.document" class="card">
          <ApprovalDocument :key="id" :id="id" :initial="record.document" @available="available=$event" />
        </section>
        <section v-else class="card">暂无单据快照，仅展示审批过程。</section>
        <section class="card stack">
          <h2>审批过程</h2>
          <ApprovalTimeline :key="id" :instance-id="id" :initial="record" />
        </section>
        <div v-if="canDecide" class="work-dock work-actions">
          <el-button type="danger" plain @click="action='REJECT'">拒绝</el-button>
          <el-button type="primary" @click="action='APPROVE'">同意并签字</el-button>
        </div>
        <p v-else class="work-end">{{ handled?'已处理 · 仅供查看':!record.document?'仅供查看':available?'当前无需您审批':'请先加载单据' }}</p>
      </template>
      <el-dialog :model-value="!!action" fullscreen class="work-dialog" :title="action==='APPROVE'?'通过审批并签字':'拒绝审批并签字'"
        :close-on-press-escape="!busy" :show-close="!busy" @close="action=''">
        <ApprovalSignature v-if="action && canDecide" :expected-step="record.current_step_order" :expected-revision="record.revision" @changed="read" :key="id+action" :instance-id="id" :action="action"
          @cancel="action=''" @busy="busy=$event" @done="done" />
      </el-dialog>
    </template>
    <template v-else>
      <nav class="work-tabs" aria-label="审批状态">
        <button :aria-pressed="!handled" @click="filter(false,'')">待我审批{{ pending?' '+pending:'' }}</button>
        <button :aria-pressed="handled" @click="filter(true,'')">已处理</button>
      </nav>
      <nav class="work-chips" aria-label="单据类型">
        <button v-for="(label,key) in kinds" :key="key" :aria-pressed="kind===key" @click="filter(handled,key)">{{ label }}</button>
      </nav>
      <router-link v-for="task in rows" :key="task.instance_id" class="card stack mobile-task"
        :to="{path:'/tasks',query:{...route.query,id:task.instance_id}}" @click="position=windowScroll()">
        <div class="pair"><b>{{ task.category ? task.category+' · ' : '' }}{{ labels[task.claim_type || task.subject_type] || '审批事项' }}</b>
          <el-tag>{{ handled?textOf(APPROVAL_STATUS_LABELS,task.status):'待我审批' }}</el-tag>
        </div>
        <div class="pair"><h2>{{ task.title || task.subject_title }}</h2><strong v-if="task.amount!=null" class="amount">¥{{ task.amount }}</strong></div>
        <small>{{ task.submitter?.display_name || task.submitter_label }} · {{ formatDateTime(task.submitted_at) }}　{{ task.account_name }}</small>
        <small v-if="handled">我已{{ task.my_action==='APPROVE'?'同意':'拒绝' }} · {{ formatDateTime(task.my_acted_at) }} {{ task.my_comment }}</small>
        <div class="pair"><small>{{ task.step_order ? '第 '+task.step_order+' 步 · '+task.step_name : '查看记录' }}</small>
          <strong class="work-link">{{ handled?'审批过程':'去审批' }} ›</strong>
        </div>
      </router-link>
      <WorkListEnd :count="rows.length" :total="total" :loading="loading" :error="error" :empty="handled?'暂无已处理记录':'暂无待办'" @load="load" />
    </template>
  </div>
</template>
<script setup>
import { computed, inject, nextTick, ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { approvalApi } from '@/shared/api'
import { errorText, formatDateTime } from '@/shared/format'
import { APPROVAL_STATUS_LABELS, textOf } from '@/shared/labels'
import ApprovalDocument from './ApprovalDocument.vue'
import ApprovalTimeline from '../ApprovalTimeline.vue'
import ApprovalSignature from '../ApprovalSignature.vue'
import WorkListEnd from './WorkListEnd.vue'
import { useWorkRows } from './useWorkRows'

const route = useRoute(), router = useRouter()
const refreshInbox = inject('refreshInbox',()=>{})
const kinds = {'':'全部',REIMBURSEMENT:'报销',ADVANCE:'备用金',SETTLEMENT:'核销',income_sheet:'收入',historical_expense_batch:'支出',resolution:'决议'}
const labels = {...kinds,REIMBURSEMENT:'报销申请',ADVANCE:'备用金预借',SETTLEMENT:'备用金核销',income_sheet:'收入表',historical_expense_batch:'历史支出'}
const handled = computed(()=>route.query.view==='handled')
const kind = computed(()=>Object.hasOwn(kinds,route.query.kind)?route.query.kind:'')
const id = computed(()=>Number(route.query.id) || 0)
const pending = ref(0), record = ref(null), failure = ref(''), available = ref(false)
const action = ref(''), busy = ref(false)
const canDecide = computed(()=>route.query.readonly!=='1' && !handled.value && available.value && record.value?.can_decide===true && record.value.status==='PENDING')
const params = computed(()=>({summary:1,view:handled.value?'handled':'todo',...(kind.value?{kind:kind.value}:{})}))
const {rows,total,error,loading,load} = useWorkRows(params,p=>approvalApi.tasks('',p))
watch(total,n=>{ if (!handled.value && !kind.value && !loading.value) pending.value=n })
let position = 0, version = 0
const windowScroll = () => window.scrollY
function filter(history,key) {
  position = 0
  router.replace({query:{view:history?'handled':undefined,kind:key || undefined}})
}
async function read() {
  const request = ++version
  action.value=''
  record.value=null
  available.value=false
  failure.value=''
  if (!id.value) {
    await nextTick()
    if (position) window.scrollTo(0,position)
    return
  }
  try {
    const data = await approvalApi.document(id.value)
    if (request!==version) return
    if ((!data.document && data.can_decide && !handled.value && route.query.readonly!=='1') || !Array.isArray(data.steps)) throw Error('单据或审批过程不完整')
    record.value=data
    available.value=!!data.document
  } catch (e) { if (request===version) failure.value=errorText(e) }
}
watch(id,read,{immediate:true})
function done() {
  action.value=''
  available.value=false
  refreshInbox()
  ElMessage.success('已处理')
  load()
  read()
}
</script>
