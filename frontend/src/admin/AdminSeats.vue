<template>
  <div class="page registry-page">
    <PageHead title="业委会角色">
      <el-button @click="settings.open()" :disabled="!ready"><UiIcon name="settings" />人数与任期</el-button>
      <el-button type="primary" @click="drawer.open()" :disabled="!ready">登记任职信息</el-button>
    </PageHead>
    <div ref="panel" class="card registry-panel">
      <div v-if="configError" class="feedback" role="alert">{{ configError }} <el-button @click="loadConfig">重试加载配置</el-button></div>
      <div v-else class="capacities" role="group" aria-label="全局名额，含待绑定及待生效，点击按职位筛选">
        <button v-for="p in positions" :key="p.value" :aria-pressed="query.position === p.value"
                :class="{ over: config.occupied?.[p.value] > config[p.cap] && config[p.cap] != null }"
                @click="filters.position(p.value)">
          <span>{{ p.label }} <span><strong>{{ config.occupied?.[p.value] ?? '—' }}</strong> / {{ config[p.cap] ?? '—' }}</span></span>
          <i><i :style="{width: fill(p) + '%'}" /></i>
          <small>{{ config[p.months] ? config[p.months] + ' 个月' : '任期未配置' }} <b>{{ capacity(config,p) }}</b></small>
        </button>
      </div>
      <div v-if="hint && hint.pending_bind > 0" class="seat-hint" :class="{ risk: hint.can_pass === false }">
        <div><strong>{{ hint.can_pass === false ? '当前半数以上同意决议无法通过' : '表决提醒' }}</strong>
          · 任期内 {{ hint.pending_bind }} 人未绑定（含冲突），按{{ hint.mode === 'CONFIGURED_CAP' ? '配置人数' : '任期内席位' }}
          {{ hint.denominator }} 人计算，至少需 {{ hint.need_agree }} 票同意。不含业主代表。
        </div>
        <button @click="showVoting">查看相关人员 ›</button>
      </div>
      <div class="overview">
        <div class="quality" role="group" aria-label="任职筛选">
          <button v-for="[id,label] in tabs" :key="id" :aria-pressed="scope === id" @click="switchTo(id)">
            {{ label }} <b>{{ counts[id] ?? '—' }}</b>
          </button>
        </div>
        <div v-if="!mobile" class="modes" role="group" aria-label="列表视图">
          <button :aria-pressed="!audit" @click="setMode(false)"><UiIcon name="menu" />简明</button>
          <button :aria-pressed="audit" @click="setMode(true)"><UiIcon name="clipboard" />逐列核对</button>
        </div>
      </div>
      <SeatFilters ref="filters" :ended="ended" @search="search" />
      <div v-if="scope === 'voting'" class="context">仅看影响表决的未绑定人员 <button @click="switchTo('active')">退出筛选 ×</button></div>
      <div v-if="scope === 'expiring'" class="context">显示今天至未来 30 天内到期的任职</div>
      <div v-if="failure" class="feedback" role="alert">{{ failure }} <el-button @click="load">重试</el-button></div>
      <div v-else v-loading="loading" :aria-busy="loading">
        <div v-if="!rows.length" class="feedback">
          <template v-if="!loading">{{ ended ? '暂无历史记录' : '暂无符合条件的任职' }}
            <el-button link type="primary" @click="reset">重置筛选</el-button>
          </template>
        </div>
        <template v-else-if="mobile">
          <article v-for="row in rows" :key="row.id">
            <header><SeatPerson :row="row" /><strong>{{ POSITION_LABELS[row.position] }}</strong></header>
            <div class="phone">{{ contact(row) }}</div>
            <div>{{ address(row) }} <small>{{ unitInfo(row) }}</small></div>
            <div>{{ row.term_start }} 至 {{ row.term_end }} <small>{{ termLabel(row,today) }}</small></div>
            <footer class="actions">
              <small v-if="ended">实际结束 · {{ endDate(row) }}</small>
              <SeatBinding v-else :row="row" />
              <button class="edit" @click="drawer.open(row)">{{ ended ? '详情' : '管理' }}</button>
            </footer>
          </article>
        </template>
        <div v-else class="registry-scroll">
          <el-table :key="audit + '-' + ended" :data="rows" class="seat-table" :class="{audit,ended}" row-key="id">
            <el-table-column :label="audit ? '昵称' : '任职人员'" min-width="145">
              <template #default="{row}"><SeatPerson :row="row" :audit="audit" /></template>
            </el-table-column>
            <el-table-column v-if="audit" label="姓名" min-width="80">
              <template #default="{row}">{{ realName(row) || '—' }}</template>
            </el-table-column>
            <el-table-column label="联系电话" min-width="128">
              <template #default="{row}"><span class="phone">{{ contact(row) }}</span></template>
            </el-table-column>
            <el-table-column :label="audit ? '专有部分坐落' : '专有部分'" min-width="187">
              <template #default="{row}">{{ address(row) }}<small v-if="!audit">{{ unitInfo(row) }}</small></template>
            </el-table-column>
            <el-table-column v-if="audit" label="楼栋" prop="holder_detail.building" min-width="70" />
            <el-table-column v-if="audit" label="单元" prop="holder_detail.unit_no" min-width="65" />
            <el-table-column v-if="audit" label="楼层" prop="holder_detail.floor" min-width="65" />
            <el-table-column v-if="audit" label="房号" prop="holder_detail.room" min-width="76" />
            <el-table-column v-if="audit" label="专有部分类型" prop="holder_detail.unit_type" min-width="110" />
            <el-table-column v-if="audit" label="面积" min-width="92">
              <template #default="{row}">{{ row.holder_detail?.area ? row.holder_detail.area + ' ㎡' : '—' }}</template>
            </el-table-column>
            <el-table-column label="职位" min-width="86">
              <template #default="{row}"><strong>{{ POSITION_LABELS[row.position] }}</strong></template>
            </el-table-column>
            <el-table-column :label="audit ? '状态' : ended ? '结束原因' : '账号绑定'" min-width="134">
              <template #default="{row}">
                <template v-if="ended && !audit">{{ reason(row) }}<small>实际结束 {{ endDate(row) }}</small></template>
                <template v-else><SeatBinding :row="row" /><small v-if="audit">{{ ended ? statusLabel('seat',row.status) : termLabel(row,today) }}</small></template>
              </template>
            </el-table-column>
            <el-table-column :label="audit ? '任期开始' : ended ? '原定任期' : '任期'" min-width="152">
              <template #default="{row}">
                <span class="date">{{ row.term_start }}</span><template v-if="!audit"> <span class="date">至 {{ row.term_end }}</span>
                  <small v-if="row.status === 'ACTIVE'" :class="{attention: row.effective === false || expiring(row,today)}">{{ termLabel(row,today) }}</small>
                </template>
              </template>
            </el-table-column>
            <el-table-column v-if="audit" label="任期结束" prop="term_end" min-width="114" />
            <el-table-column v-if="audit && ended" label="结束原因" min-width="144">
              <template #default="{row}">{{ reason(row) }}</template>
            </el-table-column>
            <el-table-column v-if="audit && ended" label="实际结束" min-width="116">
              <template #default="{row}">{{ endDate(row) }}</template>
            </el-table-column>
            <el-table-column label="操作" align="right" min-width="86" fixed="right">
              <template #default="{row}"><div class="actions">
                <button class="edit" @click="drawer.open(row)">{{ ended ? '详情' : '管理' }}</button>
              </div></template>
            </el-table-column>
          </el-table>
        </div>
        <PagerBar v-if="!loading || rows.length" :key="scope" :total="total" :page="pager.page" :page-size="pager.size" sizable @change="go" @update:page-size="resize" />
      </div>
    </div>
    <SeatDrawer ref="drawer" :config="config" :today="today" @changed="refresh" @reload="loadConfig" />
    <SeatConfigDrawer ref="settings" :config="config" @changed="refresh" />
  </div>
