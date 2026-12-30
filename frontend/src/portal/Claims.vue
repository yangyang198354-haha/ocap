<template>
  <div class="page" :class="{'phone-work':mobile}">
    <WorkNav v-if="!mobile && auth.isCommittee" />
    <template v-if="!showCreate && !showSettle">
    <MobileClaims v-if="mobile" ref="mobileList" :unsettled="unsettled" @withdraw="withdraw" @reissue="openReissue" />
    <template v-else>
    <PageHead :title="PORTAL_TITLES.claims">
      <el-button v-if="auth.isCommittee" type="primary" @click="openCreate()">新建申请</el-button>
      <el-button v-if="auth.isCommittee" @click="openSettle()">备用金核销</el-button>
    </PageHead>
    <BusinessBanner v-if="auth.isCommittee && scope==='mine' && dueAdvances.length" name="wallet"
                    label="待核销备用金" :description="`本页共 ${dueAdvances.length} 笔待核销`">
      ¥{{ moneyText(dueCents / 100) }}
    </BusinessBanner>
    <div class="card">
      <p class="muted">报销凭发票；备用金为预借现金，办完后核销，实际支出再凭票报销；核销按差额调整支出，多退少补。</p>
      <el-tabs v-model="activeTab" class="claims-tabs">
        <el-tab-pane label="我提交的" name="mine" />
        <el-tab-pane name="todo">
          <template #label>
            <span class="claims-tab-label">
              待我审批
              <el-badge v-if="pendingTodoCount > 0" :value="pendingTodoCount" />
            </span>
          </template>
        </el-tab-pane>
      </el-tabs>
    </div>
    <div class="card">
      <div class="row">
        <div v-if="scope === 'mine'" class="community-tabs" style="flex-wrap:wrap">
          <button v-for="(label,key) in states" :key="key" :aria-pressed="stateFilter===key"
                  @click="stateFilter=key;resetAndLoad()">{{ label }}</button>
        </div>
      </div>
      <el-empty v-if="!items.length" description="暂无申请" />
      <div v-if="items.length" class="claim-record claim-heading muted">
        <span>申请事由</span><span>申请类型</span><span>支出类型</span><span>金额</span><span>状态</span><span>操作</span>
      </div>
      <div v-for="item in items" :key="item.id" class="list-item">
        <div class="claim-record">
          <div class="reason">
            <strong>{{ item.reason }}</strong>
            <small>{{ item.account_name || '默认账户' }} · {{ item.created_at?.slice(0,10) }}</small>
          </div>
          <span>{{ typeLabel(item.type) }}</span>
          <span>{{ item.category || '—' }}</span>
          <strong class="mono">¥{{ item.amount }}
            <small v-if="item.type==='SETTLEMENT'">{{ Number(item.amount)<0?'多退（退回现金）':Number(item.amount)?'差额补发':'无需补退' }}</small>
          </strong>
          <div><StatusTag :status="item.status" />
            <small v-if="item.type==='ADVANCE' && item.status==='APPROVED'">{{ item.settlement_id?'已关联核销':'未核销' }}</small>
          </div>
          <div class="row">
            <el-button v-if="scope==='mine' && item.type==='ADVANCE' && item.status==='APPROVED' && !item.settlement_id" size="small" @click="openSettle(item.id)">核销</el-button>
            <el-button size="small" @click="openApproval(item)">审批过程</el-button>
            <el-button type="danger" v-if="scope === 'mine' && item.status === 'PENDING'" size="small" @click="withdraw(item.id)">撤回</el-button>
            <el-button v-if="scope === 'mine' && item.status === 'REJECTED' && item.type !== 'SETTLEMENT'" size="small" @click="openReissue(item)">重新发起</el-button>
          </div>
        </div>
        <div v-if="item.status === 'REJECTED' || item.origin_id || item.reopened_by_id" class="muted" style="margin-top: 4px">
          <span v-if="item.status === 'REJECTED'">该申请已结束（审批未通过），如需再次申请请新建。</span>
          <span v-if="item.origin_id">重新发起自 #{{ item.origin_id }}</span>
          <span v-if="item.reopened_by_id">已由 #{{ item.reopened_by_id }} 重新发起</span>
        </div>
      </div>
    </div>
    <PagerBar panel :total="total" :page="page" :page-size="pageSize" @change="gotoPage" @update:page-size="setPageSize" />

    </template>
    </template>
    <section v-if="showCreate && auth.isCommittee" class="card personal-enter">
      <PageHead v-if="!mobile" title="新建申请"><el-button @click="closeForm">返回列表</el-button></PageHead>
      <p v-if="originId" class="muted">重新发起自 #{{ originId }}（原申请已结束，本申请独立审批）</p>
      <div class="claim-form-wrap">
        <div class="claim-form">
          <div v-if="!mobile" class="field-block">
            <label class="field-label">申请类型</label>
            <div class="type-cards" role="radiogroup" aria-label="申请类型">
              <button
                v-for="t in TYPE_CARDS" :key="t.value" type="button" class="type-card" role="radio"
                :class="{ 'is-selected': form.type === t.value }" :aria-checked="form.type === t.value" @click="form.type = t.value"
              >
                <span class="type-card-icon"><UiIcon :name="t.icon" /></span>
                <span><b>{{ t.label }}</b><small>{{ t.hint }}</small></span>
              </button>
            </div>
          </div>
          <div class="field-block">
            <label class="field-label">入账账户</label>
            <AccountSelect v-model="form.account_id" placeholder="请选择入账账户" />
          </div>
          <div class="field-block">
            <label class="field-label">{{ form.type === 'ADVANCE' ? '预计支出类型' : '支出类型' }} *</label>
            <el-select v-model="form.category" filterable placeholder="搜索并选择支出类型">
              <el-option v-for="name in categories" :key="name" :label="name" :value="name" />
            </el-select>
          </div>
          <div class="field-block">
            <label class="field-label" for="claim-amount">金额</label>
            <div class="money-input">
              <span class="money-cur">¥</span>
              <input id="claim-amount" v-model="form.amount" class="mono" inputmode="decimal" placeholder="0.00" aria-label="金额" />
            </div>
            <span class="field-hint">最多两位小数<template v-if="amountMax">；单笔金额上限 ¥{{ amountMax }}</template></span>
          </div>
          <div class="field-block">
            <label class="field-label">事由</label>
            <el-input v-model="form.reason" type="textarea" :rows="3" placeholder="事由（1~500 字）" />
            <span class="field-hint mono field-count">{{ form.reason.length }} / 500</span>
          </div>
          <template v-if="form.type === 'REIMBURSEMENT'">
            <div class="field-block">
              <label class="field-label">费用发生日期</label>
              <input v-if="mobile" type="date" aria-label="费用发生日期" v-model="form.occurred_on" />
              <el-date-picker v-else v-model="form.occurred_on" type="date" value-format="YYYY-MM-DD" placeholder="费用发生日期" style="width: 100%" />
            </div>
            <div class="field-block">
              <label class="field-label">附件（发票，至少 1 张）</label>
              <el-upload drag class="drop-zone" :show-file-list="false" :http-request="uploadInvoice" accept="image/*,application/pdf">
                <UiIcon name="upload" class="drop-icon" />
                <div class="drop-title">拖拽文件到这里，或点击上传</div>
                <div class="field-hint">支持图片 / PDF</div>
              </el-upload>
              <div class="file-list">
                <div v-for="f in invoiceFiles" :key="f.id" class="file-row">
                  <UiIcon name="clip" />
                  <span class="file-name">{{ f.name }}</span>
                  <span class="muted mono">{{ fileSize(f.size) }}</span>
                  <button type="button" class="file-remove" :aria-label="`删除 ${f.name}`" @click="removeInvoice(f.id)"><UiIcon name="close" /></button>
                </div>
              </div>
              <span class="muted">{{ invoiceIds.length }} 个附件</span>
            </div>
          </template>
          <template v-else>
            <div class="field-block">
              <label class="field-label">预计用途</label>
              <el-input v-model="form.expected_usage" placeholder="预计用途（1~200 字）" />
            </div>
            <div class="field-block">
              <label class="field-label">预计核销日期</label>
              <input v-if="mobile" type="date" aria-label="预计核销日期" v-model="form.expected_settle_on" />
              <el-date-picker v-else v-model="form.expected_settle_on" type="date" value-format="YYYY-MM-DD" placeholder="预计核销日期（须晚于今日）" style="width: 100%" />
            </div>
          </template>
          <div class="field-block">
            <label class="field-label">审批流程</label>
            <el-select v-model="form.approval_flow_id" placeholder="审批流程" style="width: 100%">
              <el-option v-for="f in flows" :key="f.id" :label="`${f.name}（${f.mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : '指定负责人'}）`" :value="f.id" />
            </el-select>
          </div>
        </div>
        <aside v-if="!mobile" class="claim-aside">
          <div class="claim-flow">
            <div class="card-head"><h2 class="title title-flat">审批流程预览</h2><span v-if="selectedFlow" class="mode-tag">{{ flowModeText(selectedFlow.mode) }}</span></div>
            <ol class="claim-steps">
              <li class="claim-step is-done">
                <span class="claim-step-node"><UiIcon name="check" /></span>
                <span><b>提交申请</b><small>提交后、审批前可撤回</small></span>
              </li>
              <li class="claim-step is-current">
                <span class="claim-step-node">2</span>
                <span><b>{{ selectedFlow ? selectedFlow.name : '审批' }}</b><small>不可审批本人提交的申请</small></span>
              </li>
              <li class="claim-step">
                <span class="claim-step-node">3</span>
                <span><b>审批结果</b><small>通过或未通过</small></span>
              </li>
            </ol>
          </div>
          <div class="claim-summary">
            <div class="label">本次申请 · {{ form.category || '待选择类型' }}</div>
            <div class="claim-summary-amount mono grad-text">¥{{ form.amount || '0.00' }}</div>
            <div class="muted">{{ typeLabel(form.type) }}<template v-if="form.type === 'REIMBURSEMENT'"> · {{ invoiceIds.length }} 个附件</template><template v-if="selectedFlow"> · {{ selectedFlow.name }}</template></div>
          </div>
          <div class="personal-panel">
            <h3>提交前检查</h3>
            <div class="community-line" v-for="[label,ok] in checks" :key="label">
              {{ label }}<small>{{ ok?'✓ 已填写':'待补充' }}</small>
            </div>
          </div>
        </aside>
      </div>
        <div class="form-actions-sticky">
          <el-button @click="closeForm">取消</el-button>
          <el-button type="primary" :loading="saving" @click="reviewForm(false)">核对并提交</el-button>
        </div>
    </section>

    <section v-if="showSettle && auth.isCommittee" class="card personal-enter">
      <PageHead v-if="!mobile" title="备用金核销"><el-button @click="closeForm">返回列表</el-button></PageHead>
      <p v-if="!advances.length" class="personal-hint">当前没有待核销的备用金。</p>
      <div class="claim-form-wrap">
      <div class="personal-stack">
      <b>原备用金申请</b>
      <el-select v-model="settle.advance_id" placeholder="选择已通过且未核销的备用金" style="width: 100%">
        <el-option v-for="a in advances" :key="a.id" :label="`#${a.id} ¥${a.amount} ${a.reason}`" :value="a.id" />
      </el-select>
      <b>核销支出类型 *</b>
      <el-select v-model="settle.category" filterable placeholder="请选择支出类型">
        <el-option v-for="name in categories" :key="name" :label="name" :value="name" />
      </el-select>
      <small>原类型 · {{ selectedAdvance?.category || '未分类' }}　可按实际用途调整</small>
      <b>关联已审批报销单</b>
      <small v-if="mobile">仅可选择同一账户下已通过且未核销的报销单。</small>
      <el-select v-model="settle.reimbursement_ids" multiple placeholder="选择关联的凭票报销单（已通过、未核销）" style="margin-top: 10px; width: 100%">
        <el-option v-for="r in eligible" :key="r.id" :label="`#${r.id} ¥${r.amount} ${r.reason}`" :value="r.id" />
      </el-select>

      <el-input v-model="settle.reason" type="textarea" :rows="2" placeholder="核销说明（1~500 字）" style="margin-top: 10px" />
      <el-select v-model="settle.approval_flow_id" placeholder="审批流程" style="margin-top: 10px; width: 100%">
        <el-option v-for="f in flows" :key="f.id" :label="`${f.name}（${f.mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : '指定负责人'}）`" :value="f.id" />
      </el-select>
      </div>
      <aside class="personal-panel personal-stack">
        <h2>核销试算</h2>
        <div class="community-line">原备用金 <b>¥{{ selectedAdvance?.amount || '0.00' }}</b></div>
        <div class="community-line">关联报销合计 <b>¥{{ (receiptTotal / 100).toFixed(2) }}</b></div>
        <div class="personal-hint">{{ diffText }}</div>
        <small v-if="settle.category && selectedAdvance?.category !== settle.category">核销通过后冲回原类型的预借额，按新类型记录实际支出。</small>
      </aside>
      </div>
        <div class="form-actions-sticky">
          <el-button @click="closeForm">取消</el-button>
          <el-button type="primary" :loading="saving" :disabled="!selectedAdvance" @click="reviewForm(true)">提交核销</el-button>
        </div>
    </section>
    <el-empty v-if="(showCreate || showSettle) && !auth.isCommittee" description="仅业委会成员可办理" />
    <p v-if="categoryError" class="muted">分类加载失败 <el-button @click="refreshCategories">重试</el-button></p>
    <el-dialog v-model="reviewing" title="确认提交审批" width="min(490px,94vw)">
      <div class="personal-stack" v-if="showSettle">
        <b>{{ selectedAdvance?.reason }} · {{ settle.category }}</b>
        <p>{{ diffText }}</p><p>{{ settle.reason }}</p>
      </div>
      <div class="personal-stack" v-else>
        <b>{{ typeLabel(form.type) }} · {{ form.category }} · ¥{{ form.amount }}</b>
        <p>{{ form.reason }}</p>
        <p>{{ selectedFlow?.name }} · {{ form.type==='ADVANCE' ? form.expected_settle_on : form.occurred_on }}</p>
      </div>
      <template #footer>
        <el-button @click="reviewing=false">返回修改</el-button>
        <el-button type="primary" @click="reviewing=false;showSettle?submitSettle():create()">确认提交</el-button>
      </template>
    </el-dialog>
    <el-dialog v-model="showApproval" title="审批过程" width="min(700px, 94vw)">
      <ApprovalDocument v-if="approvalId" :key="approvalId" :id="approvalId" />
      <ApprovalTimeline v-if="approvalId" :instance-id="approvalId" />
    </el-dialog>
  </div>
