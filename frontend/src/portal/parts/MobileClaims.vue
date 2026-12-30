<template>
  <div class="phone-work">
    <template v-if="auth.isCommittee">
      <section v-if="due.length" class="card stack work-hero">
        <WorkScene />
        <BusinessArt name="wallet" />
        <strong>我的待核销备用金</strong>
        <span class="amount">¥{{ amount }}</span>
        <small>{{ due.length }} 笔待核销 · 最近到期 {{ due[0].expected_settle_on || '未设置' }}</small>
        <router-link :to="settle(due[0])">去核销 ›</router-link>
      </section>
      <el-button v-if="dueError" @click="loadDue">待核销数据加载失败 · 重试</el-button>
      <div class="work-actions">
        <router-link v-for="entry in entries" :key="entry[0]" class="card stack" :to="'/claims?action=create&type='+entry[0]">
          <BusinessArt :name="entry[1]" />
          <strong>{{ entry[2] }}</strong><small>{{ entry[3] }}</small>
        </router-link>
      </div>
    </template>
    <p v-else-if="auth.me">需要业委会成员身份才能发起报销与备用金申请。</p>
    <div class="pair"><h2>我的申请</h2><router-link v-if="auth.isCommittee" to="/tasks">审批中心 ›</router-link></div>
    <nav class="work-chips" aria-label="申请类型">
      <button v-for="(label,key) in kinds" :key="key" :aria-pressed="kind===key" @click="kind=key">{{ label }}</button>
    </nav>
    <article v-for="r in rows" :key="r.id" class="card stack">
      <button class="record stack" @click="open(r.id)">
        <span class="pair"><strong>{{ r.reason || kinds[r.type] }}</strong><el-tag v-if="isDue(r)">待核销</el-tag><StatusTag v-else :status="r.status" /></span>
        <small>{{ formatDateTime(r.created_at) }} · {{ kinds[r.type] }}</small>
        <span class="pair"><b class="amount">{{ display(r) }}</b><small>{{ r.category }} · {{ r.account_name || '默认账户' }} ›</small></span>
      </button>
      <div v-if="auth.isCommittee && isDue(r)" class="pair">
        <small>{{ r.expected_settle_on }} 前核销</small><router-link :to="settle(r)">去核销 ›</router-link>
      </div>
    </article>
    <WorkListEnd :count="rows.length" :total="total" :loading="loading" :error="error" empty="暂无申请" @load="load" />
    <el-dialog v-model="visible" fullscreen class="work-dialog" title="申请详情">
      <div class="phone-work">
        <div v-if="detailError" role="alert">{{ detailError }} <el-button @click="open(selected)">重试</el-button></div>
        <p v-else-if="!detail">正在加载申请…</p>
        <template v-else>
          <div class="pair"><h2>{{ kinds[detail.type] }}</h2><StatusTag :status="detail.status" /></div>
          <strong class="amount">{{ display(detail) }}</strong>
          <section class="card stack">
            <b>{{ detail.category }} · {{ detail.account_name || '默认账户' }}</b>
            <span>事由　{{ detail.reason }}</span>
            <ActivityContent v-if="detail.attachments?.length" title="申请凭证" :files="detail.attachments" text="点击附件预览" />
            <span v-if="detail.expected_usage">用途　{{ detail.expected_usage }}</span>
            <span v-if="detail.occurred_on">费用发生日期　{{ detail.occurred_on }}</span>
            <span v-if="detail.expected_settle_on">预计核销　{{ detail.expected_settle_on }}</span>
            <small v-if="detail.origin_id">重新发起自 #{{ detail.origin_id }}</small>
            <small v-if="detail.reopened_by_id">已由 #{{ detail.reopened_by_id }} 重新发起</small>
          </section>
          <router-link v-if="detail.approval_instance_id" :to="{path:'/tasks',query:{id:detail.approval_instance_id,readonly:1}}">审批过程 ›</router-link>
          <div class="work-actions">
            <el-button @click="visible=false">返回列表</el-button>
            <el-button v-if="detail.status==='PENDING'" type="danger" plain @click="$emit('withdraw',detail.id)">撤回申请</el-button>
            <router-link v-else-if="auth.isCommittee && isDue(detail)" :to="settle(detail)">去核销 ›</router-link>
            <el-button v-else-if="auth.isCommittee && detail.status==='REJECTED' && detail.type!=='SETTLEMENT' && !detail.reopened_by_id" type="primary" @click="$emit('reissue',detail)">重新发起</el-button>
          </div>
        </template>
      </div>
    </el-dialog>
  </div>
</template>
<script setup>
import { computed,ref,watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { claimApi } from '@/shared/api'
import { errorText,formatDateTime } from '@/shared/format'
import ActivityContent from './ActivityContent.vue'
import StatusTag from '../StatusTag.vue'
import WorkScene from './WorkScene.vue'
import BusinessArt from './BusinessArt.vue'
import WorkListEnd from './WorkListEnd.vue'
import { useWorkRows } from './useWorkRows'
import './mobileWork.css'
const props = defineProps({ unsettled:Function })
defineEmits(['withdraw','reissue'])
const auth = useAuthStore()
const entries = [['REIMBURSEMENT','desk-approval','我要报销','已垫付，凭票报销'],['ADVANCE','desk-claim','预借备用金','先借款，事后核销']]
const kinds = {'':'全部',REIMBURSEMENT:'报销',ADVANCE:'备用金',SETTLEMENT:'核销'}
const kind = ref('')
const params = computed(()=>({scope:'mine',...(kind.value?{type:kind.value}:{})}))
const { rows,total,loading,error,load } = useWorkRows(params,claimApi.list)
const due = ref([]), dueError = ref(false)
const amount = computed(()=>(due.value.reduce((sum,r)=>sum+Math.round(Number(r.amount)*100),0)/100).toFixed(2))
const settle = r => ({path:'/claims',query:{action:'settle',id:r.id}})
const isDue = r => r.type==='ADVANCE' && r.status==='APPROVED' && !r.settlement_id
const display = r => r.type!=='SETTLEMENT' ? '¥'+r.amount : Number(r.amount)===0?'无需补退':(Number(r.amount)<0?'退回':'补发')+' ¥'+Math.abs(Number(r.amount)).toFixed(2)
async function loadDue() {
  dueError.value=false
  if (!auth.isCommittee) return
  try {
    due.value=(await props.unsettled('ADVANCE')).filter(r=>!r.settlement_id)
      .sort((a,b)=>(a.expected_settle_on || '9999').localeCompare(b.expected_settle_on || '9999'))
  } catch { dueError.value=true }
}
watch(()=>auth.isCommittee,loadDue,{immediate:true})
const visible=ref(false), selected=ref(null), detail=ref(null), detailError=ref('')
async function open(id) {
  selected.value=id
  visible.value=true
  detail.value=null
  detailError.value=''
  try {
    const data=await claimApi.detail(id)
    if (selected.value===id) detail.value=data
  } catch(e) { if(selected.value===id) detailError.value=errorText(e) }
}
defineExpose({ refresh(){ visible.value=false; load(); loadDue() } })
</script>
<style scoped>
.business-art { width:36px; height:36px }
.record { background:none; color:inherit; border:0; text-align:left; font:inherit; cursor:pointer; padding:0 }
</style>
