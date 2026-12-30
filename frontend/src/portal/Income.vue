<template>
  <div v-if="mobile && !auth.isCommittee" class="page"><p class="card">{{ auth.me?'需要业委会成员身份':'正在加载…' }}</p></div>
  <div v-else class="page" :class="{'phone-work':mobile}">
    <ImportReview ref="review" @confirm="importReviewed" />
    <MobileFinanceRecords v-if="mobile" v-show="!showCreate" ref="mobileList" v-model:account="importAccountId"
      :upload="importFile" :importing="importing" @create="router.push('/income?action=create')" @template="downloadTemplate" @detail="showDetail($event.id)">
      <template #result>
        <section v-if="importSummary" class="card stack" role="status">
          <div class="pair"><b>3 {{ importSummary.imported?'已生成草稿':'未生成草稿' }}</b><el-button link @click="importSummary=null">关闭</el-button></div>
          <span>有效 {{ importSummary.imported }} 笔 · 跳过 {{ importSummary.failed || 0 }} 行</span>
          <small v-if="importSummary.imported">请在草稿中选择流程并提交审批，通过后入账。</small>
          <small v-for="e in skipped" :key="e.row">第 {{ e.row }} 行 · {{ e.detail }}</small>
        </section>
      </template>
      <template #actions="{item}">
        <details v-if="['DRAFT','WITHDRAWN'].includes(item.status)">
          <summary>{{ item.status==='DRAFT'?'处理草稿':'重新提交' }}</summary>
          <div class="stack">
            <el-select v-model="draftFlows[item.id]" placeholder="选择审批流程">
              <el-option v-for="f in flows" :key="f.id" :label="f.name" :value="f.id" />
            </el-select>
            <div class="pair">
              <el-button link @click="openReissue(item,true)">编辑</el-button>
              <el-button link type="danger" @click="deleteSheet(item.id)">删除</el-button>
              <el-button type="primary" :disabled="!draftFlows[item.id] || submitting" @click="submit(item,draftFlows[item.id])">提交审批</el-button>
            </div>
          </div>
        </details>
        <el-button v-if="item.status==='REJECTED' && !item.reopened_by_id" @click="openReissue(item)">重新发起</el-button>
        <el-button v-if="item.status==='PENDING'" type="danger" plain @click="withdraw(item.id)">撤回</el-button>
        <el-button v-if="item.status==='EFFECTIVE' && item.can_void" type="danger" plain @click="voidSheet(item.id)">作废</el-button>
      </template>
    </MobileFinanceRecords>
    <template v-else>
    <WorkNav />
    <PageHead :title="PORTAL_TITLES.income" />
    <BusinessBanner v-if="!showCreate && !noAccounts && !skipped.length && !importing" name="income"
                    label="收入管理" description="支持逐条录入与批量导入">录入收入</BusinessBanner>
    <div v-show="!showCreate" class="card business-panel income-entry">
      <h2 v-if="noAccounts || skipped.length || importing" class="title title-flat">录入收入</h2>
      <div class="row income-toolbar">
        <AccountSelect v-model="importAccountId" placeholder="入账账户（批量导入）" style="width: 220px" />
        <el-button type="primary" @click="openCreate">逐条录入</el-button>
        <el-upload :show-file-list="false" :http-request="importFile" accept=".csv,.xlsx">
          <el-button>批量导入</el-button>
        </el-upload>
        <el-button @click="downloadTemplate">下载模板</el-button>
        <el-select v-model="flowId" placeholder="审批流程（提交时使用）" style="width: 240px">
          <el-option v-for="f in flows" :key="f.id" :label="`${f.name}（${f.mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : '指定负责人'}）`" :value="f.id" />
        </el-select>
      </div>
      <div class="income-guide muted">
        <p>逐条录入最多 {{ limits.income_manual_max_records || 500 }} 条。批量导入支持 CSV / XLSX（≤5MB、≤{{ limits.income_import_max_rows || 5000 }} 行），重复行和错误行会被跳过并提示行号。</p>
        <p>录入后提交审批，通过后生效。<template v-if="amountMax">单笔金额上限 ¥{{ amountMax }}。</template></p>
      </div>
      <div v-if="skipped.length" style="margin-top: 10px">
        <p class="muted" style="margin: 0">已跳过 {{ skipped.length }} 行：</p>
        <div v-for="(s, i) in skipped" :key="i" class="muted">第 {{ s.row }} 行：{{ s.reason === 'DUPLICATE' ? '重复' : '错误' }}（{{ s.detail }}）</div>
      </div>
    </div>
    <div v-show="!showCreate" class="card business-panel">
      <h2 class="title title-flat">收入记录</h2>
      <el-empty v-if="!items.length" description="暂无收入表" />
      <div v-for="item in items" :key="item.id" class="list-item business-record income-record">
        <div class="income-record-layout">
          <div class="income-record-summary">
            <div class="row income-record-main">
              <strong class="income-amount">¥{{ item.total_amount }}</strong>
              <StatusTag :status="item.status" />
            </div>
            <div class="row muted income-record-meta">
              <span>{{ item.period_start }} ~ {{ item.period_end }}</span>
              <span>{{ item.account_name || '默认账户' }}</span>
            </div>
          </div>
          <div class="row income-record-actions">
            <el-button link size="small" @click="showDetail(item.id)">明细</el-button>
            <el-button v-if="['DRAFT','WITHDRAWN'].includes(item.status)" size="small" @click="openReissue(item,true)">编辑</el-button>
            <el-button v-if="item.status === 'DRAFT'" size="small" type="primary" @click="submit(item)">提交</el-button>
            <el-button v-if="item.status === 'WITHDRAWN'" size="small" type="primary" @click="submit(item)">重新提交</el-button>
            <el-button v-if="item.status === 'REJECTED'" size="small" type="primary" @click="openReissue(item)">重新发起</el-button>
            <el-button type="danger" v-if="item.status === 'PENDING'" size="small" @click="withdraw(item.id)">撤回</el-button>
            <el-button v-if="['DRAFT', 'WITHDRAWN'].includes(item.status)" size="small" type="danger" plain @click="deleteSheet(item.id)">删除</el-button>
            <el-button v-if="item.status === 'EFFECTIVE' && item.can_void" size="small" type="danger" @click="voidSheet(item.id)">作废</el-button>
          </div>
        </div>
        <div v-if="item.status === 'REJECTED' || item.origin_id || item.reopened_by_id" class="muted" style="margin-top: 4px">
          <span v-if="item.status === 'REJECTED'">该收入表已结束（审批未通过），如需再次提交请新建。</span>
          <span v-if="item.origin_id">重新发起自 #{{ item.origin_id }}</span>
          <span v-if="item.reopened_by_id">已由 #{{ item.reopened_by_id }} 重新发起</span>
        </div>
      </div>
    </div>
    <PagerBar v-show="!showCreate" panel :total="total" :page="page" :page-size="pageSize" @change="gotoPage" @update:page-size="setPageSize" />

    </template>
    <section v-if="showCreate" class="card personal-stack personal-enter">
      <h2>{{ editing ? '编辑收入表' : '逐条录入收入' }}</h2>
      <p v-if="originId" class="muted">重新发起自 #{{ originId }}（原收入表已结束，本表独立审批）</p>
      <div class="field-block">
        <label class="field-label">入账账户</label>
        <AccountSelect v-model="createAccountId" :disabled="!!editing" placeholder="请选择入账账户" @loaded="onAccountsLoaded" />
        <p v-if="noAccounts" class="muted">暂无可用账户</p>
      </div>
      <p v-if="categoryError">分类加载失败 <el-button @click="refreshCategories">重试</el-button></p>
      <template v-if="mobile">
        <article class="card stack income-line" v-for="(r,i) in form.records" :key="i">
          <div class="pair"><b>第 {{ i+1 }} 笔</b>
            <el-button v-if="form.records.length>1" type="danger" link @click="form.records.splice(i,1)">删除此笔</el-button>
          </div>
          <label>金额（元）<input class="work-field" inputmode="decimal" placeholder="0.00" v-model="r.amount"></label>
          <label>收入日期<input type="date" v-model="r.occurred_on"></label>
          <label>收入类型<el-select v-model="r.category" filterable placeholder="请选择收入类型">
            <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
          </el-select></label>
          <label>来源说明<el-input v-model="r.source_note" maxlength="200" placeholder="勿含个人信息" /></label>
          <label>备注（选填）<el-input v-model="r.remark" maxlength="200" /></label>
          <span v-if="stats.errors[i] && (attempted || r.amount || r.category)" class="invalid" role="alert">{{ stats.errors[i] }}</span>
        </article>
      </template>
      <template v-else>
      <p class="muted">从 Excel 粘贴四列（日期、收入类型、来源说明、金额），可附第 5 列备注。Enter 向下录入。</p>
      <div class="entry-box" @paste="paste">
        <table class="entry-grid">
          <thead><tr><th>#</th><th>日期</th><th>收入类型 *</th><th>来源说明</th><th>金额（元）</th><th>备注</th><th>校验</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="(r,i) in form.records" :key="i" :data-index="i">
              <td>{{ i+1 }}</td>
              <td><input v-model="r.occurred_on" type="date" aria-label="日期" @keydown.enter.prevent="down(i,0)" /></td>
              <td><el-select v-model="r.category" filterable placeholder="搜索类型">
                <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
              </el-select></td>
              <td><input v-model="r.source_note" maxlength="200" placeholder="勿含个人信息" @keydown.enter.prevent="down(i,2)" /></td>
              <td><input v-model="r.amount" inputmode="decimal" placeholder="0.00" @keydown.enter.prevent="down(i,3)" /></td>
              <td><input v-model="r.remark" placeholder="选填" maxlength="200" @keydown.enter.prevent="down(i,4)" /></td>
              <td><span :class="{'invalid':stats.errors[i]}">{{ stats.errors[i] || '正常' }}</span></td>
              <td><el-button link :disabled="form.records.length===1" @click="form.records.splice(i,1)">删除此条</el-button></td>
            </tr>
          </tbody>
        </table>
      </div>
      </template>
      <div class="community-line">
        <el-button :disabled="form.records.length>=limit" @click="form.records.push(newRecord())">再加一条</el-button>
        <b v-if="!mobile">有效 {{ stats.count }} 笔 · 合计 ¥{{ (stats.total/100).toFixed(2) }}</b>
      </div>
      <div class="row" style="margin-top: 10px">
        <el-upload :show-file-list="false" :http-request="uploadVoucher" accept="image/*,application/pdf">
          <el-button>上传凭证附件</el-button>
        </el-upload>
        <span class="muted">{{ voucherIds.length }} 个附件</span>
      </div>
      <div :class="mobile?'work-dock stack':'row'">
        <b v-if="mobile">有效 {{ stats.count }} 笔 · 合计 ¥{{ (stats.total/100).toFixed(2) }}</b>
        <el-select v-model="flowId" placeholder="选择审批流程" style="max-width:260px">
          <el-option v-for="flow in flows" :key="flow.id" :label="flow.name" :value="flow.id" />
        </el-select>
        <div :class="mobile?'pair':'desktop-buttons'">
        <el-button @click="closeForm">取消</el-button>
        <el-button type="primary" :loading="saving" :disabled="!createAccountId" @click="create()">保存为草稿</el-button>
        <el-button :loading="saving" :disabled="!flowId || !createAccountId" @click="create(true)">{{ mobile?'提交审批':'保存并提交审批' }}</el-button>
        </div>
      </div>
    </section>

    <el-dialog :fullscreen="mobile" class="work-dialog" v-model="showDetailDialog" title="收入表明细" width="min(850px,94vw)">
      <ApprovalTimeline v-if="detail?.approval_instance_id" :key="detail.approval_instance_id" :instance-id="detail.approval_instance_id" />
      <p v-if="detail?.status === 'REJECTED'" class="muted">该收入表已结束（审批未通过），如需再次提交请新建。</p>
      <p v-if="detail?.origin_id" class="muted">重新发起自 #{{ detail.origin_id }}</p>
      <p v-if="detail?.reopened_by_id" class="muted">已由 #{{ detail.reopened_by_id }} 重新发起</p>
      <WorkLines v-if="mobile" :key="detail?.id" :rows="detail?.records || []" />
      <el-table v-else :data="detail?.records || []" size="small">
        <el-table-column class-name="data-number" prop="line_no" label="#" width="50" />
        <el-table-column class-name="data-number" prop="occurred_on" label="日期" width="110" />
        <el-table-column prop="amount" label="金额" min-width="115" align="right" class-name="business-money" />
        <el-table-column prop="category" label="收入类型" min-width="140" />
        <el-table-column prop="source_note" label="来源说明" min-width="120" />
      </el-table>
      <div class="row" v-if="detail?.attachments?.length" style="margin-top: 8px">
        <el-link v-for="a in detail.attachments" :key="a.id" :href="apiUrl(`/attachments/${a.id}/download`)" target="_blank">{{ a.name }}</el-link>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import MobileFinanceRecords from './parts/MobileFinanceRecords.vue'
