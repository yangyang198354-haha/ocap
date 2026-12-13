<template>
  <div class="page">
    <PageHead :title="PORTAL_TITLES.claims">
      <el-button v-if="auth.isCommittee" type="primary" @click="openCreate">新建申请</el-button>
      <el-button v-if="auth.isCommittee" @click="openSettle">备用金核销</el-button>
    </PageHead>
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
      <el-empty v-if="!items.length" description="暂无申请" />
      <div v-for="item in items" :key="item.id" class="list-item">
        <div class="row" style="justify-content: space-between">
          <div>
            <strong>{{ typeLabel(item.type) }} ¥{{ item.amount }}</strong>
            <span v-if="item.type === 'SETTLEMENT'" class="muted" style="margin-left: 8px">
              {{ Number(item.amount) < 0 ? '多退（退回现金）' : '差额补发' }}
            </span>
            <span class="muted" style="margin-left: 8px">{{ item.reason }}</span>
            <span v-if="item.account_name" class="muted" style="margin-left: 8px">{{ item.account_name }}</span>
            <span v-if="item.type === 'ADVANCE'" class="muted" style="margin-left: 8px">
              {{ item.settlement_id ? '已核销' : '未核销' }}
            </span>
          </div>
          <div class="row">
            <StatusTag :status="item.status" />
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

    <el-dialog v-model="showCreate" title="新建申请" width="760px">
      <p v-if="originId" class="muted">重新发起自 #{{ originId }}（原申请已结束，本申请独立审批）</p>
      <div class="claim-form-wrap">
        <div class="claim-form">
          <div class="field-block">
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
              <el-date-picker v-model="form.occurred_on" type="date" value-format="YYYY-MM-DD" placeholder="费用发生日期" style="width: 100%" />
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
              <el-date-picker v-model="form.expected_settle_on" type="date" value-format="YYYY-MM-DD" placeholder="预计核销日期（须晚于今日）" style="width: 100%" />
            </div>
          </template>
          <div class="field-block">
            <label class="field-label">审批流程</label>
            <el-select v-model="form.approval_flow_id" placeholder="审批流程" style="width: 100%">
              <el-option v-for="f in flows" :key="f.id" :label="`${f.name}（${f.mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : '指定负责人'}）`" :value="f.id" />
            </el-select>
          </div>
        </div>
        <aside class="claim-aside">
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
            <div class="label">本次申请</div>
            <div class="claim-summary-amount mono grad-text">¥{{ form.amount || '0.00' }}</div>
            <div class="muted">{{ typeLabel(form.type) }}<template v-if="form.type === 'REIMBURSEMENT'"> · {{ invoiceIds.length }} 个附件</template><template v-if="selectedFlow"> · {{ selectedFlow.name }}</template></div>
          </div>
        </aside>
      </div>
      <template #footer>
        <div class="form-actions-sticky">
          <el-button @click="showCreate = false">取消</el-button>
          <el-button type="primary" @click="create">提交</el-button>
        </div>
      </template>
    </el-dialog>

    <el-dialog v-model="showSettle" title="备用金核销" width="600px">
      <el-select v-model="settle.advance_id" placeholder="选择已通过且未核销的备用金" style="width: 100%">
        <el-option v-for="a in advances" :key="a.id" :label="`#${a.id} ¥${a.amount} ${a.reason}`" :value="a.id" />
      </el-select>
      <el-select v-model="settle.reimbursement_ids" multiple placeholder="选择关联的凭票报销单（已通过、未核销）" style="margin-top: 10px; width: 100%">
        <el-option v-for="r in reimbursements" :key="r.id" :label="`#${r.id} ¥${r.amount} ${r.reason}`" :value="r.id" />
      </el-select>
      <p class="muted" style="margin: 10px 0 0">
        差额 = 关联报销合计 − 预借额：{{ diffText }}
      </p>
      <el-input v-model="settle.reason" type="textarea" :rows="2" placeholder="核销说明（1~500 字）" style="margin-top: 10px" />
      <el-select v-model="settle.approval_flow_id" placeholder="审批流程" style="margin-top: 10px; width: 100%">
        <el-option v-for="f in flows" :key="f.id" :label="`${f.name}（${f.mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : '指定负责人'}）`" :value="f.id" />
      </el-select>
      <template #footer>
        <div class="form-actions-sticky">
          <el-button @click="showSettle = false">取消</el-button>
          <el-button type="primary" @click="submitSettle">提交核销</el-button>
        </div>
      </template>
    </el-dialog>
    <el-dialog v-model="showApproval" title="审批过程" width="min(700px, 94vw)">
      <ApprovalTimeline v-if="approvalId" :instance-id="approvalId" />
    </el-dialog>
  </div>
