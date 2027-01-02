<template>
  <div class="page registry-page">
    <PageHead title="审批流程">
      <el-button text @click="drawer.rules()"><UiIcon name="doc" />审批规则</el-button>
      <el-button type="primary" :disabled="!ready" @click="drawer.create()">＋ 新建流程</el-button>
    </PageHead>
    <div class="card registry-panel">
      <div class="overview">
        <div class="quality" role="group" aria-label="流程状态">
          <button v-for="[key,label] in tabs" :key="key" :aria-pressed="bucket === key" @click="bucket = key; search()">
            {{ label }} <b>{{ counts[key] ?? '—' }}</b>
          </button>
        </div>
        <div class="modes" role="group" aria-label="流程视图">
          <button :aria-pressed="!audit" @click="setMode(false)"><UiIcon name="menu" />简明</button>
          <button :aria-pressed="audit" @click="setMode(true)"><UiIcon name="clipboard" />逐步核对</button>
        </div>
      </div>
      <div class="filter-grid">
        <div class="quick"><el-input v-model="keyword" clearable maxlength="80" aria-label="搜索流程"
          placeholder="搜索流程名称、步骤或审批人" @keyup.enter="search" @clear="search" /></div>
        <div class="selectors">
          <el-select v-model="scope" clearable placeholder="全部适用范围" aria-label="适用范围" @change="search">
            <el-option v-for="(label,key) in FLOW_SCOPE_TEXT" :key="key" :value="key" :label="label" />
          </el-select>
          <el-select v-model="mode" clearable placeholder="全部审批方式" aria-label="审批方式" @change="search">
            <el-option v-for="(label,key) in APPROVAL_MODE_TEXT" :key="key" :value="key" :label="label" />
          </el-select>
        </div>
        <el-button type="primary" @click="search">搜索</el-button>
        <button class="reset" @click="reset">重置</button>
      </div>
      <div v-if="bucket === 'review'" class="explain">显示未配置审批人、审批资格失效或当前表决人数不足的流程，包含已停用流程。</div>
      <div v-if="failure" class="feedback" role="alert">{{ failure }} <el-button @click="load">重试</el-button></div>
      <div v-else v-loading="loading" :aria-busy="loading" class="list">
        <div v-if="!rows.length" class="feedback">
          <template v-if="!loading">{{ filtered ? '没有符合条件的流程' : '尚未创建审批流程' }}
            <el-button v-if="filtered" link type="primary" @click="reset">清空筛选</el-button>
            <el-button v-else link type="primary" @click="drawer.create()">新建流程</el-button>
          </template>
        </div>
        <table v-else class="flow-table" aria-label="审批流程列表">
          <thead><tr><th>流程名称 / 适用范围</th><th>审批路径</th><th>使用情况</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="row in rows" :key="row.id">
              <td>
                <div class="identity">
                  <div class="symbol" :class="row.scope"><UiIcon :name="icons[row.scope]" /></div>
                  <div><button class="name" @click="drawer.detail(row)">{{ row.name }}</button>
                    <small>{{ FLOW_SCOPE_TEXT[row.scope] }}</small>
                  </div>
                </div>
              </td>
              <td class="path"><FlowPath :flow="row" :expanded="audit" /></td>
              <td class="usage"><b>{{ row.usage_count ? row.usage_count + ' 次引用' : '未使用' }}</b>
                <small>{{ row.pending_count ? row.pending_count + ' 单在办' : '暂无在办' }}</small>
              </td>
              <td class="health">
                <FlowStatus :active="row.is_active" />
                <small v-if="row.problems.length" class="risk" :title="row.problems.join(' ')">
                  {{ voting(row) ? '票数不足' : row.approvers?.some(a => a.eligible === false) ? '资格失效' : '缺少审批人' }}
                </small>
              </td>
              <td><div class="actions"><button class="edit" @click="drawer.detail(row)">管理 ›</button></div></td>
            </tr>
          </tbody>
        </table>
        <PagerBar :total="total" :page="page" :page-size="size" @change="go" @update:page-size="resize" />
      </div>
    </div>
    <FlowDrawer ref="drawer" :members="members" :vote="vote" @changed="load" />
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import PageHead from '@/shared/PageHead.vue'
import PagerBar from '@/shared/PagerBar.vue'
import UiIcon from '@/portal/UiIcon.vue'
import { admin } from '@/shared/api'
import { errorText } from '@/shared/format'
import { APPROVAL_MODE_TEXT, FLOW_SCOPE_TEXT } from '@/shared/labels'
import FlowDrawer from './FlowDrawer.vue'
import FlowPath from './FlowPath.vue'
import FlowStatus from './FlowStatus.vue'
import { issues, normalize, voting } from './flowModel'

