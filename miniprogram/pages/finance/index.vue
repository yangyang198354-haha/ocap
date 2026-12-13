<template>
  <ThemeRoot>
    <view class="page-head"><view class="page-title">{{ historical ? '历史支出导入' : '收入表维护' }}</view></view>
    <view v-if="!auth.isCommittee" class="card muted">需要业委会成员身份</view>
    <template v-else>
      <view class="card">
        <view class="title">{{ historical ? '批量导入' : '录入收入' }}</view>
        <view class="row">
          <picker :range="accounts" range-key="name" :value="accountIndex" @change="accountIndex = Number($event.detail.value)">
            <view class="field">{{ accounts[accountIndex]?.name || '请选择入账账户' }}</view>
          </picker>
          <picker :range="flows" range-key="name" :value="flowIndex" @change="flowIndex = Number($event.detail.value)">
            <view class="field">{{ flows[flowIndex]?.name || '请选择审批流程' }}</view>
          </picker>
        </view>
        <view class="row mt-16">
          <button v-if="!historical" class="btn btn--compact" @click="startDraft()">逐条录入</button>
          <button class="btn btn--compact" :disabled="saving" @click="chooseImport">批量导入</button>
          <button class="btn btn--compact btn--secondary" @click="template('xlsx')">下载 xlsx 模板</button>
          <button v-if="historical" class="btn btn--compact btn--secondary" @click="template('csv')">下载 csv 模板</button>
        </view>
      </view>
      <view v-if="importSummary" class="card">
        <view class="title">最近一次导入结果</view>
        <view v-if="historical && !importSummary.batch">没有可导入的有效行，未创建批次</view>
        <view v-else>成功 {{ importSummary.imported ?? importSummary.batch?.imported_rows ?? '—' }} · 跳过 {{ importSummary.failed ?? importSummary.batch?.skipped_rows ?? '—' }}</view>
        <view v-for="row in importSummary.errors || importSummary.skipped || []" :key="row.row ?? row.line_no" class="list-item">
          第 {{ row.row || row.line_no }} 行：{{ row.reason === 'DUPLICATE' ? '重复' : '错误' }} {{ row.detail || row.message || row.error_message }}
        </view>
      </view>
      <view v-if="draft" class="card">
        <view class="title">逐条录入收入</view>
        <view v-if="originId" class="muted">重新发起自 #{{ originId }}</view>
        <view v-for="(record, index) in draft" :key="index" class="list-item">
          <picker mode="date" :value="record.occurred_on" @change="record.occurred_on = $event.detail.value">
            <view class="field">{{ record.occurred_on || '日期' }}</view>
          </picker>
          <input v-model="record.amount" class="field mt-16" placeholder="金额（最多两位小数）" type="digit" />
          <input v-model="record.category" class="field mt-16" placeholder="收入类别" />
          <input v-model="record.source_note" class="field mt-16" placeholder="来源说明（勿含个人姓名/手机号）" />
          <input v-model="record.remark" class="field mt-16" placeholder="备注（选填）" />
          <button v-if="draft.length > 1" class="btn btn--compact btn--danger mt-16" @click="draft.splice(index, 1)">删除此条</button>
        </view>
        <view class="row mt-16">
          <button class="btn btn--compact btn--secondary" @click="draft.push(newRecord())">再加一条</button>
          <button class="btn btn--compact btn--secondary" :disabled="saving" @click="chooseVoucher">上传凭证附件</button>
          <text v-if="voucherIds.length" class="muted">{{ voucherIds.length }} 个附件</text>
          <button class="btn btn--compact btn--secondary" :disabled="saving" @click="draft = null">取消</button>
          <button class="btn btn--compact" :disabled="saving" @click="saveDraft">保存为草稿</button>
        </view>
      </view>
      <view class="card">
        <view class="title">{{ historical ? '导入批次' : '收入记录' }}</view>
        <view v-if="loading && !items.length" class="muted">正在加载…</view>
        <view v-else-if="error" class="muted">{{ error }} <text class="link" @click="load(page)">重试</text></view>
        <view v-else-if="!items.length" class="muted">暂无记录</view>
        <view v-for="row in items" :key="row.id" class="list-item">
          <view>{{ row.title || row.filename || row.file_name || '#' + row.id }} · {{ statusText[row.status] || row.status }}</view>
          <view class="muted">{{ row.account_name || '默认账户' }} · {{ formatDateTime(row.created_at) }}</view>
          <view v-if="historical" class="muted">操作人 {{ row.imported_by_label || '—' }} · 总行数 {{ row.total_rows }} · 成功 {{ row.imported_rows }} · 重复 {{ row.skipped_rows }} · 失败 {{ row.failed_rows }} · ¥{{ row.total_amount }}</view>
          <view class="row mt-16">
            <button class="btn btn--compact btn--secondary" @click="open(row)">明细</button>
            <template v-if="!historical">
              <button v-if="row.status === 'DRAFT' || row.status === 'WITHDRAWN'" class="btn btn--compact" :disabled="saving" @click="submit(row)">{{ row.status === 'DRAFT' ? '提交' : '重新提交' }}</button>
              <button v-if="row.status === 'REJECTED'" class="btn btn--compact" :disabled="saving" @click="reissue(row)">重新发起</button>
              <button v-if="['DRAFT', 'WITHDRAWN'].includes(row.status)" class="btn btn--compact btn--danger" :disabled="saving" @click="confirmChange(row, 'delete', '删除')">删除</button>
              <button v-if="row.status === 'APPROVED'" class="btn btn--compact btn--danger" :disabled="saving" @click="confirmChange(row, 'void', '作废')">作废</button>
            </template>
            <button v-if="row.status === 'PENDING'" class="btn btn--compact btn--danger" :disabled="saving" @click="confirmChange(row, 'withdraw', '撤回')">撤回</button>
            <button v-if="historical && row.status === 'IMPORTED'" class="btn btn--compact btn--danger" @click="voidTarget = row; voidReason = ''">整批作废</button>
          </view>
        </view>
      </view>
      <PagerBar :total="total" :page="page" :page-size="pageSize" @page="load" @size="resize" />
      <view v-if="detail" class="card">
        <view class="title">{{ historical ? '历史支出批次明细' : '收入表明细' }}</view>
        <view v-if="detail.void_reason" class="muted">已作废：{{ detail.void_reason }}</view>
        <view v-for="(row, index) in detail.records || detail.rows || []" :key="row.id || index" class="list-item">
          <view>{{ row.occurred_on }} · ¥{{ row.amount }} · {{ row.category || row.expense_category }}</view>
          <view class="muted">{{ row.source_note || row.purpose || row.reason || row.summary }} {{ row.remark }} {{ row.status }}</view>
          <view v-if="row.error_message" class="muted">{{ row.error_message }}</view>
        </view>
        <button class="btn btn--compact btn--secondary mt-16" @click="detail = null">关闭</button>
      </view>
      <view v-if="voidTarget" class="card">
        <view class="title">整批作废</view>
        <view class="muted">作废后该批次写入的台账明细将失效，受影响的已生成报表会标记为过期。</view>
        <input v-model="voidReason" maxlength="200" class="field mt-16" placeholder="作废原因（1~200 字，必填）" />
        <view class="row mt-16">
          <button class="btn btn--compact btn--secondary" @click="voidTarget = null">取消</button>
          <button class="btn btn--compact btn--danger" :disabled="saving || !voidReason.trim()" @click="voidHistory">确认作废</button>
        </view>
      </view>
    </template>
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import PagerBar from '@/components/PagerBar.vue'
import { api } from '@/utils/api'
import { apiUrl, getToken } from '@/utils/http'
import { useAuthStore } from '@/store/auth'
import { useNumberedPaging } from '@/utils/paging'
import { formatDateTime } from '@/utils/labels'

