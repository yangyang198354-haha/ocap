<template>
  <ThemeRoot :hide-tabs="mode !== 'list'">
    <view class="wb" :class="{'wb-form':mode !== 'list'}">
      <template v-if="mode === 'list'">
        <view v-if="!canCreate && auth.me" class="wb-card wb-note">需要业委会成员身份才能发起报销与备用金申请。</view>
        <template v-if="canCreate">
          <view v-if="advances.length" class="wb-hero finance-hero">
            <view class="finance-banner">
              <image class="finance-scene" :src="'/static/me/' + theme.current + '.jpg'" mode="widthFix" aria-hidden="true" />
              <view class="finance-shade" aria-hidden="true" />
              <image class="finance-art" aria-hidden="true" :src="'/static/dashboard/'+theme.current+'-wallet.svg'" mode="aspectFit" />
              <view>我的待核销备用金</view>
              <view class="wb-total">{{ advanceTotal }}</view>
              <view class="wb-note">{{ advances.length }} 笔待核销 · 最近到期 <text>{{ advances[0].expected_settle_on || '未设置' }}</text></view>
              <view class="wb-link" role="button" @click="startSettle(advances[0])">去核销 ›</view>
            </view>
          </view>
          <view v-if="advanceError" class="wb-alert" @click="loadOptions">待核销数据加载失败 · 重试</view>
          <view class="wb-grid">
            <view v-for="(choice,i) in choices" :key="choice.title" class="wb-card" role="button" @click="openCreate(i)">
              <view class="wb-pair"><image class="wb-icon" :src="'/static/dashboard/'+choice.icon+'.svg'" /><text>›</text></view>
              <view class="wb-title">{{ choice.title }}</view><view class="wb-note">{{ choice.note }}</view>
            </view>
          </view>
        </template>
        <view class="wb-pair"><text class="wb-title">我的申请</text><text v-if="canCreate" class="wb-link" @click="goApprovals">审批中心 ›</text></view>
        <view class="wb-chips"><button v-for="(label,key) in filters" :key="key" class="wb-chip" :class="{active:kind===key}" @click="filter(key)">{{ label }}</button></view>
        <view v-for="item in items" :key="item.id" class="wb-card">
          <view role="button" @click="openDetail(item)">
            <view class="wb-pair"><text class="wb-title">{{ item.reason || filters[item.type] }}</text><text class="wb-tag" :class="isDue(item)?'due':item.status">{{ state(item) }}</text></view>
            <view class="wb-pair"><text class="wb-num">{{ displayAmount(item) }}</text><text class="wb-note">{{ item.category }} · {{ item.account_name || '默认账户' }} ›</text></view>
            <view class="wb-note">{{ formatDateTime(item.created_at) }} · {{ filters[item.type] }}</view>
          </view>
          <view v-if="isDue(item) && canCreate" class="wb-tail">
            <text style="color:var(--warning)">{{ item.expected_settle_on }} 前核销</text>
            <button class="wb-button small main" @click="startSettle(item)">去核销</button>
          </view>
        </view>
        <view v-if="error" class="wb-empty" @click="load()">{{ error }} · 重试</view>
        <view v-else-if="loading" class="wb-empty">正在加载…</view>
        <button v-else-if="hasMore" class="wb-button" @click="load(true)">加载更多</button>
        <view v-else class="wb-empty">{{ items.length ? '共 '+total+' 条' : '暂无申请' }}</view>
      </template>
      <template v-else-if="mode === 'detail' && current">
        <view class="wb-card">
          <view class="wb-pair"><text class="wb-title">{{ filters[current.type] }}</text><text class="wb-tag" :class="current.status">{{ state(current) }}</text></view>
          <view class="wb-total">{{ displayAmount(current) }}</view>
          <view class="wb-label">支出类型</view>{{ current.category || '—' }}
          <view class="wb-label">事由</view>{{ current.reason }}
          <view class="wb-label">入账账户</view>{{ current.account_name || '默认账户' }}
          <view v-if="current.expected_usage">用途 · {{ current.expected_usage }}</view>
          <view v-if="current.occurred_on">费用发生日期 · {{ current.occurred_on }}</view>
          <view v-if="current.expected_settle_on">预计核销 · {{ current.expected_settle_on }}</view>
          <view class="wb-note">{{ formatDateTime(current.created_at) }}</view>
          <view v-if="current.origin_id" class="wb-note">重新发起自 #{{ current.origin_id }}</view>
          <view v-if="current.reopened_by_id" class="wb-note">已由 #{{ current.reopened_by_id }} 重新发起</view>
          <WorkFiles :files="current.attachments" readonly />
          <view v-if="current.approval_instance_id" class="wb-link" @click="openApproval">审批过程 ›</view>
        </view>
        <view class="wb-dock">
          <button class="wb-button" @click="back">返回列表</button>
          <button v-if="current.status==='PENDING'" class="wb-button" :disabled="busy" @click="withdraw">更多</button>
          <button v-if="canCreate && isDue(current)" class="wb-button main" @click="startSettle(current)">去核销</button>
          <button v-else-if="canCreate && current.status==='REJECTED' && current.type!=='SETTLEMENT' && !current.reopened_by_id" class="wb-button main" @click="reissue">重新发起</button>
        </view>
      </template>
      <template v-else>
        <template v-if="mode === 'settle'">
          <view class="wb-card">
            <view class="wb-title">{{ current.reason }}</view>
            <view class="wb-note">{{ current.account_name || '默认账户' }} · 原预借账户</view>
          <FinanceCategory v-model="settle.category" label="核销支出类型" :options="categories" />
            <view class="wb-tail">预借金额 <text>{{ cash(current.amount) }}</text></view>
            <view class="wb-pair">实际费用 <text>{{ cash((selectedTotal / 100).toFixed(2)) }}</text></view>
            <view class="wb-info">{{ diffText }}</view>
          </view>
          <view class="wb-pair"><text class="wb-title">关联报销单</text>已选 {{ settle.reimbursementIds.length }} 笔</view>
          <view class="wb-card">
            <checkbox-group @change="selectReceipts">
              <label v-for="r in eligible" :key="r.id" class="wb-pair">
                <view><checkbox :value="String(r.id)" :checked="settle.reimbursementIds.includes(r.id)" />{{ r.reason }}</view>
                <text>{{ cash(r.amount) }}</text>
              </label>
            </checkbox-group>
            <view v-if="!eligible.length" class="wb-note">暂无同账户、已通过且未核销的报销单，请先凭票报销。</view>
            <view v-if="eligible.length < reimbursements.length" class="wb-note">另有 {{ reimbursements.length-eligible.length }} 笔属于其他账户，不可关联。</view>
          </view>
          <view class="wb-card"><text class="wb-label">核销说明</text><textarea v-model="settle.reason" class="wb-field" auto-height maxlength="500" placeholder="请填写实际支出情况" /></view>
        </template>
        <template v-else>
          <view class="wb-card">
            <view v-if="originId" class="wb-note">重新发起自 #{{ originId }}，请核对账户并重新上传凭证。</view>
            <text class="wb-label">{{ typeIndex ? '预借' : '报销' }}金额（元）</text>
            <input v-model="amount" class="wb-money" type="digit" placeholder="0.00" />
            <view v-if="limits" class="wb-note">单笔上限 {{ cash(limits.claim_amount_max) }}</view>
            <FinanceCategory v-model="category" :label="typeIndex ? '预计支出类型' : '支出类型'" :options="categories" />
          <picker :range="accountLabels" :value="accountIndex" @change="pickAccount"><view class="wb-field">入账账户：{{ accountLabels[accountIndex] || '请选择' }} ›</view></picker>
            <picker v-if="!typeIndex" mode="date" :end="today" :value="occurredOn" @change="occurredOn=$event.detail.value"><view class="wb-field">费用发生日期 · {{ occurredOn || '请选择' }} ›</view></picker>
            <textarea v-model="reason" class="wb-field" auto-height maxlength="500" placeholder="请填写事由" />
            <template v-if="typeIndex">
              <input v-model="expectedUsage" class="wb-field" maxlength="200" placeholder="预计用途" />
              <picker mode="date" :start="tomorrow" :value="expectedSettleOn" @change="expectedSettleOn=$event.detail.value"><view class="wb-field">预计核销日期 · {{ expectedSettleOn || '请选择' }} ›</view></picker>
            </template>
            <template v-else>
              <text class="wb-label">发票与凭证（必填）</text>
              <WorkFiles purpose="INVOICE" :files="files" :disabled="busy" @busy="busy=$event" @add="files.push($event)" @remove="files.splice($event,1)" />
            </template>
          </view>
        </template>
        <view class="wb-card">
          <picker :range="flowLabels" :value="flowIndex" @change="pickFlow"><view class="wb-field">审批流程 · {{ flowLabels[flowIndex] || '请选择' }} ›</view></picker>
          <view class="wb-note">{{ flows.length ? '由其他委员审批，审批通过后入账。' : '暂无可用的支出审批流程' }}</view>
        </view>
        <view class="wb-dock">
          <button class="wb-button" :disabled="busy" @click="cancel">取消</button>
          <button class="wb-button main" :disabled="busy" @click="mode==='settle' ? submitSettle() : create()">{{ mode==='settle'?'提交核销审批':'提交审批' }}</button>
        </view>
      </template>
    </view>
  </ThemeRoot>
