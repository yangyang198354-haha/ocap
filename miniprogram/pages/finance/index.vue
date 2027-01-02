<template>
  <ThemeRoot :hide-tabs="screen !== 'list'">
    <view class="wb" :class="{'wb-form':screen !== 'list'}">
      <view v-if="!auth.isCommittee" class="wb-card wb-note">需要业委会成员身份</view>
      <template v-else-if="screen === 'list'">
        <template v-if="historical">
          <view class="wb-hero finance-hero">
            <view class="finance-banner">
              <image class="finance-scene" :src="'/static/me/' + theme.current + '.jpg'" mode="widthFix" aria-hidden="true" />
              <view class="finance-shade" aria-hidden="true" />
              <image class="finance-art" aria-hidden="true" :src="'/static/dashboard/'+theme.current+'-upload.svg'" mode="aspectFit" />
              <view class="wb-title">补录历史支出</view>
              <view class="wb-note">先核对数据，<text>审批通过后入账</text></view>
              <view class="wb-pair"><button class="wb-button small main" @click="beginImport">＋ 选择文件导入</button></view>
            </view>
          </view>
          <view class="wb-pair"><text class="wb-note">下载导入模板</text>
            <view class="wb-row"><text class="wb-link" @click="template('xlsx')">↓ Excel</text><text class="wb-link" @click="template('csv')">↓ CSV</text></view>
          </view>
        </template>
        <template v-else>
          <view class="wb-hero finance-hero">
            <view class="finance-banner">
              <image class="finance-scene" :src="'/static/me/' + theme.current + '.jpg'" mode="widthFix" aria-hidden="true" />
              <view class="finance-shade" aria-hidden="true" />
              <image class="finance-art" aria-hidden="true" :src="'/static/dashboard/'+theme.current+'-income.svg'" mode="aspectFit" />
              <view>{{ month || '累计' }} 已入账收入</view>
              <view class="wb-total">{{ cash(summary?.amount) }}</view>
              <view class="wb-note">{{ summary?.pending ?? '—' }} 笔审批中 · <text>{{ summary?.drafts ?? '—' }} 份草稿</text></view>
            </view>
          </view>
          <view class="wb-grid">
            <button class="wb-button main" @click="startDraft()">＋ 新增收入</button>
            <button class="wb-button" @click="beginImport">批量导入</button>
          </view>
        </template>
        <view class="wb-pair">
          <text v-if="historical" class="wb-title">导入记录</text>
          <picker :range="accountFilters" :value="filterIndex" @change="chooseAccountFilter"><view class="wb-link">{{ accountFilters[filterIndex] }} ﹀</view></picker>
          <view v-if="!historical" class="wb-row">
            <picker mode="date" fields="month" :value="month || thisMonth" @change="filterMonth($event.detail.value)"><view class="wb-link">{{ month || '选择月份' }} ﹀</view></picker>
            <text v-if="month" class="wb-link" @click="filterMonth('')">全部月份</text>
          </view>
        </view>
        <view v-if="!historical" class="wb-chips">
          <button v-for="key in primaryFilters" :key="key" class="wb-chip" :class="{active:status===key}" @click="filterStatus(key)">{{ statusText[key] || '全部' }}</button>
          <picker :range="otherLabels" @change="filterStatus(otherFilters[$event.detail.value])"><view class="wb-chip" :class="{active:otherFilters.includes(status)}">{{ otherFilters.includes(status)?statusText[status]:'更多' }} ﹀</view></picker>
        </view>
        <view v-for="row in items" :key="row.id" class="wb-card" role="button" @click="open(row)">
          <view class="wb-pair"><text class="wb-title">{{ titleOf(row) }}</text><text class="wb-tag" :class="row.status">{{ statusText[row.status] }}</text></view>
          <view class="wb-pair"><text class="wb-num" :class="{'wb-positive':row.status==='EFFECTIVE'}">{{ cash(row.total_amount) }}</text><text class="wb-note">{{ row.account_name || '默认账户' }} ›</text></view>
          <view class="wb-note">{{ formatDateTime(row.effective_at || row.created_at) }} · {{ historical ? row.imported_by_label : row.source==='IMPORT' ? '批量导入' : '手工录入' }}</view>
          <view v-if="historical" class="wb-stats"><view><text>{{ row.imported_rows }}</text>有效</view><view><text>{{ row.skipped_rows }}</text>重复</view><view><text>{{ row.failed_rows }}</text>错误</view></view>
        </view>
        <view v-if="error" class="wb-empty" @click="load()">{{ error }} · 重试</view>
        <view v-else-if="loading" class="wb-empty">正在加载…</view>
        <button v-else-if="hasMore" class="wb-button" @click="load(true)">加载更多</button>
        <view v-else class="wb-empty">{{ total ? '共 '+total+' 条' : '暂无记录' }}</view>
      </template>
      <template v-else>
        <view v-if="isImport" class="wb-pair wb-note">
          <text @click="previous" :class="{'wb-accent':screen==='file'}">1 选择文件</text>—<text :class="{'wb-accent':screen==='preview'}">2 核对数据</text>—<text :class="{'wb-accent':screen==='result'}">3 {{ historical?'提交审批':'生成草稿' }}</text>
        </view>
        <view v-if="screen==='draft' || screen==='file'" class="wb-card">
          <text class="wb-label">入账账户</text>
          <view v-if="editing">{{ detail.account_name || '默认账户' }}</view>
          <picker v-else :range="accounts" range-key="name" :value="accountIndex" @change="accountIndex=Number($event.detail.value)">
            <view class="wb-field">{{ accounts[accountIndex]?.name || '请选择入账账户' }} ›</view>
          </picker>
          <view v-if="screen==='file'">
            <view class="wb-pair"><text>导入文件</text><view class="wb-row"><text class="wb-link" @click="template('xlsx')">↓ Excel</text><text class="wb-link" @click="template('csv')">↓ CSV</text></view></view>
            <button class="wb-button" :disabled="saving" @click="chooseImport">{{ file?.name || '从微信选择文件' }}</button>
            <view class="wb-note">支持 5 MB 以内的 Excel (.xlsx) 和 CSV。预检时会上传文件，不会创建单据或入账。</view>
          </view>
        </view>
        <template v-if="screen==='draft'">
          <view v-if="originId" class="wb-note">重新发起自 #{{ originId }}，请重新上传凭证。</view>
          <view v-for="(record,index) in draft" :key="index" class="wb-card">
            <view class="wb-pair"><text class="wb-title">收入明细 {{ index+1 }}</text><text v-if="draft.length>1" class="wb-link" @click="draft.splice(index,1)">删除此条</text></view>
            <text class="wb-label">收入金额（元）</text>
            <input v-model="record.amount" type="digit" class="wb-money" placeholder="金额（最多两位小数）" />
            <picker mode="date" :value="record.occurred_on" @change="record.occurred_on=$event.detail.value"><view class="wb-field">收入日期 · {{ record.occurred_on }} ›</view></picker>
            <FinanceCategory v-model="record.category" label="收入类型" :options="categories" />
            <input v-model="record.source_note" maxlength="200" class="wb-field" placeholder="来源说明（勿含个人姓名/手机号）" />
            <input v-model="record.remark" maxlength="200" class="wb-field" placeholder="备注（选填）" />
          </view>
          <view class="wb-pair"><text class="wb-title">合计 {{ draftTotal }}</text><button class="wb-button small" @click="draft.push(newRecord())">＋ 再加一条</button></view>
          <view class="wb-card">
            <text class="wb-label">凭证附件（选填）</text>
            <WorkFiles :files="files" purpose="INCOME_VOUCHER" :disabled="saving" @add="files.push($event)" @remove="files.splice($event,1)" @busy="saving=$event"/>
          </view>
        </template>
        <template v-if="screen==='preview'">
          <view class="wb-card">
            <view class="wb-title">{{ file.name }}</view>
            <view class="wb-note">{{ accounts[accountIndex]?.name }} · 有效记录合计</view>
            <view class="wb-total">{{ cash(preview.total_amount) }}</view>
            <view class="wb-stats"><view><text>{{ preview.valid_count }}</text>有效</view><view><text>{{ preview.duplicate_count }}</text>重复</view><view><text>{{ preview.error_count }}</text>错误</view></view>
          </view>
          <view v-if="preview.unmatched?.length" class="wb-card">
            <view class="wb-title">请匹配类型后重新预检</view>
            <FinanceCategory v-for="(name,i) in preview.unmatched" :key="name" v-model="selectedTypes[i]" :label="name || '空白类型'" :options="categories" />
          </view>
          <view v-if="preview.errors.length && !preview.unmatched?.length" class="wb-card">
            <view class="wb-title">{{ preview.valid_count?'以下异常行将跳过':'无有效记录，请更换文件' }}</view>
            <view v-for="issue in preview.errors" :key="issue.row" class="wb-alert">第 {{ issue.row }} 行 · {{ issue.detail }}</view>
            <view v-if="preview.errors.length < preview.duplicate_count+preview.error_count" class="wb-note">仅展示前 100 条异常</view>
          </view>
        </template>
        <view v-if="screen==='result'" class="wb-card">
          <view class="wb-title">{{ historical?'已提交审批，尚未入账':'已生成收入草稿' }}</view>
          <view class="wb-total">{{ cash(detail.total_amount) }}</view>
          <view>{{ detail.account_name }} · {{ titleOf(detail) }}</view>
        </view>
        <view v-if="screen==='detail'" class="wb-card">
          <view class="wb-pair"><text class="wb-title">{{ titleOf(detail) }}</text><text class="wb-tag" :class="detail.status">{{ statusText[detail.status] }}</text></view>
          <view class="wb-total">{{ cash(detail.total_amount) }}</view>
          <view>{{ detail.account_name || '默认账户' }} · {{ formatDateTime(detail.created_at) }}</view>
          <view v-if="historical" class="wb-note">总计 {{ detail.total_rows }} 行 · 有效 {{ detail.imported_rows }} · 重复 {{ detail.skipped_rows }} · 错误 {{ detail.failed_rows }}</view>
          <view v-if="detail.void_reason" class="wb-alert">已作废 · {{ detail.void_reason }}</view>
          <WorkFiles :files="detail.attachments" readonly />
          <view v-if="detail.approval_instance_id" class="wb-link" @click="openApproval">审批过程 ›</view>
        </view>
        <view v-if="screen==='preview' || screen==='detail'" class="wb-card">
          <view class="wb-title">{{ screen==='preview'?'有效记录':'单据明细' }}</view>
          <view v-for="(r,i) in lines.slice(0,lineLimit)" :key="i" class="wb-tail">
            <view><view>{{ r.category }} · {{ r.occurred_on }}</view><view class="wb-note">{{ r.source_note || r.purpose }} {{ r.remark }}</view></view>
            <text>{{ cash(r.amount) }}</text>
            <view v-if="r.error_message" class="wb-alert">{{ r.error_message }}</view>
          </view>
          <view v-if="lineLimit<lines.length" class="wb-link" @click="lineLimit+=20">加载更多明细</view>
          <view v-if="screen==='preview' && preview.valid_count>lines.length" class="wb-note">仅预览前 {{ lines.length }} 条，确认后将导入全部 {{ preview.valid_count }} 条有效记录。</view>
        </view>
        <view v-if="needsFlow" class="wb-card">
          <text class="wb-label">审批流程</text>
          <picker :range="flows" range-key="name" :value="flowIndex" @change="flowIndex=Number($event.detail.value)">
            <view class="wb-field">{{ flows[flowIndex]?.name || '请选择审批流程' }} ›</view>
          </picker>
          <view class="wb-note">{{ flows.length?'审批通过后入账。':'当前没有可用审批流程。' }}</view>
        </view>
        <view v-if="screen==='void'" class="wb-card">
          <view class="wb-title">{{ titleOf(detail) }}</view>
          <view class="wb-alert">{{ detail.account_name }} · {{ cash(detail.total_amount) }} · {{ lines.length }} 行。作废后对应台账明细将失效，季报、年报和后续结余将自动更新。</view>
          <textarea class="wb-field" v-model="voidReason" maxlength="200" placeholder="作废原因（必填）" />
        </view>
        <view class="wb-dock">
          <button class="wb-button" :disabled="saving" @click="previous">{{ screen==='preview'?'上一步':['detail','result'].includes(screen)?'返回列表':'取消' }}</button>
          <button v-if="screen==='draft'" class="wb-button" :disabled="saving" @click="saveDraft(false)">保存草稿</button>
          <button v-if="screen==='draft'" class="wb-button main" :disabled="saving" @click="saveDraft(true)">提交审批</button>
          <button v-if="screen==='file'" class="wb-button main" :disabled="saving" @click="precheck">开始预检</button>
          <button v-if="screen==='preview' && preview.unmatched?.length" class="wb-button main" :disabled="saving" @click="rematch">重新预检</button>
          <button v-else-if="screen==='preview'" class="wb-button main" :disabled="saving || !preview.valid_count" @click="confirmImport">{{ historical?'确认提交审批':'保存为草稿' }}</button>
          <button v-if="screen==='result'" class="wb-button main" :disabled="saving" @click="open(detail)">查看详情</button>
          <button v-if="screen==='detail' && operation" class="wb-button" :disabled="saving" @click="more">更多</button>
          <button v-if="screen==='detail' && editable" class="wb-button" :disabled="saving" @click="startDraft(detail)">编辑</button>
          <button v-if="screen==='detail' && editable" class="wb-button main" :disabled="saving" @click="submit">提交审批</button>
          <button v-if="screen==='detail' && !historical && detail.status==='REJECTED' && detail.submitted_by===auth.me?.profile?.id && !detail.reopened_by_id" class="wb-button main" @click="startDraft(detail)">重新发起</button>
          <button v-if="screen==='void'" class="wb-button danger" :disabled="saving || !voidReason.trim()" @click="change('void')">确认作废</button>
        </view>
      </template>
    </view>
  </ThemeRoot>