const historical = ref(false)
const auth = useAuthStore()
const accounts = ref([])
const flows = ref([])
const accountIndex = ref(-1)
const flowIndex = ref(-1)
const draft = ref(null)
const detail = ref(null)
const saving = ref(false)
const originId = ref(null)
const voucherIds = ref([])
const importSummary = ref(null)
const voidTarget = ref(null)
const voidReason = ref('')
const newRecord = () => ({ occurred_on: '', amount: '', category: '', source_note: '', remark: '' })
const statusText = { DRAFT: '草稿', PENDING: '审批中', APPROVED: '已通过', REJECTED: '已驳回', WITHDRAWN: '已撤回', VOIDED: '已作废', IMPORTED: '已入账' }
const { items, total, page, pageSize, loading, error, load, resize } = useNumberedPaging(params =>
  historical.value ? api.historicalExpenses(params) : api.incomeSheets(params))
const readDetail = id => historical.value ? api.historicalExpense(id) : api.incomeSheet(id)

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

async function save(operation) {
  if (saving.value || !auth.isCommittee) return
  saving.value = true
  try { await operation() }
  catch (reason) { toast(reason.message) }
  finally { saving.value = false }
}

function template(fileType) {
  const path = historical.value ? '/admin/ledger/historical-expenses/template' : '/admin/income/template'
  uni.downloadFile({
    url: apiUrl(path + '?file_type=' + fileType),
    header: { Authorization: 'Bearer ' + getToken() },
    success: ({ statusCode, tempFilePath }) => {
      if (statusCode !== 200) return toast('模板下载失败')
      if (fileType === 'csv' && uni.shareFileMessage) uni.shareFileMessage({ filePath: tempFilePath, fileName: '历史支出导入模板.csv' })
      else uni.openDocument({ filePath: tempFilePath, fileType, showMenu: true })
    },
    fail: () => toast('模板下载失败')
  })
}