</template>
<script setup>
import ThemeRoot from '@/components/ThemeRoot.vue'
import WorkFiles from '@/components/WorkFiles.vue'
import { computed, reactive, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import { api } from '@/utils/api'
import FinanceCategory from '@/components/FinanceCategory.vue'
import { formatDateTime } from '@/utils/labels'
import { useAuthStore } from '@/store/auth'
import { useThemeStore } from '@/store/theme'
import { cash, cents, toast, localDate, statusText, useWorkList } from '@/utils/workbench'

const theme = useThemeStore(), auth = useAuthStore()
const choices = [{ title: '我要报销', note: '已垫付，凭票报销', icon: 'approval' }, { title: '预借备用金', note: '先借款，事后核销', icon: 'claim' }]
const filters = { all: '全部', REIMBURSEMENT: '报销', ADVANCE: '备用金', SETTLEMENT: '核销' }
const today = localDate(), tomorrow = localDate(1)
const mode = ref('list'), current = ref(null), busy = ref(false), kind = ref('all')
const typeIndex = ref(0), flows = ref([]), flowIndex = ref(-1), accounts = ref([]), accountIndex = ref(-1)
const amount = ref(''), reason = ref(''), occurredOn = ref(''), expectedUsage = ref(''), expectedSettleOn = ref('')
const files = ref([]), originId = ref(null), limits = ref(null)
const advances = ref([]), reimbursements = ref([]), advanceError = ref(false)
const categories = ref([]), category = ref('')
const settle = reactive({ category:'', reimbursementIds: [], reason: '' })
const canCreate = computed(() => auth.isCommittee)
const flowLabels = computed(() => flows.value.map(x => x.name))
const accountLabels = computed(() => accounts.value.map(a => a.name + (a.is_default ? '（默认）' : '')))
const defaultId = computed(() => accounts.value.find(a => a.is_default)?.id)
const advanceTotal = computed(() => cash((advances.value.reduce((n,r) => n+cents(r.amount),0)/100).toFixed(2)))
const eligible = computed(() => reimbursements.value.filter(r => (r.account_id || defaultId.value) === (current.value?.account_id || defaultId.value)))
const selected = computed(() => eligible.value.filter(r => settle.reimbursementIds.includes(r.id)))
const selectedTotal = computed(() => selected.value.reduce((sum,r) => sum+cents(r.amount),0))
const diffText = computed(() => selected.value.length ? direction(selectedTotal.value-cents(current.value.amount)) : '请选择关联报销单')
const { items, total, hasMore, loading, error, load } = useWorkList(params =>
  api.claims({ scope: 'mine', ...params, ...(kind.value === 'all' ? {} : { type: kind.value }) }))

function direction(diff) {
  return diff ? (diff < 0 ? '应退回 ' : '应补付 ') + cash((Math.abs(diff)/100).toFixed(2)) : '已平账，无需补退'
}
const displayAmount = r => r.type === 'SETTLEMENT' ? direction(cents(r.amount)) : cash(r.amount)
const isDue = r => r.type === 'ADVANCE' && r.status === 'APPROVED' && !r.settlement_id
const state = r => isDue(r) ? '待核销' : r.settlement_id ? '已关联核销' : statusText[r.status] || r.status
function filter(value) { kind.value = value; return load() }
function pickAccount(e) { accountIndex.value = Number(e.detail.value) }
function pickFlow(e) { flowIndex.value = Number(e.detail.value) }
function goApprovals() { uni.navigateTo({ url: '/pages/approvals/index' }) }
function openApproval() { uni.navigateTo({ url: '/pages/approvals/detail?readonly=1&id=' + current.value.approval_instance_id }) }
function show(value, title) {
  mode.value = value
  uni.setNavigationBarTitle({ title })
  uni.pageScrollTo?.({ scrollTop: 0, duration: 0 })
}
function resetForm() {
  files.value = []
  amount.value = reason.value = expectedUsage.value = expectedSettleOn.value = occurredOn.value = ''
  originId.value = null
  flowIndex.value = flows.value.length === 1 ? 0 : -1
  settle.reimbursementIds = []
  category.value = settle.category = ''
  settle.reason = ''
}
function back() {
  resetForm()
  current.value = null
  show('list', '报销与备用金')
}
function cancel() {
  if (!amount.value && !reason.value && !files.value.length && !settle.reason && !settle.reimbursementIds.length && !expectedUsage.value && !expectedSettleOn.value) return back()
  uni.showModal({ title: '放弃当前填写？', content: '未提交的内容将清空，原单不受影响。', confirmText: '放弃填写', cancelText: '继续填写', success: r => { if (r.confirm) back() } })
}
async function openDetail(item) {
  try {
    current.value = await api.claim(item.id)
    show('detail','申请详情')
  } catch (e) { toast(e.message) }
}
function openCreate(index) {
  resetForm()
  typeIndex.value = index
  accountIndex.value = accounts.value.findIndex(a => a.is_default)
  if (accountIndex.value < 0 && accounts.value.length === 1) accountIndex.value = 0
  show('create', choices[index].title)
}
function reissue() {
  const row = current.value
  openCreate(row.type === 'ADVANCE' ? 1 : 0)
  category.value = categories.value.includes(row.category) ? row.category : ''
  originId.value = row.id
  amount.value = row.amount
  reason.value = row.reason || ''
  occurredOn.value = row.occurred_on || ''
  expectedUsage.value = row.expected_usage || ''
  expectedSettleOn.value = row.expected_settle_on || ''
  if (row.account_id) accountIndex.value = accounts.value.findIndex(a => a.id === row.account_id)
}
function startSettle(row) {
  if (advanceError.value) return toast('请先重新加载待核销数据')
  resetForm()
  current.value = row
  settle.category = categories.value.includes(row.category) ? row.category : ''
  show('settle','备用金核销')
}
async function unsettled(type) {
  const rows = []
  for (let page=1; ; page++) {
    const res = await api.claims({ scope: 'mine', type, status: 'APPROVED', unsettled: 1, page_size: 100, page })
    rows.push(...res.results || [])
    if (!res.results?.length || rows.length >= (res.count ?? 0)) return rows.filter(r => !r.settlement_id)
  }
}
async function loadOptions() {
  advanceError.value = false
  try {
    const [adv, receipts] = await Promise.all([unsettled('ADVANCE'),unsettled('REIMBURSEMENT')])
    advances.value = adv.sort((a,b) => String(a.expected_settle_on).localeCompare(String(b.expected_settle_on)))
    reimbursements.value = receipts
  } catch {
    advances.value = reimbursements.value = []
    advanceError.value = true
  }
}
let requestedAdvance
onLoad(query => { requestedAdvance = Number(query?.advance) })
async function refresh() {
  if (mode.value !== 'list') return
  if (!auth.me) await auth.fetchMe().catch(() => {})
  const requests = [load()]
  if (canCreate.value) requests.push(loadOptions(),
    api.categories().then(rows => { categories.value = rows.filter(r=>r.direction==='EXPENSE').map(r=>r.name) }),
    api.limits().then(x => { limits.value = x }),
    api.flows('EXPENSE').then(x => { flows.value = x.results || x }),
    api.accounts({ status: 'ENABLED', recent: 0 }).then(data => {
      accounts.value = data.accounts || []
      accountIndex.value = accounts.value.findIndex(a => a.is_default)
    }))
  const results = await Promise.allSettled(requests)
  if (requestedAdvance && canCreate.value) {
    const row = advances.value.find(a => a.id === requestedAdvance)
    requestedAdvance = null
    if (row) startSettle(row)
    else if (!advanceError.value) toast('该备用金已不在待核销列表中')
  }
  if (results.some(r => r.status === 'rejected')) toast('部分配置未加载，请重新进入')
}
function selectReceipts(e) { settle.reimbursementIds = e.detail.value.map(Number) }
async function save(operation) {
  if (busy.value || !canCreate.value) return
  busy.value = true
  try {
    await operation()
    back()
    kind.value = 'all'
    toast('操作成功')
    await refresh()
  } catch (e) { toast(e.message) }
  finally { busy.value = false }
}
function create() {
  const flow = flows.value[flowIndex.value], account = accounts.value[accountIndex.value]
  if (!flow) return toast('请选择审批流程')
  if (!account) return toast('请选择入账账户')
  if (!/^\d+(\.\d{1,2})?$/.test(amount.value) || !cents(amount.value)) return toast('请填写有效金额，最多两位小数')
  if (!reason.value.trim()) return toast('请填写事由')
  if (!categories.value.includes(category.value)) return toast('请选择支出类型')
  const data = { category:category.value, amount: amount.value, reason: reason.value.trim(), approval_flow_id: flow.id, account_id: account.id,
    ...(originId.value ? {origin_id:originId.value} : {}) }
  if (typeIndex.value) {
    if (!expectedUsage.value.trim() || expectedSettleOn.value <= today) return toast('请填写用途并选择晚于今天的核销日期')
    return save(() => api.createAdvance({ ...data, expected_usage:expectedUsage.value, expected_settle_on:expectedSettleOn.value }))
  }
  if (!occurredOn.value || !files.value.length) return toast('请选择发生日期并上传发票')
  return save(() => api.createReimbursement({ ...data, occurred_on:occurredOn.value, invoice_ids:files.value.map(x => x.id) }))
}
function submitSettle() {
  const flow = flows.value[flowIndex.value], accountId = current.value.account_id || defaultId.value
  if (!flow) return toast('请选择审批流程')
  if (!accountId) return toast('原预借账户不可用')
  if (!selected.value.length || selected.value.length > 50 || selected.value.length !== settle.reimbursementIds.length) return toast('请选择同一账户下的 1 至 50 笔报销单')
  if (!settle.reason.trim()) return toast('请填写核销说明')
  if (!categories.value.includes(settle.category)) return toast('请选择核销支出类型')
  return save(() => api.createSettlement({ category:settle.category, advance_id:current.value.id, reimbursement_ids:settle.reimbursementIds,
    reason:settle.reason.trim(), approval_flow_id:flow.id, account_id: accountId }))
}
function withdraw() {
  uni.showActionSheet({ itemList:['撤回申请'], success:() => uni.showModal({
    title:'确认撤回申请？', content:current.value.reason, success:r => { if (r.confirm) save(() => api.withdrawClaim(current.value.id)) }
  }) })
}
onShow(refresh)
</script>