</template>

<script setup>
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
const filters = computed(() => ({ scope: scope.value }))
// IFC-472 / REQ-FUNC-409：待我审批角标数量复用列表 total，失败静默按 0（REQ-NFUNC-090）
const pendingTodoCount = ref(0)
async function loadPendingTodoCount() {
  try {
    const data = await claimApi.list({ scope: 'todo', page_size: 1 })
    pendingTodoCount.value = Number(data?.total) || 0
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
const form = reactive({
  type: 'REIMBURSEMENT', amount: '', reason: '', occurred_on: '',
  expected_usage: '', expected_settle_on: '', approval_flow_id: null, account_id: null
})
const settle = reactive({ advance_id: null, reimbursement_ids: [], reason: '', approval_flow_id: null })

const typeLabel = (t) => ({ REIMBURSEMENT: '报销', ADVANCE: '备用金', SETTLEMENT: '核销' }[t] || t)
const selectedFlow = computed(() => flows.value.find((f) => f.id === form.approval_flow_id) || null)
const flowModeText = (mode) => (mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : '指定负责人')
const fileSize = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round((n || 0) / 1024))} KB`)

// 金额均为后端返回的两位小数字符串，这里仅做展示用的分（整数）运算，避免浮点误差
const cents = (v) => Math.round(Number(v) * 100)
const diffText = computed(() => {
  const advance = advances.value.find((a) => a.id === settle.advance_id)
  if (!advance || !settle.reimbursement_ids.length) return '-'
  const total = reimbursements.value
    .filter((r) => settle.reimbursement_ids.includes(r.id))
    .reduce((sum, r) => sum + cents(r.amount), 0)
  const diff = total - cents(advance.amount)
  const text = (Math.abs(diff) / 100).toFixed(2)
  if (diff < 0) return `多退 ¥${text}（登记退回现金，冲减支出）`
  if (diff > 0) return `少补 ¥${text}（不足部分补发，计入支出）`
  return '刚好核销，支出不变'
})

async function load() {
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

function openCreate() {
  originId.value = null
  showCreate.value = true
}

// 失败申请只能新建：预填原申请内容，发票需重新上传（REQ-FUNC-271/273）
function openReissue(item) {
  Object.assign(form, {
    type: item.type, amount: item.amount, reason: item.reason,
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

async function create() {
  if (!form.account_id) return ElMessage.warning('请选择入账账户')
  try {
    if (form.type === 'REIMBURSEMENT') {
      await claimApi.createReimbursement({
        amount: form.amount, reason: form.reason, occurred_on: form.occurred_on,
        invoice_ids: invoiceIds.value, approval_flow_id: form.approval_flow_id,
        account_id: form.account_id, origin_id: originId.value || undefined
      })
    } else {
      await claimApi.createAdvance({
        amount: form.amount, reason: form.reason, expected_usage: form.expected_usage,
        expected_settle_on: form.expected_settle_on, approval_flow_id: form.approval_flow_id,
        account_id: form.account_id, origin_id: originId.value || undefined
      })
    }
    showCreate.value = false
    originId.value = null
    invoiceIds.value = []
    invoiceFiles.value = []
    ElMessage.success('已提交审批')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function openSettle() {
  try {
    const [adv, reimb] = await Promise.all([
      claimApi.list({ scope: 'mine', type: 'ADVANCE', status: 'APPROVED', page_size: 100 }),
      claimApi.list({ scope: 'mine', type: 'REIMBURSEMENT', status: 'APPROVED', page_size: 100 })
    ])
    advances.value = (adv.results || []).filter((a) => !a.settlement_id)
    reimbursements.value = (reimb.results || []).filter((r) => !r.settlement_id)
    Object.assign(settle, { advance_id: null, reimbursement_ids: [], reason: '', approval_flow_id: null })
    showSettle.value = true
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function submitSettle() {
  try {
    await claimApi.createSettlement({ ...settle })
    showSettle.value = false
    ElMessage.success('核销已提交审批')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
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
watch(scope, resetAndLoad)

onMounted(async () => {
  await auth.fetchMe().catch(() => null)
  load()
  loadFlows()
  loadLimits()
})
</script>
