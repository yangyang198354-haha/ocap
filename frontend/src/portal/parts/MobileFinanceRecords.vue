<template>
  <div class="phone-work">
    <section class="card stack work-hero">
      <WorkScene />
      <BusinessArt :name="expense?'upload':'income'" />
      <template v-if="expense">
        <h2>补录历史支出</h2>
        <small>先核对数据，审批通过后入账</small>
        <el-button type="primary" @click="choosing=true">＋ 选择文件导入</el-button>
      </template>
      <template v-else>
        <span>{{ month || '累计' }} 已入账收入</span>
        <strong class="amount">{{ summary?.amount!=null?'¥'+summary.amount:'—' }}</strong>
        <small>{{ summary?.pending ?? '—' }} 笔审批中 · {{ summary?.drafts ?? '—' }} 份草稿</small>
      </template>
    </section>
    <div v-if="expense" class="pair">
      <small>下载导入模板</small><span><el-button link @click="$emit('template','xlsx')">↓ Excel</el-button>
      <el-button link @click="$emit('template','csv')">↓ CSV</el-button></span>
    </div>
    <div v-else class="work-actions">
      <el-button type="primary" @click="$emit('create')">＋ 新增收入</el-button>
      <el-button @click="choosing=true">批量导入</el-button>
    </div>
    <section v-if="choosing" class="card stack">
      <div class="pair"><b>1 选择文件</b><el-button link @click="choosing=false">收起</el-button></div>
      <small>支持 Excel 和 CSV，预检后核对有效、重复和错误行。</small>
      <label>入账账户<AccountSelect v-model="account" /></label>
      <label v-if="expense">审批流程
        <el-select v-model="flow" placeholder="选择审批流程">
          <el-option v-for="f in flows" :key="f.id" :label="f.name" :value="f.id" />
        </el-select>
      </label>
      <div class="pair">
        <el-upload :show-file-list="false" :http-request="upload" accept=".csv,.xlsx" :disabled="importing || !account || (expense && !flow)">
          <el-button type="primary" :loading="importing" :disabled="!account || (expense && !flow)">选择文件并预检</el-button>
        </el-upload>
        <el-button v-if="!expense" link @click="$emit('template','xlsx')">下载模板</el-button>
      </div>
    </section>
    <slot name="result" />
    <div class="pair">
      <h2>{{ expense?'导入记录':'收入记录' }}</h2>
      <el-select v-model="accountFilter" clearable placeholder="全部账户" style="width:55%" aria-label="筛选账户">
        <el-option v-for="a in accounts" :key="a.id" :label="a.name" :value="a.id" />
      </el-select>
    </div>
    <el-button v-if="accountError" @click="loadAccounts">账户列表加载失败 · 重试</el-button>
    <template v-if="!expense">
      <div class="pair">
        <input type="month" v-model="month" aria-label="选择月份" style="width:65%">
        <el-button link @click="month=''">全部月份</el-button>
      </div>
      <nav class="work-chips" aria-label="收入状态">
        <button v-for="(label,key) in states" :key="key" :aria-pressed="status===key" @click="status=key">{{ label }}</button>
      </nav>
    </template>
    <article v-for="r in rows" :key="r.id" class="card stack">
      <button class="stack record" @click="$emit('detail',r)">
        <span class="pair"><strong>{{ r.title || r.file_name || r.filename || '收入表 #'+r.id }}</strong>
          <el-tag>{{ expense ? expenseState(r.status) : states[r.status] }}</el-tag>
        </span>
        <span class="pair"><b class="amount">¥{{ r.total_amount }}</b><small>{{ r.account_name || '默认账户' }} ›</small></span>
        <small>{{ formatDateTime(r.effective_at || r.created_at) }} · {{ expense ? r.imported_by_label : r.source==='IMPORT'?'批量导入':'手工录入' }}</small>
        <span v-if="expense" class="pair"><small>有效 {{ r.imported_rows }}</small><small>重复 {{ r.skipped_rows }}</small><small>错误 {{ r.failed_rows }}</small></span>
      </button>
      <slot name="actions" :item="r" />
    </article>
    <WorkListEnd :loading="loading" :error="error" :count="rows.length" :total="total" @load="load" />
  </div>
</template>
<script setup>
import { computed,ref,onMounted } from 'vue'
import { accountApi,historicalExpenseApi,incomeApi } from '@/shared/api'
import { formatDateTime } from '@/shared/format'
import AccountSelect from '@/shared/AccountSelect.vue'
import WorkScene from './WorkScene.vue'
import BusinessArt from './BusinessArt.vue'
import WorkListEnd from './WorkListEnd.vue'
import { useWorkRows } from './useWorkRows'
import './mobileWork.css'
const props=defineProps({expense:Boolean,flows:Array,upload:Function,importing:Boolean,expenseState:Function})
defineEmits(['detail','create','template'])
const account=defineModel('account')
const flow=defineModel('flow')
const month=ref(''),status=ref(''),choosing=ref(false),accounts=ref([]),accountFilter=ref(null)
const states={'':'全部',DRAFT:'草稿',PENDING:'审批中',EFFECTIVE:'已入账',REJECTED:'已拒绝',WITHDRAWN:'已撤回',VOID:'已作废'}
const params=computed(()=>({
  ...(accountFilter.value?{account_id:accountFilter.value}:{}),
  ...(!props.expense?{summary:1,...(month.value?{month:month.value}:{}),...(status.value?{status:status.value}:{})}:{})
}))
const { rows,total,summary,error,loading,load }=useWorkRows(params,props.expense?historicalExpenseApi.batches:incomeApi.adminList)
const accountError=ref(false)
async function loadAccounts(){
  accountError.value=false
  try {
    const data=await accountApi.summary({status:'ENABLED',recent:0})
    accounts.value=data.accounts || []
  } catch { accountError.value=true }
}
onMounted(loadAccounts)
defineExpose({ refresh(){ choosing.value=false; return load() } })
</script>
<style scoped>
.record { background:none; color:inherit; border:0; text-align:left; font:inherit; cursor:pointer; padding:0 }
.work-hero .el-button { justify-self:start }
</style>