import WorkLines from './parts/WorkLines.vue'
import { useAuthStore } from '@/stores/auth'
import { inject } from 'vue'
import BusinessBanner from './parts/BusinessBanner.vue'
import { useRoute, useRouter } from 'vue-router'
import WorkNav from './parts/WorkNav.vue'
import ImportReview from './parts/ImportReview.vue'
import { useCategories } from './parts/useCategories'
import PageHead from '@/shared/PageHead.vue'
import { PORTAL_TITLES } from '@/layout/menus'
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { approvalApi, attachmentApi, incomeApi, meApi } from '@/shared/api'
import { apiUrl } from '@/shared/http'
import PagerBar from '@/shared/PagerBar.vue'
import AccountSelect from '@/shared/AccountSelect.vue'
import { errorText, moneyText } from '@/shared/format'
import StatusTag from './StatusTag.vue'
import ApprovalTimeline from './ApprovalTimeline.vue'
import { confirmDanger } from '@/shared/confirm'
import { usePaging } from '@/shared/usePaging'

const { items, total, page, pageSize, reload, goto, setPageSize } = usePaging({ fetch: (params) => incomeApi.adminList(params) })
const mobile=inject('mobileWork',ref(false))
const auth=useAuthStore()
const mobileList=ref(null), importSummary=ref(null), attempted=ref(false), submitting=ref(false)
watch(mobile, active=>{ if (!active) load() })
const route=useRoute(), router=useRouter()
const review=ref(null), editing=ref(null), saving=ref(false)
const { categories,categoryError,refreshCategories }=useCategories('INCOME')
const limits = ref({})
const amountMax = ref('')
const flows = ref([])
const flowId = ref(null)
const draftFlows = reactive({})
const importAccountId = ref(null)
const createAccountId = ref(null)
const noAccounts = ref(false)

