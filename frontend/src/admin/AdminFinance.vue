<template>
  <div class="page">
    <PageHead :title="isLimit ? '金额上限' : '财务'" :description="isLimit ? '' : '报销、备用金与核销申请'" />
    <p v-if="!isLimit" class="page-note">
      管理员可查看全部报销、备用金与核销申请。收入表录入/审批与财务报表生成属于业委会成员权限，
      请在用户端“收入表维护”“财务报表”页面使用业委会成员账号操作。
    </p>
    <div v-if="isLimit" class="card amount-limit-card">
      <p class="muted">报销、备用金与收入表共用的单笔金额上限（元，正数、最多两位小数）；修改后对此后的新提交立即生效，已提交的记录不受影响。</p>
      <el-form label-position="top" class="admin-form" @submit.prevent="saveAmountMax">
        <div class="admin-form-row">
          <el-form-item label="单笔金额上限（元）">
            <el-input v-model="amountMax" placeholder="金额上限" />
          </el-form-item>
        </div>
      </el-form>
      <div class="admin-form-actions">
        <el-button type="primary" @click="saveAmountMax">保存</el-button>
      </div>
    </div>
    <div v-if="!isLimit" class="card">
      <div class="admin-filters">
        <el-select v-model="type" placeholder="全部类型" clearable @change="resetAndLoad">
          <el-option label="报销" value="REIMBURSEMENT" /><el-option label="备用金" value="ADVANCE" /><el-option label="核销" value="SETTLEMENT" />
        </el-select>
        <el-select v-model="status" placeholder="全部状态" clearable @change="resetAndLoad">
          <el-option label="审批中" value="PENDING" /><el-option label="通过" value="APPROVED" />
          <el-option label="拒绝" value="REJECTED" /><el-option label="已撤回" value="WITHDRAWN" />
        </el-select>
      </div>
      <el-table :data="claims">
        <el-table-column class-name="data-number" prop="id" label="ID" width="70" />
        <el-table-column label="类型" width="130">
          <template #default="{ row }">{{ textOf(CLAIM_TYPE_TEXT, row.type) }}</template>
        </el-table-column>
        <el-table-column prop="amount" label="金额" min-width="120" align="right" class-name="business-money" />
        <el-table-column prop="reason" label="事由" min-width="180" />
        <el-table-column label="状态" width="110">
          <template #default="{ row }">{{ textOf(CLAIM_STATUS_TEXT, row.status) }}</template>
        </el-table-column>
        <el-table-column label="审批过程" width="120">
          <template #default="{ row }"><el-button v-if="row.approval_instance_id" size="small" @click="approvalId = row.approval_instance_id; showApproval = true">审批过程</el-button></template>
        </el-table-column>
      </el-table>
      <PagerBar :total="total" :page="page" :page-size="pageSize" @change="gotoPage" @update:page-size="setPageSize" />
    </div>
    <el-dialog v-model="showApproval" title="审批过程" width="min(700px, 94vw)">
      <ApprovalTimeline v-if="approvalId" :instance-id="approvalId" admin />
    </el-dialog>
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { admin } from '@/shared/api'
import PagerBar from '@/shared/PagerBar.vue'
import ApprovalTimeline from '@/portal/ApprovalTimeline.vue'
import { errorText, moneyText } from '@/shared/format'
import { textOf } from '@/shared/labels'
import { CLAIM_STATUS_TEXT, CLAIM_TYPE_TEXT } from '@/shared/adminText'
import { usePaging } from '@/shared/usePaging'

// 分区由路由 props 决定（MOD-126 / IFC-324）：claims 报销/备用金记录 / limit 金额上限
const props = defineProps({ section: { type: String, default: 'claims' } })
const isLimit = computed(() => props.section === 'limit')
const type = ref('')
const status = ref('')
const amountMax = ref('')
const approvalId = ref(null), showApproval = ref(false)
const filters = computed(() => ({ type: type.value || undefined, status: status.value || undefined }))
const { items: claims, total, page, pageSize, reload, goto, setPageSize, resetAndLoad: pagingReset } = usePaging({
  fetch: (params) => admin.claims(params), filters
})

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

async function loadConfig() {
  try {
    const data = await admin.systemConfigAll()
    amountMax.value = moneyText(data?.['claim.amount_max'])
  } catch (e) {
    amountMax.value = ''
  }
}

// 非法输入由后端 INVALID_VALUE 文案提示，原值不变（REQ-FUNC-161）
async function saveAmountMax() {
  try {
    const result = await admin.updateSystemConfig('claim.amount_max', amountMax.value)
    amountMax.value = moneyText(result?.value)
    ElMessage.success('金额上限已保存')
  } catch (e) {
    ElMessage.error(errorText(e))
    await loadConfig()
  }
}

// 兄弟路由复用同一实例：切换分区时只请求该分区所需数据
function enterSection() {
  if (isLimit.value) loadConfig()
  else load()
}

watch(() => props.section, enterSection)
onMounted(enterSection)
</script>