function chooseImport() {
  const accountId = accounts.value[accountIndex.value]?.id
  const flowId = flows.value[flowIndex.value]?.id
  if (!accountId) return toast('请选择入账账户')
  if (historical.value && !flowId) return toast('请选择审批流程')
  uni.chooseMessageFile({
    count: 1, type: 'file', extension: ['csv', 'xlsx'],
    success: ({ tempFiles }) => save(async () => {
      const file = tempFiles[0]
      if (!file) return
      const result = await (historical.value
        ? api.importHistoricalExpenses(file.path, accountId, flowId)
        : api.importIncomeSheet(file.path, accountId))
      importSummary.value = result.import_summary || result
      toast(historical.value && result.batch ? '已导入并提交审批' : '导入完成')
      await load()
    })
  })
}

function startDraft(origin = null) {
  originId.value = origin?.id || null
  draft.value = origin?.records?.length ? origin.records.map(row => ({
    occurred_on: row.occurred_on, amount: row.amount, category: row.category, source_note: row.source_note, remark: row.remark || ''
  })) : [newRecord()]
  voucherIds.value = []
}

async function reissue(row) {
  try {
    const original = await readDetail(row.id)
    const account = accounts.value.findIndex(item => item.id === original.account_id)
    if (account >= 0) accountIndex.value = account
    startDraft(original)
  } catch (reason) { toast(reason.message) }
}

function chooseVoucher() {
  uni.chooseMessageFile({
    count: 1, type: 'all', success: ({ tempFiles }) => save(async () => {
      if (!tempFiles[0]) return
      voucherIds.value.push((await api.upload(tempFiles[0].path, 'INCOME_VOUCHER')).id)
      toast('已上传')
    })
  })
}

function saveDraft() {
  const accountId = accounts.value[accountIndex.value]?.id
  if (!accountId) return toast('请选择入账账户')
  return save(async () => {
    await api.createIncomeSheet({ records: draft.value, account_id: accountId, voucher_ids: voucherIds.value, ...(originId.value ? { origin_id: originId.value } : {}) })
    draft.value = null
    toast('已保存为草稿，请选择审批流程后提交')
    await load()
  })
}

function submit(row) {
  const flowId = flows.value[flowIndex.value]?.id
  if (!flowId) return toast('请选择审批流程')
  return save(async () => {
    await api.changeIncomeSheet(row.id, row.status === 'WITHDRAWN' ? 'resubmit' : 'submit', { approval_flow_id: flowId })
    toast('已提交审批')
    await load()
  })
}

async function open(row) {
  try { detail.value = await readDetail(row.id) }
  catch (reason) { toast(reason.message) }
}

function confirmChange(row, action, label) {
  uni.showModal({
    title: label, content: '确认' + label + '此记录？',
    success: ({ confirm }) => {
      if (!confirm) return
      return save(async () => {
        await (historical.value ? api.changeHistoricalExpense(row.id, action) : api.changeIncomeSheet(row.id, action))
        await load(page.value)
      })
    }
  })
}

function voidHistory() {
  return save(async () => {
    await api.changeHistoricalExpense(voidTarget.value.id, 'void', { reason: voidReason.value.trim() })
    voidTarget.value = null
    await load(page.value)
  })
}

onLoad(query => {
  historical.value = query?.kind === 'history'
  if (historical.value) uni.setNavigationBarTitle({ title: '历史支出导入' })
})
onShow(async () => {
  await auth.fetchMe().catch(() => null)
  if (!auth.isCommittee) return
  const [accountsResult, flowsResult] = await Promise.allSettled([
    api.accounts({ status: 'ENABLED', recent: 0 }), api.flows(historical.value ? 'EXPENSE' : 'INCOME')
  ])
  if (accountsResult.status === 'fulfilled') {
    accounts.value = accountsResult.value.accounts || []
    if (!accounts.value[accountIndex.value]) {
      const index = accounts.value.findIndex(item => item.is_default)
      accountIndex.value = index < 0 && accounts.value.length === 1 ? 0 : index
    }
  }
  if (flowsResult.status === 'fulfilled') flows.value = flowsResult.value.results || flowsResult.value || []
  await load(page.value)
})
</script>