function onAccountsLoaded({ accounts }) {
  noAccounts.value = !accounts.length
}
const skipped = ref([])
const showCreate = ref(false)
const showDetailDialog = ref(false)
const detail = ref(null)
const originId = ref(null)
const voucherIds = ref([])
const newRecord = () => ({ occurred_on: '', amount: '', category: '', source_note: '', remark: '' })
const form = reactive({ records: [newRecord()] })

async function load() {
  if (mobile.value) return mobileList.value?.refresh()
  try {
    await reload()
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

async function loadLimits() {
  try {
    const data = await meApi.limits()
    limits.value = data && !Array.isArray(data) ? data : {}
    amountMax.value = moneyText(limits.value.claim_amount_max)
  } catch (e) {
    limits.value = {}
  }
}

watch(()=>route?.query?.action,action=>{ if(action==='create') openCreate(); else showCreate.value=false })
function closeForm() {
  showCreate.value=false
  if(route?.query?.action) router.replace('/income')
}
function openCreate() {
  attempted.value=false
  editing.value=null
  form.records = [newRecord()]
  voucherIds.value = []
  originId.value = null
  showCreate.value = true
}

// 失败收入表只能新建：复制原表明细作为新表初始内容（REQ-FUNC-271/273）
async function openReissue(item,edit=false) {
  try {
    const origin = await incomeApi.adminDetail(item.id)
    attempted.value=false
    form.records = (origin.records || []).map((r) => ({
      occurred_on: r.occurred_on, amount: r.amount, category: r.category,
      source_note: r.source_note, remark: r.remark
    }))
    if (!form.records.length) form.records = [newRecord()]
    voucherIds.value = []
    originId.value = edit ? null : item.id
    editing.value = edit ? item : null
    createAccountId.value = origin.account_id || createAccountId.value
    showCreate.value = true
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

async function downloadTemplate() {
  try {
    const blob = await incomeApi.template('xlsx')
    saveBlob(blob, '收入表批量导入模板.xlsx')
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function uploadVoucher({ file }) {
  try {
    const uploaded = await attachmentApi.upload(file, 'INCOME_VOUCHER')
    voucherIds.value.push(uploaded.id)
    ElMessage.success('已上传')
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

const limit=computed(()=>limits.value.income_manual_max_records || 500)
const stats=computed(()=>{
  const seen=new Set()
  let count=0,total=0
  const errors=form.records.map(r=>{
    const date=r.occurred_on
    if(!/^\d{4}-\d\d-\d\d$/.test(date) || !Number.isFinite(Date.parse(date)) ||
       !new Date(date).toISOString().startsWith(date)) return '日期错误'
    if(!categories.value.includes(r.category)) return '类型未匹配'
    const amount=Math.round(Number(r.amount)*100)
    if(!/^\d+(\.\d{1,2})?$/.test(r.amount) || amount<=0 || !Number.isSafeInteger(amount)) return '金额错误'
    if (mobile.value && amountMax.value && amount>Math.round(Number(amountMax.value)*100)) return '金额超过单笔上限'
    const key=JSON.stringify([date,r.category,r.source_note?.trim(),amount])
    if(seen.has(key)) return '重复'
    seen.add(key)
    count++;total+=amount
    return ''
  })
  return {errors,count,total}
})
function paste(event) {
  const text=event.clipboardData?.getData('text/plain')
  const target=event.target.closest('tr[data-index]')
  if(!target || !text?.includes('\t')) return
  event.preventDefault()
  const offset=Number(target.dataset.index)
  const rows=text.trimEnd().split(/\r?\n/).map(line=>line.split('\t').map(x=>x.trim()))
  if(rows.length+offset>limit.value || rows.some(r=>r.length<4 || r.length>5))
    return ElMessage.warning('请按表头顺序粘贴 4 至 5 列，并检查行数限制')
  form.records.splice(offset,rows.length,...rows.map(([occurred_on,category,source_note,amount,remark=''])=>
    ({occurred_on,category,source_note,amount,remark})))
}
async function down(i,column) {
  if(i+1===form.records.length && form.records.length<limit.value) form.records.push(newRecord())
  await nextTick()
  document.querySelectorAll('.entry-grid tbody tr')[i+1]?.querySelectorAll('input')[column]?.focus()
}
async function create(send=false) {
  if(saving.value) return
  if (!createAccountId.value) return ElMessage.warning('请选择入账账户')
  attempted.value=true
  const invalid=stats.value.errors.findIndex(Boolean)
  if (mobile.value && invalid>=0) document.querySelectorAll('.income-line')[invalid]?.scrollIntoView?.({block:'center'})
  if(invalid>=0) return ElMessage.warning(`第 ${invalid+1} 行：${stats.value.errors[invalid]}`)
  saving.value=true
  try {
    const body={ records:form.records, voucher_ids:voucherIds.value }
    if(mobile.value && !editing.value) body.title=form.records[0].category+(form.records.length>1?'等 '+form.records.length+' 笔':'')
    const saved=editing.value
      ? await incomeApi.update(editing.value.id, body)
      : await incomeApi.create({...body,account_id:createAccountId.value,origin_id:originId.value || undefined})
    closeForm()
    originId.value = null
    if(send) await submit(saved)
    else ElMessage.success('已保存，请选择审批流程后提交')
    load()
  } catch (e) {
    const rows = e.details?.errors
    ElMessage.error(rows?.length ? `第 ${rows[0].row} 条：${rows[0].detail}` : errorText(e))
  } finally { saving.value=false }
}

async function importFile({ file }) {
  if (!importAccountId.value) return ElMessage.warning('请先选择入账账户')
  return review.value.open(file, importAccountId.value)
}
const importing = ref(false)
async function importReviewed(file, options) {
  importing.value = true
  try {
    const data = await incomeApi.importFile(file, options.accountId, options)
    const summary = data.import_summary || {}
    importSummary.value=summary
    skipped.value = summary.errors || []
    if (!summary.imported) ElMessage.warning('全部行均被跳过，未创建收入表')
    else ElMessage.success(`导入 ${summary.imported} 行，跳过 ${summary.failed} 行`)
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally {
    importing.value = false
  }
}

async function showDetail(id) {
  try {
    detail.value = await incomeApi.adminDetail(id)
    showDetailDialog.value = true
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function submit(item, selectedFlow = flowId.value) {
  if (submitting.value) return
  if (!selectedFlow) return ElMessage.warning('请选择审批流程')
  submitting.value=true
  try {
    if (item.status === 'WITHDRAWN') await incomeApi.resubmit(item.id, selectedFlow)
    else await incomeApi.submit(item.id, selectedFlow)
    ElMessage.success('已提交审批')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally { submitting.value=false }
}

async function withdraw(id) {
  if (!(await confirmDanger('withdrawIncome'))) return
  try {
    await incomeApi.withdraw(id)
    ElMessage.success('已撤回')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function voidSheet(id) {
  if (!(await confirmDanger('voidIncome'))) return
  try {
    await incomeApi.voidSheet(id)
    ElMessage.success('已作废')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function deleteSheet(id) {
  if (!(await confirmDanger('deleteIncome'))) return
  try {
    await incomeApi.deleteSheet(id)
    ElMessage.success('已删除')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

onMounted(async () => {
  if(route?.query?.action==='create') openCreate()
  if (!mobile.value) load()
  loadLimits()
  try {
    const data = await approvalApi.flows('INCOME')
    flows.value = data.results || data || []
  } catch (e) {
    flows.value = []
  }
})
</script>

<style scoped>
.desktop-buttons { display:contents }
.phone-work .income-line { background:var(--glass); padding:12px }
.phone-work .income-line label { display:grid; gap:5px; min-width:0 }
.phone-work .work-dock .el-button { margin:0; padding-inline:9px }
.phone-work .personal-stack { padding:12px }

.entry-box { overflow:auto; max-height:50vh }
.entry-grid { min-width:870px; width:100%; border-collapse:collapse; table-layout:fixed }
.entry-grid th,.entry-grid td { padding:7px; border:1px solid var(--line); text-align:left }
.entry-grid th { background:var(--surface); position:sticky; top:0; z-index:1 }
.entry-grid th:first-child { width:48px }
.entry-grid th:nth-child(2) { width:160px }
.entry-grid th:nth-child(3) { width:190px }
.entry-grid th:nth-child(7) { width:92px }
.entry-grid th:last-child { width:78px }
.entry-grid input { width:100%; min-width:0; color:var(--text); background:transparent; font:inherit; border:0; padding:6px 0 }
.entry-grid td:focus-within { outline:2px solid var(--accent); outline-offset:-2px }
.invalid { color:var(--danger) }
.income-entry { display: grid; gap: 12px; }
.income-guide { display: grid; gap: 4px; padding-top: 10px; border-top: 1px solid var(--line); }
.income-guide p { margin: 0; }
.income-record-layout { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 10px 16px; }
.income-record-summary { display: grid; gap: 4px; min-width: 0; }
.income-record-main, .income-record-meta, .income-record-actions { gap: 4px 8px; }
.income-record-meta { overflow-wrap: anywhere; }
.income-amount { font-size: 16px; font-variant-numeric: tabular-nums; }
.income-entry :deep(.el-button + .el-button), .income-record-actions :deep(.el-button + .el-button) { margin-left: 0; }
@media (max-width: 767.98px) {
  .income-record-layout { grid-template-columns: minmax(0, 1fr); }
  .income-toolbar > :deep(.el-select), .income-toolbar > :deep(.account-select) { max-width: 100%; }
}
</style>
