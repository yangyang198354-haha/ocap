<template>
  <ThemeRoot>
  <view>
    <view class="card">
      <view class="row">
        <view class="title">报销与备用金</view>
        <button v-if="canCreate" class="btn btn--compact" @click="openCreate">新建申请</button>
        <button v-if="canCreate" class="btn btn--compact btn--secondary" @click="settlementOpen = true">备用金核销</button>
      </view>
      <view class="muted">报销凭发票；备用金为预借现金，办完后核销，实际支出再凭票报销；核销按差额调整支出，多退少补。</view>
    </view>
    <view v-if="!canCreate" class="card">
      <view class="muted">需要业委会成员身份：仅现任业委会成员可发起报销与备用金。</view>
    </view>
    <PortalDialog v-if="canCreate" :open="createOpen" label="新建申请" @close="createOpen = false">
    <view class="card">
      <view class="title">新建申请</view>
      <view v-if="originId" class="muted">重新发起自 #{{ originId }}（原申请已结束，本申请独立审批）</view>
      <view class="type-cards">
        <view v-for="(label, i) in typeLabels" :key="label" class="type-card" :class="{ 'is-selected': typeIndex === i }" @click="pickType({ detail: { value: i } })">
          <view class="type-card-title">{{ label }}</view>
          <view class="muted">{{ typeHints[i] }}</view>
        </view>
      </view>
      <picker :range="accountLabels" @change="pickAccount">
        <view class="muted">入账账户：{{ accountLabels[accountIndex] || '请选择' }}</view>
      </picker>
      <picker :range="flowLabels" @change="pickFlow">
        <view class="muted">审批流程：{{ flowLabels[flowIndex] || '请选择' }}</view>
      </picker>
      <view class="money-input mt-16">
        <text class="money-cur">¥</text>
        <input v-model="amount" placeholder="0.00" class="money-field" />
      </view>
      <view class="muted">最多两位小数<text v-if="limits"> · 单笔上限 ¥{{ limits.claim_amount_max }}</text></view>
      <textarea v-model="reason" placeholder="事由（1~500 字）" class="field mt-16" style="width: 100%" />
      <view class="muted field-count">{{ reason.length }} / 500</view>
      <view class="claim-steps">
        <view class="muted">审批流程：提交申请 → {{ flowLabels[flowIndex] || '审批' }}（不可审批本人提交的申请） → 审批结果</view>
      </view>
      <template v-if="typeIndex === 0">
        <picker mode="date" :value="occurredOn" @change="(e) => (occurredOn = e.detail.value)">
          <view class="muted">费用发生日期：{{ occurredOn || '请选择' }}</view>
        </picker>
        <button style="margin-top: 16rpx" @click="chooseInvoice">上传发票（已选 {{ invoiceIds.length }} 个附件）</button>
      </template>
      <template v-else>
        <input v-model="expectedUsage" placeholder="预计用途" class="field mt-16" />
        <picker mode="date" :value="expectedSettleOn" @change="(e) => (expectedSettleOn = e.detail.value)">
          <view class="muted">预计核销日期：{{ expectedSettleOn || '请选择（须晚于今日）' }}</view>
        </picker>
      </template>
      <view class="row mt-16">
        <button class="btn btn--compact btn--secondary" @click="createOpen = false">取消</button>
        <button class="btn btn--compact" @click="create">提交</button>
      </view>
    </view>
    </PortalDialog>
    <PortalDialog v-if="canCreate" :open="settlementOpen" label="备用金核销" @close="settlementOpen = false">
    <view class="card">
      <view class="title">备用金核销</view>
      <picker :range="advanceLabels" @change="(e) => (settle.advanceIndex = Number(e.detail.value))">
        <view class="muted">备用金：{{ advanceLabels[settle.advanceIndex] || '请选择已通过且未核销的备用金' }}</view>
      </picker>
      <view class="muted" style="margin-top: 12rpx">关联凭票报销单（已通过、未核销）：</view>
      <checkbox-group @change="(e) => (settle.reimbursementIds = e.detail.value.map(Number))">
        <label v-for="r in reimbursements" :key="r.id" style="display: block; padding: 8rpx 0">
          <checkbox :value="String(r.id)" />
          <text>#{{ r.id }} ¥{{ r.amount }} {{ r.reason }}</text>
        </label>
      </checkbox-group>
      <view class="muted" style="margin-top: 12rpx">差额：{{ diffText }}</view>
      <input v-model="settle.reason" placeholder="核销说明" class="field mt-16" />
      <picker class="mt-16" :range="flowLabels" @change="pickFlow">
        <view class="field">审批流程：{{ flowLabels[flowIndex] || '请选择' }}</view>
      </picker>
      <view class="row mt-16">
        <button class="btn btn--compact btn--secondary" @click="settlementOpen = false">取消</button>
        <button class="btn btn--compact" @click="submitSettle">提交核销</button>
      </view>
    </view>
    </PortalDialog>
    <view class="card">
      <view class="row">
        <button class="btn btn--compact" :class="{ 'btn--secondary': scope !== 'mine' }" @click="changeScope('mine')">我提交的</button>
        <button class="btn btn--compact" :class="{ 'btn--secondary': scope !== 'todo' }" @click="changeScope('todo')">待我审批</button>
      </view>
      <view v-if="!items.length" class="muted">暂无申请</view>
      <view v-for="item in items" :key="item.id" class="list-item">
        <text>{{ label(item.type) }} ¥{{ item.amount }}</text>
        <StatusTag class="muted-gap" :status="item.status" />
        <button class="btn btn--compact" @click="openApproval(item)">审批过程</button>
        <button v-if="scope === 'mine' && item.status === 'PENDING'" class="btn btn--compact btn--danger" style="margin-left: 12rpx" @click="withdraw(item.id)">撤回</button>
        <button v-if="scope === 'mine' && item.status === 'REJECTED' && item.type !== 'SETTLEMENT' && canCreate" class="btn btn--compact" @click="reissue(item)">重新发起</button>
        <view v-if="item.origin_id" class="muted">重新发起自 #{{ item.origin_id }}</view>
        <view v-if="item.reopened_by_id" class="muted">已由 #{{ item.reopened_by_id }} 重新发起</view>
      </view>
      <button v-if="hasMore" style="margin-top: 16rpx" @click="more">加载更多</button>
      <view v-else-if="items.length" class="muted">没有更多了，共 {{ total }} 条</view>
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
import { computed, reactive, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { api } from '@/utils/api'
import { usePaging } from '@/utils/paging'
import { useAuthStore } from '@/store/auth'

const typeLabels = ['报销', '备用金预借']
async function openApproval(item) {
  try {
    const detail = await api.claim(item.id)
    if (!detail.approval_instance_id) { uni.showToast({ title: '尚无审批过程', icon: 'none' }); return }
    approval.value = { id: detail.approval_instance_id }
  } catch (e) { uni.showToast({ title: e.message, icon: 'none' }) }
}
const typeHints = ['已垫付费用，凭票报销', '先借后用，事后核销']
const typeIndex = ref(0)
const flows = ref([])
const flowIndex = ref(-1)
const accounts = ref([])
const accountIndex = ref(-1)
const amount = ref('')
const reason = ref('')
const occurredOn = ref('')
const expectedUsage = ref('')
const expectedSettleOn = ref('')
const invoiceIds = ref([])
const approval = ref(null)
const createOpen = ref(false)
const settlementOpen = ref(false)
const originId = ref(null)
const scope = ref('mine')
const auth = useAuthStore()
// 我的申请：“加载更多”并显示总数（REQ-FUNC-152）
const { items, total, hasMore, loadMore, reset } = usePaging({
  fetch: (params) => api.claims({ scope: scope.value, ...params })
})
const limits = ref(null)
const canCreate = computed(() => auth.isCommittee)
const advances = ref([])
const reimbursements = ref([])
const settle = reactive({ advanceIndex: -1, reimbursementIds: [], reason: '' })

const label = (t) => ({ REIMBURSEMENT: '报销', ADVANCE: '备用金', SETTLEMENT: '核销' }[t] || t)
const flowLabels = computed(() => flows.value.map((f) => f.name))
const accountLabels = computed(() =>
  accounts.value.map((a) => (a.is_default ? `${a.name}（默认）` : a.name)))
const advanceLabels = computed(() => advances.value.map((a) => `#${a.id} ¥${a.amount} ${a.reason}`))

// 金额为后端返回的两位小数字符串，这里按分（整数）计算，仅用于展示
const cents = (v) => Math.round(Number(v) * 100)
const diffText = computed(() => {
  const advance = advances.value[settle.advanceIndex]
  if (!advance || !settle.reimbursementIds.length) return '-'
  const total = reimbursements.value
    .filter((r) => settle.reimbursementIds.includes(r.id))
    .reduce((sum, r) => sum + cents(r.amount), 0)
  const diff = total - cents(advance.amount)
  const text = (Math.abs(diff) / 100).toFixed(2)
  if (diff < 0) return `多退 ¥${text}`
  if (diff > 0) return `少补 ¥${text}`
  return '刚好核销'
})

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

function pickType(e) {
  typeIndex.value = Number(e.detail.value)
}

function pickFlow(e) {
  flowIndex.value = Number(e.detail.value)
}

function pickAccount(e) {
  accountIndex.value = Number(e.detail.value)
}

async function load() {
  try {
    if (!auth.me) await auth.fetchMe()
  } catch (e) {
    /* 未登录由 http 统一跳转 */
  }
  try {
    limits.value = await api.limits()
  } catch (e) {
    limits.value = null
  }
  try {
    await reset()
    if (!canCreate.value) return
    const adv = await api.claims({ scope: 'mine', type: 'ADVANCE', status: 'APPROVED', page_size: 100 })
    advances.value = (adv.results || []).filter((a) => !a.settlement_id)
    const reimb = await api.claims({ scope: 'mine', type: 'REIMBURSEMENT', status: 'APPROVED', page_size: 100 })
    reimbursements.value = (reimb.results || []).filter((r) => !r.settlement_id)
  } catch (e) {
    items.value = []
  }
  try {
    // 审批流程选项仅业委会成员可取；非成员后端返回 403，此时不能提交申请
    const list = await api.flows('EXPENSE')
    flows.value = list.results || list || []
  } catch (e) {
    flows.value = []
  }
  try {
    const data = await api.accounts({ status: 'ENABLED', recent: 0 })
    accounts.value = data?.accounts || []
    if (accountIndex.value < 0) {
      const index = accounts.value.findIndex((a) => a.is_default)
      accountIndex.value = index >= 0 ? index : (accounts.value.length ? 0 : -1)
    }
  } catch (e) {
    accounts.value = []
    accountIndex.value = -1
  }
}

async function more() {
  try {
    await loadMore()
  } catch (e) {
    toast(e.message)
  }
}

function chooseInvoice() {
  if (uni.chooseMessageFile) {
    uni.chooseMessageFile({
      count: 1, type: 'file', extension: ['jpg', 'jpeg', 'png', 'pdf'],
      success: ({ tempFiles }) => uploadInvoice(tempFiles[0]?.path)
    })
    return
  }
  uni.chooseImage({
    count: 1,
    success: ({ tempFilePaths }) => uploadInvoice(tempFilePaths[0])
  })
}

async function uploadInvoice(path) {
  if (!path) return
  try {
    const uploaded = await api.upload(path, 'INVOICE')
    invoiceIds.value.push(uploaded.id)
    toast('已上传')
  } catch (error) {
    toast(error.message)
  }
}

async function changeScope(value) {
  if (scope.value === value) return
  scope.value = value
  try { await reset() } catch (error) { toast(error.message) }
}

function openCreate() {
  originId.value = null
  typeIndex.value = 0
  amount.value = reason.value = occurredOn.value = expectedUsage.value = expectedSettleOn.value = ''
  invoiceIds.value = []
  createOpen.value = true
}

async function reissue(item) {
  try {
    const detail = await api.claim(item.id)
    originId.value = item.id
    typeIndex.value = item.type === 'ADVANCE' ? 1 : 0
    amount.value = detail.amount
    reason.value = detail.reason || ''
    occurredOn.value = detail.occurred_on || ''
    expectedUsage.value = detail.expected_usage || ''
    expectedSettleOn.value = detail.expected_settle_on || ''
    invoiceIds.value = []
    const index = accounts.value.findIndex(account => account.id === detail.account_id)
    if (index >= 0) accountIndex.value = index
    createOpen.value = true
  } catch (error) {
    toast(error.message)
  }
}

function chosenFlowId() {
  const flow = flows.value[flowIndex.value]
  if (!flow) toast('请选择审批流程')
  return flow?.id
}

function chosenAccountId() {
  const account = accounts.value[accountIndex.value]
  if (!account) toast('请选择入账账户')
  return account?.id
}

async function create() {
  const flowId = chosenFlowId()
  if (!flowId) return
  const accountId = chosenAccountId()
  if (!accountId) return
  try {
    if (typeIndex.value === 0) {
      await api.createReimbursement({
        amount: amount.value, reason: reason.value, occurred_on: occurredOn.value,
        invoice_ids: invoiceIds.value, approval_flow_id: flowId, account_id: accountId,
        ...(originId.value ? { origin_id: originId.value } : {})
      })
    } else {
      await api.createAdvance({
        amount: amount.value, reason: reason.value, expected_usage: expectedUsage.value,
        expected_settle_on: expectedSettleOn.value, approval_flow_id: flowId, account_id: accountId,
        ...(originId.value ? { origin_id: originId.value } : {})
      })
    }
    toast('已提交')
    amount.value = ''
    reason.value = ''
    invoiceIds.value = []
    originId.value = null
    createOpen.value = false
    load()
  } catch (e) {
    toast(e.message)
  }
}

async function submitSettle() {
  const flowId = chosenFlowId()
  const advance = advances.value[settle.advanceIndex]
  if (!flowId) return
  if (!advance) return toast('请选择备用金')
  try {
    await api.createSettlement({
      advance_id: advance.id, reimbursement_ids: settle.reimbursementIds,
      reason: settle.reason, approval_flow_id: flowId
    })
    toast('核销已提交')
    settle.advanceIndex = -1
    settle.reimbursementIds = []
    settle.reason = ''
    settlementOpen.value = false
    load()
  } catch (e) {
    toast(e.message)
  }
}

async function withdraw(id) {
  try {
    await api.withdrawClaim(id)
    toast('已撤回')
    load()
  } catch (e) {
    toast(e.message)
  }
}

onShow(load)
</script>
