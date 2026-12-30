<template>
  <div v-if="auth.isCommittee" class="page business-page">
    <WorkNav v-if="!mobile" />
    <nav v-else class="quick mobile-shortcuts" aria-label="委员快捷入口">
      <router-link v-for="[title,path,icon] in entries" :key="path" :to="path"><BusinessArt :name="icon" />{{ title }}</router-link>
    </nav>
    <PageHead v-if="!mobile" title="我的工作台"><el-button :loading="loading" @click="refresh">刷新</el-button></PageHead>
    <div v-if="!mobile" class="metrics">
      <router-link v-for="(card,i) in cards" :key="card[0]" :to="card[1]" class="card metric">
        <BusinessArt :name="card[2]" />
        <div>{{ card[0] }}<strong>{{ data[i]?.count ?? '—' }}</strong></div>
      </router-link>
    </div>
    <div v-if="mobile" class="community-line"><small>待我审批 {{ data[0]?.count ?? '—' }} · 待核销 {{ data[2]?.count ?? '—' }}</small><el-button link :loading="loading" @click="refresh">刷新</el-button></div>
    <div class="work-columns">
      <section class="card">
        <div class="community-line"><h2>待我审批</h2><router-link class="link" to="/tasks">全部审批 ›</router-link></div>
        <p v-if="!loading && !data[0]" role="alert">待办加载失败，请刷新重试</p>
        <el-empty v-if="data[0]?.count===0" description="当前没有待办" />
        <router-link v-for="task in data[0]?.results" :key="task.instance_id" class="work-row"
                     :to="{path:'/tasks',query:{id:task.instance_id}}">
          <UiIcon name="task" />
          <span><b>{{ task.subject_title }}</b><small>{{ task.submitter?.display_name || task.submitter_label }} · {{ formatDateTime(task.submitted_at) }}</small></span>
          <el-tag v-if="task.category">{{ task.category }}</el-tag>
          <b v-if="task.amount!=null">¥{{ task.amount }}</b> ›
        </router-link>
      </section>
      <div class="personal-stack">
        <section v-if="!mobile" class="card">
          <h2>快捷办理</h2>
          <div class="quick">
            <router-link v-for="entry in shortcuts" :key="entry[0]" :to="entry[1]"><BusinessArt :name="entry[2]" />{{ entry[0] }}</router-link>
          </div>
        </section>
        <section class="card">
          <div class="community-line"><h2>办理动态</h2><router-link class="link" to="/tasks?view=handled">已处理 ›</router-link></div>
          <p v-if="!loading && !data[4]">办理动态加载失败</p>
          <p v-if="data[4]?.count===0" class="muted">暂无处理记录</p>
          <router-link v-for="task in data[4]?.results" :key="task.instance_id" class="work-row"
                       :to="{path:'/tasks',query:{id:task.instance_id,view:'handled'}}">
            <span>{{ task.subject_title }}<small>{{ task.my_action==='APPROVE'?'已同意':'已拒绝' }} · {{ formatDateTime(task.my_acted_at) }}</small></span>
          </router-link>
        </section>
      </div>
    </div>
  </div>
  <el-empty v-else description="仅业委会成员可使用工作台" />
</template>
<script setup>
import BusinessArt from './parts/BusinessArt.vue'
import { ref, watch, inject } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { approvalApi, claimApi, incomeApi } from '@/shared/api'
import { formatDateTime } from '@/shared/format'
import PageHead from '@/shared/PageHead.vue'
import WorkNav from './parts/WorkNav.vue'
import UiIcon from './UiIcon.vue'
const auth = useAuthStore()
const mobile = inject('mobileWork',ref(false))
const entries = [['审批中心','/tasks','desk-approval'],['收入管理','/income','desk-income'],['报销与备用金','/claims','desk-claim'],['历史支出导入','/historical-expenses','desk-upload']]
const cards = [['待我审批','/tasks','desk-approval'],['我的申请','/claims','desk-claim'],['待核销','/claims?action=settle','settle'],['收入表','/income','desk-income']]
const shortcuts = [['发起报销','/claims?action=create','desk-claim'],['申请备用金','/claims?action=create&type=ADVANCE','desk-claim'],
  ['备用金核销','/claims?action=settle','settle'],['录入收入','/income?action=create','desk-income']]
const data = ref([]), loading = ref(false)
async function refresh() {
  if (loading.value || !auth.isCommittee) return
  loading.value=true
  const requests = await Promise.allSettled([
    approvalApi.tasks('',{view:'todo',summary:1,page_size:5}),
    claimApi.list({scope:'mine',page_size:1}),
    claimApi.list({scope:'mine',type:'ADVANCE',status:'APPROVED',unsettled:1,page_size:1}),
    incomeApi.adminList({page_size:1}), approvalApi.tasks('',{view:'handled',page_size:3})
  ])
  data.value=requests.map(r=>r.value)
  loading.value=false
}
watch(()=>auth.isCommittee,refresh,{immediate:true})
</script>
<style scoped>
.metrics,.work-columns,.quick{display:grid;gap:16px;grid-template-columns:repeat(4,minmax(0,1fr))}
.work-columns{grid-template-columns:minmax(0,1.9fr) minmax(300px,1fr);align-items:start}
.metric,.work-row,.quick a{text-decoration:none;color:var(--text)}
.metric{display:flex;align-items:center;gap:12px;overflow:hidden;min-width:0;padding:clamp(12px,1.5vw,22px);background:linear-gradient(115deg,var(--surface),color-mix(in srgb,var(--tone) 12%,var(--surface)));--tone:var(--accent);transition:transform .2s}
.metric:nth-child(2){--tone:var(--accent-2)}.metric:nth-child(3){--tone:var(--warning)}.metric:nth-child(4){--tone:var(--success)}
.metric strong{display:block;font-size:34px;font-variant-numeric:tabular-nums}
.metric .business-art{width:clamp(37px,4vw,54px);height:52px}
.quick .business-art{width:30px;height:30px}
.metric div{overflow-wrap:anywhere}
.metric:hover{transform:translateY(-3px)}
.quick{grid-template-columns:1fr 1fr;margin-top:12px}
.quick a{display:flex;align-items:center;justify-content:center;gap:8px;background:var(--glass);border-radius:var(--radius-sm);padding:16px 4px}
.work-row{display:flex;align-items:center;gap:12px;padding:20px 0;border-bottom:1px solid var(--line)}
.work-row span:first-of-type{flex:1;min-width:0;overflow-wrap:anywhere}
.work-row small{display:block;margin-top:6px;color:var(--muted)}
.work-row:hover,.quick a:hover,.work-row .ui-icon{color:var(--accent-text)}
h2{font-size:18px;margin:0}
@media(max-width:1080px){.work-columns{grid-template-columns:1fr}.metrics{grid-template-columns:1fr 1fr}}
@media(max-width:600px){.metrics,.quick{gap:8px}.metric,.quick a{gap:6px;font-size:13px}.metric strong{font-size:24px}.quick .business-art{width:24px}.work-row{flex-wrap:wrap}}
.mobile-shortcuts { margin:0 0 12px }
.mobile-shortcuts a { background:var(--panel-bg); border:1px solid var(--panel-edge); box-shadow:var(--panel-shadow) }
@media(max-width:767.98px) { .work-row { overflow-wrap:anywhere; flex-wrap:wrap; gap:8px } .work-row span:first-of-type { flex-basis:80% } }
</style>