</template>

<script setup>
import MobileClaims from './parts/MobileClaims.vue'
import BusinessBanner from './parts/BusinessBanner.vue'
import { inject } from 'vue'
import ApprovalDocument from './parts/ApprovalDocument.vue'
import WorkNav from './parts/WorkNav.vue'
import { useCategories } from './parts/useCategories'
const mobile = inject('mobileWork',ref(false))
const mobileList = ref(null)
const refreshInbox = inject('refreshInbox', () => {})
const { categories, categoryError, refreshCategories } = useCategories('EXPENSE')
import PageHead from '@/shared/PageHead.vue'
import { PORTAL_TITLES } from '@/layout/menus'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { approvalApi, attachmentApi, claimApi, meApi } from '@/shared/api'
import StatusTag from './StatusTag.vue'
import UiIcon from './UiIcon.vue'
import PagerBar from '@/shared/PagerBar.vue'
import AccountSelect from '@/shared/AccountSelect.vue'
import ApprovalTimeline from './ApprovalTimeline.vue'
import { useAuthStore } from '@/stores/auth'
import { errorText, moneyText } from '@/shared/format'
import { confirmDanger } from '@/shared/confirm'
import { usePaging } from '@/shared/usePaging'

// MOD-242 / IFC-471：分区由 URL query 决定（tab=mine|todo）；兼容旧 props.section（/claims/todo 重定向为 ?tab=todo）
const props = defineProps({ section: { type: String, default: 'mine' } })
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const tabFromRoute = () => {
  const tab = route?.query?.tab
  if (tab === 'todo') return 'todo'
  if (tab === 'mine') return 'mine'
  return props.section === 'todo' ? 'todo' : 'mine'
}
const localTab = ref(tabFromRoute())
const activeTab = computed({
  get: () => (route ? tabFromRoute() : localTab.value),
  set: (tab) => {
    if (router) router.replace({ path: '/claims', query: tab === 'todo' ? { tab: 'todo' } : {} })
    else localTab.value = tab
  }
})
const scope = computed(() => activeTab.value)
const states = {'':'全部申请',PENDING:'审批中',due:'待核销',APPROVED:'已通过',REJECTED:'已拒绝',WITHDRAWN:'已撤回'}
const stateFilter = ref('')
const filters = computed(() => ({
  scope: scope.value,
  ...(stateFilter.value==='due' ? {status:'APPROVED',type:'ADVANCE',unsettled:1}
    : stateFilter.value ? {status:stateFilter.value} : {})
}))
// IFC-472 / REQ-FUNC-409：待我审批角标数量复用列表 total，失败静默按 0（REQ-NFUNC-090）
const pendingTodoCount = ref(0)
async function loadPendingTodoCount() {
  try {
    const data = await claimApi.list({ scope: 'todo', page_size: 1 })
    pendingTodoCount.value = Number(data?.count ?? data?.total) || 0
  } catch (e) {
    pendingTodoCount.value = 0
  }
}
const { items, total, page, pageSize, reload, goto, setPageSize, resetAndLoad: pagingReset } = usePaging({
  fetch: (params) => claimApi.list(params), filters
})
const flows = ref([])
const amountMax = ref('')
const invoiceIds = ref([])
// 附件列表仅用于展示文件名 / 大小，提交仍用 invoiceIds
const invoiceFiles = ref([])
const TYPE_CARDS = [
  { value: 'REIMBURSEMENT', label: '报销', hint: '已垫付费用，凭票报销', icon: 'receipt' },
  { value: 'ADVANCE', label: '备用金预借', hint: '先借后用，事后核销', icon: 'coin' }
]
const dueAdvances = computed(() => items.value.filter(item =>
  item.type === 'ADVANCE' && item.status === 'APPROVED' && !item.settlement_id
))
const dueCents = computed(() => dueAdvances.value.reduce((sum, item) => sum + Math.round(Number(item.amount) * 100), 0))
const advances = ref([])
const reimbursements = ref([])
const showCreate = ref(false)
const showSettle = ref(false)
const showApproval = ref(false), approvalId = ref(null)
async function openApproval(item) {
  try {
    const detail = await claimApi.detail(item.id)
    approvalId.value = detail.approval_instance_id
    if (!approvalId.value) { ElMessage.info('尚无审批过程'); return }
    showApproval.value = true
  } catch (e) { ElMessage.error(errorText(e)) }
}
const originId = ref(null)
const saving=ref(false)
const form = reactive({
  type: 'REIMBURSEMENT', category:'', amount: '', reason: '', occurred_on: '',
  expected_usage: '', expected_settle_on: '', approval_flow_id: null, account_id: null
})
const settle = reactive({ category:'', advance_id: null, reimbursement_ids: [], reason: '', approval_flow_id: null })