</template>
<script setup>
import { computed, onMounted, onBeforeUnmount, reactive, ref } from 'vue'
import PageHead from '@/shared/PageHead.vue'
import UiIcon from '@/portal/UiIcon.vue'
import PagerBar from '@/shared/PagerBar.vue'
import { admin } from '@/shared/api'
import { errorText } from '@/shared/format'
import { POSITION_LABELS, statusLabel } from '@/shared/labels'
import SeatBinding from './SeatBinding.vue'
import SeatFilters from './SeatFilters.vue'
import SeatPerson from './SeatPerson.vue'
import SeatDrawer from './SeatDrawer.vue'
import SeatConfigDrawer from './SeatConfigDrawer.vue'
import { positions, realName, address, contact, unitInfo, termLabel, expiring, reason, capacity, endDate } from './seats'

const tabs = [['active','当前任职'], ['pending','待绑定'], ['conflict','绑定冲突'], ['future','待生效'], ['expiring','即将到期'], ['ended','历史记录']]
const filters = ref(), panel = ref(), drawer = ref(), settings = ref()
const config = ref({}), ready = ref(false), configError = ref('')
const hint = computed(() => config.value.half_majority_hint)
const scope = ref('active'), query = ref({}), counts = ref({}), today = ref('')
const rows = ref([]), total = ref(0), loading = ref(true), failure = ref('')
const ended = computed(() => scope.value === 'ended')
const currentScope = ref('active')
const current = reactive({ page:1, size:20 }), history = reactive({ page:1, size:20 })
const pager = computed(() => ended.value ? history : current)
const mobile = ref(false), audit = ref(false)
const modeKey = 'admin.seats.audit'
let observer, requestId = 0, configId = 0
function setMode(value) {
  audit.value = value
  try { localStorage.setItem(modeKey, String(value)) } catch { /* 禁止本地存储时仅本次生效 */ }
}
function fill(p) {
  const used = config.value.occupied?.[p.value] || 0
  const cap = config.value[p.cap]
  return cap ? Math.min(100, 100 * used / cap) : cap === 0 && used ? 100 : 0
}
async function loadConfig() {
  const id = ++configId
  configError.value = ''
  try {
    const data = await admin.committeeConfig()
    if (id === configId) { config.value = data || {}; ready.value = true }
  } catch (e) {
    if (id === configId) { configError.value = errorText(e); config.value = {}; ready.value = false }
  }
}
async function load() {
  const id = ++requestId
  const { page, size } = pager.value
  loading.value = true
  failure.value = ''
  try {
    const data = await admin.seats({ ...query.value, bucket: ended.value ? 'ended' : 'active',
      scope: ended.value ? 'active' : scope.value, page, page_size: size })
    if (id !== requestId) return
    total.value = data.count
    counts.value = data.counts || { active: data.count, ended: data.ended_count }
    today.value = data.today
    const last = Math.max(1, Math.ceil(data.count / size))
    if (page > last) return go(last)
    rows.value = data.results
  } catch (e) {
    if (id === requestId) failure.value = errorText(e)
  } finally { if (id === requestId) loading.value = false }
}
function go(page) { pager.value.page = page; return load() }
function resize(size) { pager.value.size = size; go(1) }
function switchTo(value) {
  if (value !== 'ended' && currentScope.value !== value) {
    current.page = 1
    currentScope.value = value
  }
  if (ended.value !== (value === 'ended')) { rows.value = []; total.value = 0 }
  scope.value = value
  load()
}
function search(value) {
  if (!ended.value) currentScope.value = scope.value
  query.value = value
  current.page = history.page = 1
  load()
}
function reset() { if (!ended.value) scope.value = 'active'; filters.value.reset() }
function showVoting() { rows.value = []; scope.value = 'voting'; filters.value.reset() }
function refresh() { loadConfig(); load() }
onMounted(() => {
  try { audit.value = localStorage.getItem(modeKey) === 'true' } catch { /* 默认精简 */ }
  refresh()
  if (typeof ResizeObserver === 'undefined') return
  observer = new ResizeObserver(([entry]) => { mobile.value = entry.contentRect.width < 920 })
  observer.observe(panel.value)
})
onBeforeUnmount(() => observer?.disconnect())
</script>
<style scoped src="./registryList.css"></style>
<style scoped>
.capacities { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); border-bottom:var(--edge); }
.capacities button:not(.el-button) { padding:14px var(--pad); text-align:left; border-right:var(--edge); color:var(--text); }
.capacities button:last-child { border:0; }
.capacities button:hover,.capacities button[aria-pressed=true] { background:var(--tint); }
.capacities button > span,.capacities small { display:flex; justify-content:space-between; align-items:baseline; }
.capacities strong { font-size:22px; }
.capacities span span,.capacities small { color:var(--muted); font-size:12px; font-weight:400; }
.capacities strong { color:var(--text); }
.capacities i { display:block; height:5px; border-radius:8px; background:var(--line); margin:9px 0; }
.capacities i i { background:var(--accent); }
.capacities .over i i { background:var(--danger); }
.over b { color:var(--danger); }
.seat-hint { display:flex; align-items:center; justify-content:space-between; padding:6px var(--pad); gap:10px; color:var(--warning); background:var(--warning-bg); font-size:13px; line-height:1.6; }
.risk.seat-hint { color:var(--danger); background:var(--danger-bg); }
.seat-hint button:not(.el-button) { color:inherit; flex:none; font-size:13px; }
.quality { gap:clamp(10px,1.5cqi,24px); }
.context { padding:0 var(--pad) 12px; color:var(--accent-text); font-size:13px; }
.registry-scroll .audit { min-width:1590px; }
.registry-scroll .audit.ended { min-width:1850px; }
.seat-table :deep(.cell) { line-height:1.6; padding-inline:9px; overflow-wrap:anywhere; word-break:normal; }
.seat-table small,article small { color:var(--muted); font-size:12px; }
.seat-table small { display:block; }
.seat-table .attention { color:var(--warning); }
.date { display:inline-block; white-space:nowrap; margin-right:3px; font-size:13px; }
.phone { white-space:nowrap; font-variant-numeric:tabular-nums; }
article { display:grid; gap:6px; padding:14px var(--pad); border-top:var(--edge); font-size:14px; overflow-wrap:anywhere; }
article header,article footer { display:flex; justify-content:space-between; align-items:center; gap:8px; }
article footer.actions { justify-content:space-between; }
article header strong { flex:none; color:var(--accent-text); }
@container (max-width:970px) {
  .quality button:not(.el-button) { font-size:13px; gap:4px; }
  .quality { gap:10px; }
}
@container (max-width:731px) {
  .quality { grid-template-columns:repeat(3,minmax(0,1fr)); gap:0 6px; }
  .quality button:not(.el-button) { flex-direction:row; min-height:42px; }
  .quality b { font-size:12px; }
  .capacities { grid-template-columns:1fr 1fr; }
  .capacities button:not(.el-button) { padding-block:9px; }
  .capacities button:nth-child(even) { border-right:none; }
  .capacities button:nth-child(-n+2) { border-bottom:var(--edge); }
  .capacities strong { font-size:18px; }
  .capacities i { margin:5px 0; height:4px; }
  .seat-hint { display:block; padding-block:9px; }
  .seat-hint button:not(.el-button) { padding:0; min-height:28px; }
}
@container (max-width:340px) {
  .quality button:not(.el-button) { font-size:12px; }
  .quality b { padding:0 2px; }
}
</style>