</template>

<script setup>
import { computed, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import WorkFiles from '@/components/WorkFiles.vue'
import { api } from '@/utils/api'
import FinanceCategory from '@/components/FinanceCategory.vue'
import { chooseChatFile, failureKind } from '@/utils/permissions'
import { apiUrl, getToken } from '@/utils/http'
import { useAuthStore } from '@/store/auth'
import { useThemeStore } from '@/store/theme'
import { formatDateTime } from '@/utils/labels'
import { cash, cents, localDate, statusText, toast, useWorkList } from '@/utils/workbench'

const auth = useAuthStore(), theme = useThemeStore(), historical = ref(false)
const categories = ref([]), selectedTypes = ref([]), mapping = ref(null)
function rematch() {
  const pairs = preview.value.unmatched.map((name,i) => [name,selectedTypes.value[i]])
  if (pairs.some(([,value]) => !categories.value.includes(value))) return toast('请匹配全部类型')
  mapping.value = { ...mapping.value, ...Object.fromEntries(pairs) }
  return precheck()
}
const screen = ref('list'), saving = ref(false), accounts = ref([]), flows = ref([])
const accountIndex = ref(-1), flowIndex = ref(-1), filterIndex = ref(0)
const thisMonth = localDate().slice(0,7), month = ref(thisMonth), status = ref('all')
const primaryFilters = ['all','DRAFT','PENDING','EFFECTIVE'], otherFilters = ['REJECTED','WITHDRAWN','VOID']
const otherLabels = otherFilters.map(key=>statusText[key])
const accountFilters = computed(()=>['全部账户', ...accounts.value.map(a=>a.name)])
const detail = ref(null), draft = ref([]), originId = ref(null), files = ref([]), editing = ref(false)
const file = ref(null), preview = ref(null), voidReason = ref(''), lineLimit = ref(20)
const newRecord = () => ({ occurred_on:localDate(), amount:'', category:'', source_note:'', remark:'' })
const draftTotal = computed(()=>cash((draft.value.reduce((n,row)=>n+cents(row.amount),0)/100).toFixed(2)))
const lines = computed(()=>screen.value==='preview'?preview.value.records:detail.value?.records || detail.value?.rows || [])
const editable = computed(()=>!historical.value && ['DRAFT','WITHDRAWN'].includes(detail.value?.status))
const isImport = computed(()=>['file','preview','result'].includes(screen.value))
const needsFlow = computed(()=>screen.value==='draft' || screen.value==='detail' && editable.value || screen.value==='preview' && historical.value && preview.value.valid_count)
const operation = computed(()=>{
  const r=detail.value
  if (!r) return ''
  if (editable.value && r.submitted_by===auth.me?.profile?.id) return '删除'
  if (r.status==='PENDING' && (r.submitted_by || r.imported_by)===auth.me?.profile?.id) return '撤回'
  if (r.status==='IMPORTED') return '整批作废'
  if (r.status==='EFFECTIVE' && r.can_void) return '作废'
  return ''
})
const { items,total,loading,error,hasMore,load,summary }=useWorkList(params=>{
  const id=accounts.value[filterIndex.value-1]?.id
  const query={...params,...(id?{account_id:id}:{})}
  return historical.value ? api.historicalExpenses(query) : api.incomeSheets({...query,summary:1,
    ...(month.value?{month:month.value}:{}),...(status.value==='all'?{}:{status:status.value})})
})
const titleOf=r=>r.title || r.file_name || r.filename || '收入表 #'+r.id
function filterMonth(value) { month.value=value; return load() }
function filterStatus(value) { status.value=value; return load() }
function chooseAccountFilter(e) { filterIndex.value=Number(e.detail.value); return load() }
function openApproval() { uni.navigateTo({url:'/pages/approvals/detail?readonly=1&id='+detail.value.approval_instance_id}) }
function show(page) {
  screen.value=page
  lineLimit.value=20
  const titles={list:historical.value?'历史支出导入':'收入管理', draft:editing.value?'编辑收入':'新增收入', detail:historical.value?'批次明细':'收入详情',file:'选择文件',preview:'核对数据',result:'导入结果',void:'确认作废'}
  uni.setNavigationBarTitle({title:titles[page]})
  uni.pageScrollTo?.({scrollTop:0,duration:0})
}
function back(reset=false) {
  if(reset){ status.value='all'; month.value=''; filterIndex.value=0 }
  show('list')
  preview.value=file.value=detail.value=null
  editing.value=false
  files.value=draft.value=[]
  return load()
}
function previous() {
  if (saving.value) return
  if (screen.value==='preview') return show('file')
  if (screen.value==='void') return show('detail')
  if (screen.value==='draft') return uni.showModal({title:'放弃当前填写？',content:'未保存的内容将清空。',success:r=>{if(r.confirm)back()}})
  return back(screen.value==='result')
}
async function save(fn) {
  if(saving.value || !auth.isCommittee) return
  saving.value=true
  try { await fn() }
  catch(e) { toast(e.details?.errors?.[0]?.detail || e.message) }
  finally { saving.value=false }
}
function defaults(){
  accountIndex.value=filterIndex.value?filterIndex.value-1:accounts.value.findIndex(a=>a.is_default)
  if(accountIndex.value<0 && accounts.value.length===1) accountIndex.value=0
  flowIndex.value=flows.value.length===1?0:-1
}
function startDraft(row=null){
  defaults()
  editing.value=!!row && row.status!=='REJECTED'
  originId.value=row?.status==='REJECTED'?row.id:null
  if(row?.account_id) accountIndex.value=accounts.value.findIndex(a=>a.id===row.account_id)
  draft.value=row?.records?.length?row.records.map(r=>({...r})):[newRecord()]
  files.value=editing.value?[...(row.attachments || [])]:[]
  show('draft')
}
function saveDraft(send) {
  const id=accounts.value[accountIndex.value]?.id
  if(!editing.value && !id) return toast('请选择入账账户')
  if(send && !flows.value[flowIndex.value]) return toast('请选择审批流程')
  if(draft.value.some(r=>!categories.value.includes(r.category))) return toast('请为每一笔选择收入类型')
  if(draft.value.some(r=>!r.occurred_on || !/^\d+(\.\d{1,2})?$/.test(r.amount) || !cents(r.amount))) return toast('请检查日期和金额')
  return save(async()=>{
    const body={records:draft.value, voucher_ids:files.value.filter(f=>f.tempPath).map(f=>f.id)}
    const title=draft.value[0].category?.trim() || '收入'
    const result=editing.value?await api.updateIncomeSheet(detail.value.id,body):
      await api.createIncomeSheet({...body,title:title+(draft.value.length>1?'等 '+draft.value.length+' 笔':''),account_id:id,...(originId.value?{origin_id:originId.value}:{})})
    if(send){
      detail.value=result
      show('detail')
      await sendSheet(result)
    } else toast('已保存草稿')
    await back(true)
  })
}
async function sendSheet(row){
  const flow=flows.value[flowIndex.value]
  if(!flow) throw new Error('请选择审批流程')
  await api.changeIncomeSheet(row.id,row.status==='WITHDRAWN'?'resubmit':'submit',{approval_flow_id:flow.id})
  toast('已提交审批')
}
function submit(){return save(async()=>{await sendSheet(detail.value);await back(true)})}
function beginImport(){mapping.value=null;defaults();file.value=preview.value=null;editing.value=false;show('file')}
function chooseImport(){
  chooseChatFile(['csv','xlsx'], selected => {
    mapping.value=null
    file.value=selected
    preview.value=null
  })
}
function precheck(){
  const account=accounts.value[accountIndex.value]
  if(!file.value) return toast('请先选择文件')
  if(!account) return toast('请选择入账账户')
  if(file.value.size>5242880) return toast('文件超过 5 MB')
  return save(async()=>{
    const apiCall=historical.value?api.previewHistory:api.previewIncome
    preview.value=await apiCall(file.value.path,account.id,file.value.name,mapping.value)
    selectedTypes.value=[]
    if(!preview.value?.preview_id) throw new Error('预检未完成，请重试')
    show('preview')
  })
}
function confirmImport(){
  const account=accounts.value[accountIndex.value], flow=flows.value[flowIndex.value]
  if(!preview.value?.valid_count || !preview.value.preview_id) return
  if(historical.value && !flow) return toast('请选择审批流程')
  return save(async()=>{
    try {
      const result=historical.value?
        await api.importHistoricalExpenses(file.value.path,account.id,flow.id,preview.value.preview_id,file.value.name,mapping.value):
        await api.importIncomeSheet(file.value.path,account.id,preview.value.preview_id,file.value.name,mapping.value)
      detail.value=historical.value?result.batch:result
      if(!detail.value?.id) throw new Error('没有可导入的有效记录，请重新预检')
      show('result')
    } catch(e){show('file');throw e}
  })
}
function open(row){
  return save(async()=>{
    defaults()
    const result=await (historical.value?api.historicalExpense(row.id):api.incomeSheet(row.id))
    detail.value={...row,...result}
    show('detail')
  })
}
function more(){
  const label=operation.value
  uni.showActionSheet({itemList:[label],success:()=>{
    if(label.includes('作废')){voidReason.value='';return show('void')}
    uni.showModal({title:'确认'+label+'？',content:titleOf(detail.value)+' · '+cash(detail.value.total_amount),
      success:r=>{if(r.confirm)change(label==='撤回'?'withdraw':'delete')}})
  }})
}
function change(action){
  return save(async()=>{
    const fn=historical.value?api.changeHistoricalExpense:api.changeIncomeSheet
    await fn(detail.value.id,action,action==='void'?{reason:voidReason.value.trim()}:{})
    toast('操作成功')
    await back()
  })
}
function offerExcel() {
  uni.showModal({
    title: '无法转发 CSV 模板', content: '可改用 Excel 模板，填写后导入。', confirmText: '下载 Excel',
    success: ({ confirm }) => { if (confirm) template('xlsx') }
  })
}
function template(fileType) {
  if (fileType === 'csv' && typeof uni.shareFileMessage !== 'function') return offerExcel()
  const path = historical.value ? '/admin/ledger/historical-expenses/template' : '/admin/income/template'
  const fail = () => toast('模板下载或打开失败')
  uni.downloadFile({
    url: apiUrl(path + '?file_type=' + fileType), header: { Authorization: 'Bearer ' + getToken() }, fail,
    success: ({ statusCode, tempFilePath }) => {
      if (statusCode !== 200 || !tempFilePath) return fail()
      if (fileType === 'csv') {
        try {
          uni.shareFileMessage({
            filePath: tempFilePath, fileName: (historical.value ? '历史支出' : '收入') + '模板.csv',
            fail: error => { if (failureKind(error) !== 'cancel') offerExcel() }
          })
        } catch { offerExcel() }
      } else uni.openDocument({ filePath: tempFilePath, fileType, showMenu: true, fail })
    }
  })
}
onLoad(q=>{historical.value=q?.kind==='history';show('list')})
onShow(async()=>{
  if(screen.value!=='list') return
  await auth.fetchMe().catch(()=>null)
  if(!auth.isCommittee)return
  const [a,b,c]=await Promise.allSettled([api.accounts({status:'ENABLED',recent:0}),api.flows('INCOME'),api.categories()])
  categories.value=(Array.isArray(c.value)?c.value:[]).filter(r=>r.direction===(historical.value?'EXPENSE':'INCOME')).map(r=>r.name)
  accounts.value=a.value?.accounts || []
  flows.value=b.value?.results || b.value || []
  if(!accountFilters.value[filterIndex.value])filterIndex.value=0
  if([a,b,c].some(r=>r.status==='rejected'))toast('账户、收支类型或审批流程暂不可用')
  await load()
})
</script>