const tabs = [['all','全部流程'], ['active','已启用'], ['inactive','已停用'], ['review','待核对']]
const icons = { EXPENSE:'wallet', RESOLUTION:'doc', INCOME:'receipt' }
const keyword = ref(''), scope = ref(''), mode = ref(''), bucket = ref('all')
const filtered = computed(() => keyword.value || scope.value || mode.value || bucket.value !== 'all')
const rows = ref([]), members = ref([]), vote = ref(null), counts = ref({})
const loading = ref(true), ready = ref(false), failure = ref(''), drawer = ref()
const page = ref(1), size = ref(20), total = ref(0), audit = ref(false)
let request = 0
const preference = 'admin.flows.audit'
function setMode(value) {
  audit.value = value
  try { localStorage.setItem(preference, String(value)) } catch { /* 仅本页生效 */ }
}
async function load() {
  const id = ++request
  loading.value = true
  failure.value = ''
  const params = { bucket:bucket.value, page:page.value, page_size:size.value }
  if (keyword.value.trim()) params.q = keyword.value.trim()
  if (scope.value) params.scope = scope.value
  if (mode.value) params.mode = mode.value
  try {
    const data = await admin.flows(params)
    if (id !== request) return
    const last = Math.max(1, Math.ceil(data.count / size.value))
    if (page.value > last) return go(last)
    total.value = data.count
    counts.value = data.counts || { all:data.count }
    members.value = data.members || []
    vote.value = data.voting
    rows.value = data.results.map(normalize).map(row => ({ ...row, problems:issues(row, vote.value) }))
    ready.value = true
  } catch (e) {
    if (id === request) { failure.value = errorText(e); ready.value = false }
  } finally { if (id === request) loading.value = false }
}
function go(n) { page.value = n; return load() }
function search() { return go(1) }
function resize(n) { size.value = n; search() }
function reset() {
  keyword.value = scope.value = mode.value = ''
  bucket.value = 'all'
  search()
}
onMounted(() => {
  try { audit.value = localStorage.getItem(preference) === 'true' } catch { /* 默认简明 */ }
  load()
})
</script>
<style scoped src="./registryList.css"></style>
<style scoped>
.flow-table { width:100%; table-layout:fixed; border-collapse:collapse; color:var(--text); font-size:14px; text-align:left; }
.flow-table tr { border-bottom:var(--edge); }
.flow-table th,.flow-table td { text-align:left; padding:14px 10px; overflow-wrap:anywhere; line-height:1.6; vertical-align:middle; }
.flow-table th { color:var(--accent-text); background:var(--tint); font-size:13px; padding-block:9px; }
.flow-table tr > :first-child { padding-left:var(--pad); width:25%; }
.flow-table tr > :nth-child(3) { width:13%; }
.flow-table tr > :nth-child(4) { width:116px; }
.flow-table tr > :last-child { width:105px; padding-right:var(--pad); text-align:right; }
.flow-table tbody tr:hover { background:var(--glass); }
.selectors { display:contents; }
.flow-table .identity button.name { font-size:15px; font-weight:650; color:var(--text); padding:0; min-height:0; white-space:normal; text-align:left; overflow-wrap:anywhere; }
.flow-table .identity button.name:hover { color:var(--accent-text); }
.flow-table small { display:block; margin-top:4px; color:var(--muted); font-size:12px; }
.flow-table .risk { color:var(--warning); }
.identity { display:flex; align-items:center; gap:12px; }
.symbol { display:grid; place-items:center; flex:none; width:36px; height:36px; border-radius:var(--radius-sm); }
.symbol :deep(.ui-icon) { margin:0; width:20px; height:20px; }
.symbol.EXPENSE { background:var(--success-bg); color:var(--success); }
.symbol.INCOME { background:var(--warning-bg); color:var(--warning); }
.explain { padding:0 var(--pad) 14px; color:var(--muted); font-size:13px; }
@container (max-width:980px) {
  .symbol { display:none; }
  .quality { gap:10px; }
}
@container (max-width:850px) {
  .overview { flex-wrap:wrap; gap:6px; padding-bottom:8px; }
  .quality,.modes { width:100%; justify-content:space-between; }
  .modes button { flex:1; justify-content:center; }
  .filter-grid { grid-template-columns:minmax(0,1fr) minmax(0,1fr) auto auto; gap:6px; }
  .quick { grid-column:1/-1; }
  .filter-grid .el-button { padding-inline:10px; }
  .flow-table,.flow-table tbody { display:block; }
  .flow-table thead { display:none; }
  .flow-table tbody tr { display:grid; grid-template-columns:minmax(0,1fr) auto; padding:16px var(--pad); gap:12px 6px; align-items:center; }
  .flow-table tbody tr > td:nth-child(n) { width:auto; padding:0; min-width:0; }
  .path { grid-row:2; grid-column:1/-1; }
  .flow-table .health { grid-column:2; grid-row:1; text-align:right; }
  .usage { display:flex; gap:8px; align-items:baseline; font-size:13px; flex-wrap:wrap; }
}
@container (max-width:440px) {
  .filter-grid { grid-template-columns:minmax(0,1fr) auto auto; }
  .quick { grid-column:1/2; }
  .selectors { grid-column:1/-1; grid-row:2; display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:6px; }
  .filter-grid :deep(.el-select__placeholder) { font-size:12px; }
}
</style>