const typeLabel = (t) => ({ REIMBURSEMENT: '报销', ADVANCE: '备用金', SETTLEMENT: '核销' }[t] || t)
const selectedFlow = computed(() => flows.value.find((f) => f.id === form.approval_flow_id) || null)
const flowModeText = (mode) => (mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : '指定负责人')
const fileSize = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round((n || 0) / 1024))} KB`)

// 金额均为后端返回的两位小数字符串，这里仅做展示用的分（整数）运算，避免浮点误差
const cents = (v) => Math.round(Number(v) * 100)
const checks = computed(()=>[
  ['账户与支出类型',form.account_id && form.category],['金额与事由',Number(form.amount)>0 && form.reason.trim()],
  form.type==='ADVANCE'?['用途与核销日期',form.expected_usage && form.expected_settle_on]:['发生日期与发票',form.occurred_on && invoiceIds.value.length],
  ['审批流程',form.approval_flow_id]
])
const selectedAdvance = computed(()=>advances.value.find(a=>a.id===settle.advance_id))
const eligible = computed(()=>reimbursements.value.filter(r=>r.account_id===selectedAdvance.value?.account_id))
const receiptTotal = computed(()=>eligible.value.filter(r=>settle.reimbursement_ids.includes(r.id)).reduce((sum,r)=>sum+cents(r.amount),0))
watch(selectedAdvance,a=>{
  settle.category=categories.value.includes(a?.category)?a.category:''
  settle.reimbursement_ids=[]
})
const diffText = computed(() => {
  const advance = advances.value.find((a) => a.id === settle.advance_id)
  if (!advance || !settle.reimbursement_ids.length) return '-'
  const diff = receiptTotal.value - cents(advance.amount)
  const text = (Math.abs(diff) / 100).toFixed(2)
  if (diff < 0) return `多退 ¥${text}（登记退回现金，冲减支出）`
  if (diff > 0) return `少补 ¥${text}（不足部分补发，计入支出）`
  return '刚好核销，支出不变'
})

async function load() {
  if (mobile.value) return mobileList.value?.refresh()
  try {
    await reload()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
  loadPendingTodoCount()
}

async function resetAndLoad() {
  try {
    await pagingReset()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
  loadPendingTodoCount()
}

async function gotoPage(n) {
  try {
    await goto(n)
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

// 当前金额上限（IFC-272），失败静默
async function loadLimits() {
  try {
    const data = await meApi.limits()
    amountMax.value = moneyText(data?.claim_amount_max)
  } catch (e) {
    amountMax.value = ''
  }
}

async function loadFlows() {
  try {
    const data = await approvalApi.flows('EXPENSE')
    flows.value = data.results || data || []
  } catch (e) {
    flows.value = []
  }
}

function closeForm() {
  showCreate.value=showSettle.value=false
  if(route?.query?.action) router.replace('/claims')
}
function openCreate() {
  if(router && route?.path==='/claims' && !route.query?.action) return router.push('/claims?action=create')
  Object.assign(form,{type:route?.query?.type==='ADVANCE'?'ADVANCE':'REIMBURSEMENT', category:'',
    amount:'',reason:'',occurred_on:'',expected_usage:'',expected_settle_on:'',approval_flow_id:null})
  invoiceFiles.value=[]
  invoiceIds.value=[]
  originId.value = null
  showCreate.value = true
}

// 失败申请只能新建：预填原申请内容，发票需重新上传（REQ-FUNC-271/273）
function openReissue(item) {
  Object.assign(form, {
    type: item.type, category: categories.value.includes(item.category)?item.category:'', amount: item.amount, reason: item.reason,
    occurred_on: item.occurred_on || '',
    expected_usage: item.expected_usage || '',
    expected_settle_on: item.expected_settle_on || '',
    approval_flow_id: null,
    account_id: item.account_id || null
  })
  invoiceIds.value = []
  invoiceFiles.value = []
  originId.value = item.id
  showCreate.value = true
}

async function uploadInvoice({ file }) {
  try {
    const uploaded = await attachmentApi.upload(file, 'INVOICE')
    invoiceIds.value.push(uploaded.id)
    invoiceFiles.value.push({ id: uploaded.id, name: file.name, size: file.size })
    ElMessage.success('已上传')
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

function removeInvoice(id) {
  invoiceIds.value = invoiceIds.value.filter((x) => x !== id)
  invoiceFiles.value = invoiceFiles.value.filter((f) => f.id !== id)
}

const reviewing=ref(false)
function reviewForm(isSettlement) {
  if(isSettlement){
    if(!settle.category || !settle.reimbursement_ids.length || !settle.reason.trim() || !settle.approval_flow_id)
      return ElMessage.warning('请选择支出类型、报销单和审批流程，并填写核销说明')
  } else {
    const missing=checks.value.find(([,ok])=>!ok)
    if(missing) return ElMessage.warning('请补充'+missing[0])
  }
  reviewing.value=true
}
async function create() {
  if (!form.account_id) return ElMessage.warning('请选择入账账户')
  if (!categories.value.includes(form.category)) return ElMessage.warning('请选择支出类型')
  if (saving.value) return
  saving.value=true
  try {
    if (form.type === 'REIMBURSEMENT') {
      await claimApi.createReimbursement({
        category: form.category, amount: form.amount, reason: form.reason, occurred_on: form.occurred_on,
        invoice_ids: invoiceIds.value, approval_flow_id: form.approval_flow_id,
        account_id: form.account_id, origin_id: originId.value || undefined
      })
    } else {
      await claimApi.createAdvance({
        category: form.category, amount: form.amount, reason: form.reason, expected_usage: form.expected_usage,
        expected_settle_on: form.expected_settle_on, approval_flow_id: form.approval_flow_id,
        account_id: form.account_id, origin_id: originId.value || undefined
      })
    }
    closeForm()
    originId.value = null
    invoiceIds.value = []
    invoiceFiles.value = []
    ElMessage.success('已提交审批')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally { saving.value=false }
}

async function unsettled(type) {
  const rows=[]
  for(let page=1;;page++){
    const data=await claimApi.list({scope:'mine',type,status:'APPROVED',unsettled:1,page_size:100,page})
    rows.push(...data.results)
    if(!data.results.length || rows.length >= (data.count ?? 0)) return rows
  }
}
let request=0
async function openSettle(id) {
  if(router && route?.path==='/claims' && !route.query?.action) return router.push({path:'/claims',query:{action:'settle',id}})
  const seq=++request
  try {
    const [adv, reimb] = await Promise.all([
      unsettled('ADVANCE'), unsettled('REIMBURSEMENT')
    ])
    if(seq!==request) return
    advances.value = adv.filter(a=>!a.settlement_id)
    reimbursements.value = reimb.filter(r=>!r.settlement_id)
    Object.assign(settle, { advance_id: Number(id) || advances.value[0]?.id || null, reimbursement_ids: [], reason: '', approval_flow_id: null })
    showSettle.value = true
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function submitSettle() {
  if (!categories.value.includes(settle.category)) return ElMessage.warning('请选择核销支出类型')
  if (!settle.reimbursement_ids.length) return ElMessage.warning('请选择关联报销单')
  if(saving.value) return
  saving.value=true
  try {
    await claimApi.createSettlement({ ...settle })
    refreshInbox()
    closeForm()
    ElMessage.success('核销已提交审批')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally { saving.value=false }
}

async function withdraw(id) {
  if (!(await confirmDanger('withdrawClaim'))) return
  try {
    await claimApi.withdraw(id)
    ElMessage.success('已撤回')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

// 兄弟路由复用同一实例，分区变化时重新加载
watch(mobile, active => { if (!active) load() })
watch(scope, () => { if (mobile.value) return; stateFilter.value=''; resetAndLoad() })
watch(()=>route?.fullPath,()=>{
  if (mobile.value && route.query.tab==='todo') return router.replace('/tasks')
  request++
  reviewing.value=false
  showCreate.value=showSettle.value=false
  if(route?.query?.action==='create') openCreate()
  if(route?.query?.action==='settle') openSettle(route.query.id)
},{immediate:true})
watch(categories,names=>{
  if(!settle.category && names.includes(selectedAdvance.value?.category)) settle.category=selectedAdvance.value.category
})

onMounted(async () => {
  await auth.fetchMe().catch(() => null)
  if (!mobile.value) load()
  loadFlows()
  loadLimits()
})
</script>

<style scoped>
.claim-record { display:grid; grid-template-columns:minmax(150px,1.6fr) .7fr 1fr 1fr .8fr minmax(175px,1fr); gap:12px; align-items:center; overflow-wrap:anywhere }
.claim-record small { display:block; color:var(--muted); font-weight:400; margin-top:5px }
.claim-heading { padding:14px 0; border-bottom:1px solid var(--line) }
.claim-record .row { gap:5px }
.claim-record :deep(.el-button + .el-button) { margin:0 }
@media(min-width:1100px){
  .claim-aside { position:sticky; top:88px }
  .claim-form { display:grid;column-gap:18px; grid-template-columns:repeat(2,minmax(0,1fr)); align-items:start }
  .field-block:first-child,.field-block:has(textarea,.drop-zone),.field-block:last-child { grid-column:1/-1 }
}
@media(max-width:1080px){
  .claim-heading { display:none }
  .claim-record:not(.claim-heading){ grid-template-columns:1fr 1fr }
  .reason,.claim-record .row{ grid-column:1/-1 }
}
.phone-work .claim-form { display:flex; flex-direction:column; gap:12px }
.phone-work .field-block:has(#claim-amount) { order:-1 }
.phone-work .claim-form-wrap { display:grid; grid-template-columns:minmax(0,1fr); gap:12px }
.phone-work .field-block { min-width:0 }
.phone-work .form-actions-sticky { flex-wrap:wrap }
</style>
