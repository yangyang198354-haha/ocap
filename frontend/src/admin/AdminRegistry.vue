<template>
  <div class="page registry-page">
    <PageHead title="业主清册">
      <el-button @click="showImport = true"><UiIcon name="upload" />批量导入</el-button>
      <el-button type="primary" @click="drawer.show()">＋ 新增<span v-if="!compact">专有部分</span></el-button>
    </PageHead>

    <div ref="panel" class="card registry-panel" :class="{ compact }">
      <div class="overview">
        <div class="quality" role="group" aria-label="资料完整性">
          <button v-for="[key, label] in tabs" :key="key" :aria-pressed="quality === key" @click="quality = key; search()">
            {{ label }} <b>{{ counts[key] ?? '—' }}</b>
          </button>
        </div>
        <div v-if="!compact" class="modes" role="group" aria-label="清册展示方式">
          <button :aria-pressed="!detailed" @click="setMode(false)"><UiIcon name="menu" />简明</button>
          <button :aria-pressed="detailed" @click="setMode(true)"><UiIcon name="clipboard" />逐列核对</button>
        </div>
      </div>

      <div class="filter-grid" :class="{ expanded }">
        <div class="quick">
          <el-dropdown trigger="click" @command="key => quickKey = key">
            <button class="field-button" aria-label="选择搜索字段">{{ quickLabel }} ﹀</button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item v-for="[key, label] in textFields" :key="key" :command="key">{{ label }}</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <el-input :key="quickKey" v-model="quickValue" clearable :aria-label="quickLabel"
                    :placeholder="quickHint" :maxlength="maxLength(quickKey)" @change="search" />
        </div>
        <el-select v-show="!compact || expanded" v-model="filters.building" class="building" filterable clearable
                   placeholder="楼栋" aria-label="楼栋" no-data-text="暂无数据" @change="onBuildingChange">
          <el-option v-for="item in buildingOptions" :key="item" :label="item" :value="item" />
        </el-select>
        <el-select v-show="!compact || expanded" v-model="typeFilter" class="type" clearable placeholder="类型" aria-label="类型"
                   no-data-text="暂无数据" @change="search">
          <el-option label="全部类型" value="" />
          <el-option label="未登记类型" value="UNSET" />
          <el-option v-for="item in UNIT_TYPES" :key="item.value" :label="item.label" :value="item.value" />
        </el-select>
        <el-button class="toggle" :aria-expanded="expanded" @click="expanded = !expanded">
          <UiIcon name="settings" />{{ expanded ? '收起' : '筛选' }}
        </el-button>
        <button class="reset" @click="resetFilters">重置</button>
        <div v-show="expanded" class="advanced">
          <el-select v-if="!unitSkipped" v-model="filters.unit_no" filterable clearable placeholder="单元" aria-label="单元"
                     no-data-text="暂无数据" :disabled="!filters.building" @change="onUnitChange">
            <el-option v-for="item in unitNoOptions" :key="item" :label="item" :value="item" />
          </el-select>
          <span v-else class="muted">未划分单元</span>
          <el-select v-if="!floorSkipped" v-model="filters.floor" filterable clearable placeholder="楼层" aria-label="楼层"
                     no-data-text="暂无数据" :disabled="floorDisabled" @change="search">
            <el-option v-for="item in floorOptions" :key="item" :label="item" :value="item" />
          </el-select>
          <span v-else class="muted">未划分楼层</span>
          <el-input v-for="[key, label] in otherFields" :key="key" v-model="filters[key]" clearable
                    :placeholder="label" :aria-label="label" :maxlength="maxLength(key)"
                    :formatter="key === 'owner_phone' ? digitsOnly : undefined"
                    :parser="key === 'owner_phone' ? digitsOnly : undefined" @change="search" />
        </div>
      </div>
      <div v-if="!expanded && chips.length" class="chips">
        <el-tag v-for="[key, label, value] in chips" :key="key" closable @close="clearField(key)">{{ label }} · {{ value }}</el-tag>
      </div>

      <div v-if="compact || (!detailed && sort.prop)" class="mobile-sort">
        <span class="muted">{{ loading ? '加载中…' : failure ? '加载失败' : '共 ' + total + ' 条' }}</span>
        <el-select aria-label="清册排序" :model-value="sort.prop ? sort.prop + ':' + sort.order : ''" placeholder="默认排序" @change="pickSort">
          <el-option label="默认排序" value="" />
          <template v-for="[prop, label] in sortFields" :key="prop">
            <el-option :value="prop + ':ascending'" :label="label + ' ↑'" />
            <el-option :value="prop + ':descending'" :label="label + ' ↓'" />
          </template>
        </el-select>
      </div>

      <div v-if="failure" class="feedback" role="alert">{{ failure }} <el-button @click="load">重试</el-button></div>
      <div v-else class="registry-scroll" :aria-busy="loading" v-loading="loading">
        <template v-if="compact">
          <div v-if="!items.length && !loading" class="feedback">暂无数据</div>
          <article v-for="row in items" :key="row.id" class="unit-card">
            <div class="unit-top">
              <b>{{ row.specific_part }}</b>
              <span :class="row.unit_type ? 'muted' : 'issue'">{{ row.unit_type_label || '未登记类型' }}</span>
              <span class="muted">{{ row.area ? row.area + ' ㎡' : '面积未登记' }}</span>
            </div>
            <RegistryContacts :owners="row.owners" />
            <div class="actions">
              <button @click="drawer.show(row, true)">详情</button>
              <button class="edit" @click="drawer.show(row)">{{ actionLabel(row) }}</button>
            </div>
          </article>
        </template>
        <el-table v-else :key="detailed" ref="tableRef" :data="items" size="small" empty-text="暂无数据"
                  class="registry-table" :class="{ detailed }" :default-sort="sort" @sort-change="onSort">
          <el-table-column class-name="data-number" prop="specific_part" label="专有部分" min-width="154">
            <template #default="{ row }">
              <div class="address">
                <span v-if="!detailed" class="symbol" :class="row.unit_type">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" aria-hidden="true">
                    <path v-if="row.unit_type === 'PARKING'" d="M4 4H20V20H4ZM10 17V8H13A3 3 0 1 1 13 14H10" />
                    <path v-else-if="row.unit_type === 'SHOP'" d="M3 10 6 4H18L21 10Q19 15 15 11Q12 15 9 11Q5 15 3 10ZM5 13V21H19V13M9 21V16H13V21" />
                    <path v-else d="M3 21H21M5 21V3H15V21M15 9H20V21M8 7H11M8 11H11M8 15H11M9 21V18" />
                  </svg>
                </span>
                <b>{{ row.specific_part }}</b>
              </div>
            </template>
          </el-table-column>
          <template v-if="detailed">
            <el-table-column class-name="data-number" prop="building" label="楼栋" min-width="78" sortable="custom" :sort-orders="SORT_ORDERS" />
            <el-table-column class-name="data-number" prop="unit_no" label="单元" min-width="72" sortable="custom" :sort-orders="SORT_ORDERS" />
            <el-table-column class-name="data-number" prop="floor" label="楼层" min-width="72" sortable="custom" :sort-orders="SORT_ORDERS" />
            <el-table-column class-name="data-number" prop="room" label="房号" min-width="72" sortable="custom" :sort-orders="SORT_ORDERS" />
          </template>
          <el-table-column label="类型" min-width="102">
            <template #default="{ row }"><span :class="{ issue: !row.unit_type }">{{ row.unit_type_label || '未登记类型' }}</span></template>
          </el-table-column>
          <el-table-column label="面积 (㎡)" min-width="80" align="right">
            <template #default="{ row }">{{ row.area || '未登记' }}</template>
          </el-table-column>
          <el-table-column label="业主" min-width="210" class-name="owner-col">
            <template #header><div class="contacts-head"><span>业主</span><span>联系电话</span></div></template>
            <template #default="{ row }"><RegistryContacts :owners="row.owners" /></template>
          </el-table-column>
          <el-table-column label="操作" min-width="140" align="right">
            <template #default="{ row }">
              <div class="actions">
                <button class="edit" @click="drawer.show(row)">{{ actionLabel(row) }}</button>
                <button @click="drawer.show(row, true)">详情</button>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <PagerBar v-if="!failure" :total="total" :page="page" :page-size="pageSize" sizable
                @change="go" @update:page-size="changePageSize" />
    </div>
    <RegistryDrawer ref="drawer" @changed="refresh" />
    <RegistryImportDialog v-model="showImport" @imported="refresh" />
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { admin } from '@/shared/api'
import { errorText } from '@/shared/format'
import PageHead from '@/shared/PageHead.vue'
import PagerBar from '@/shared/PagerBar.vue'
import UiIcon from '@/portal/UiIcon.vue'
import RegistryContacts from './RegistryContacts.vue'
import RegistryDrawer from './RegistryDrawer.vue'
import RegistryImportDialog from './RegistryImportDialog.vue'
import { actionLabel, UNIT_TYPES } from './registry'

const tabs = [['all', '全部记录'], ['no_owner', '未登记业主'], ['missing_phone', '缺少电话'], ['unset_type', '未登记类型']]
const sortFields = [['building', '楼栋'], ['unit_no', '单元'], ['floor', '楼层'], ['room', '房号']]
const textFields = [['q', '专有部分'], ['room', '房号'], ['owner_name', '业主姓名'], ['owner_phone', '业主电话']]
const SORT_ORDERS = ['ascending', 'descending']
const sort = reactive({ prop: null, order: null })
const quality = ref('all')
const counts = ref({})
const items = ref([])
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const drawer = ref(null)
const showImport = ref(false)
const panel = ref(null)
const tableRef = ref(null)
const compact = ref(false)
const detailed = ref(false)
const expanded = ref(false)
const loading = ref(false)
const failure = ref('')
const typeFilter = ref('')
const filters = reactive({ q: '', building: '', unit_no: '', floor: '', room: '', owner_name: '', owner_phone: '' })
const quickKey = ref('q')
const quickLabel = computed(() => textFields.find(([key]) => key === quickKey.value)[1])
const quickHint = computed(() => ({ q: compact.value ? '楼栋或房号' : '输入楼栋或房号', room: '完整房号', owner_name: '输入姓名', owner_phone: '手机号或尾号' })[quickKey.value])
const otherFields = computed(() => textFields.filter(([key]) => key !== quickKey.value))
const maxLength = key => ({ owner_phone: 11, room: 32 })[key] || 64
const digitsOnly = value => String(value ?? '').replace(/\D/g, '').slice(0, 11)
const quickValue = computed({
  get: () => filters[quickKey.value],
  set: value => { filters[quickKey.value] = quickKey.value === 'owner_phone' ? digitsOnly(value) : value }
})
const chips = computed(() => {
  const fields = [...otherFields.value, ['unit_no', '单元'], ['floor', '楼层']]
  if (compact.value) fields.push(['building', '楼栋'])
  const active = fields.filter(([key]) => filters[key]).map(([key, label]) => [key, label, filters[key]])
  if (compact.value && typeFilter.value) {
    active.push(['type', '类型', UNIT_TYPES.find(item => item.value === typeFilter.value)?.label || '未登记类型'])
  }
  return active
})

function clearField(key) {
  if (key === 'type') typeFilter.value = ''
  else filters[key] = ''
  if (key === 'building') return onBuildingChange()
  if (key === 'unit_no') return onUnitChange()
  search()
}

function setMode(value) {
  detailed.value = value
  expanded.value = value
}

function pickSort(value) {
  const [prop, order] = value.split(':')
  onSort({ prop, order })
}

let requestId = 0
async function load() {
  const id = ++requestId
  failure.value = ''
  loading.value = true
  try {
    const data = await admin.registryUnits({
      page: page.value,
      page_size: pageSize.value,
      quality: quality.value,
      q: filters.q.trim() || undefined,
      unit_type: typeFilter.value || undefined,
      building: filters.building || undefined,
      unit_no: filters.unit_no || undefined,
      floor: filters.floor || undefined,
      room: filters.room.trim() || undefined,
      owner_name: filters.owner_name.trim() || undefined,
      owner_phone: filters.owner_phone || undefined,
      sort: sort.prop && sort.order ? sort.prop : undefined,
      order: sort.prop && sort.order ? (sort.order === 'descending' ? 'desc' : 'asc') : undefined
    })
    if (id !== requestId) return
    const rows = data.results || data || []
    total.value = data.count ?? rows.length
    counts.value = data.quality_counts || { [quality.value]: total.value }
    const last = Math.max(1, Math.ceil(total.value / pageSize.value))
    if (page.value > last) {
      page.value = last
      return load()
    }
    items.value = rows
  } catch (e) {
    if (id !== requestId) return
    failure.value = errorText(e)
    counts.value = {}
    items.value = []
  } finally {
    if (id === requestId) loading.value = false
  }
}

const buildingOptions = ref([])
const unitNoOptions = ref([])
const floorOptions = ref([])
const unitSkipped = ref(false)
const floorSkipped = ref(false)
const floorDisabled = computed(() => !filters.building || (!unitSkipped.value && !filters.unit_no))
const optionValues = data => (data?.options || []).map(o => o.value)
let levelId = 0
let buildingsId = 0

async function loadOptions(params) {
  try {
    return await admin.unitOptions(params)
  } catch {
    return null
  }
}

async function loadFilterOptions() {
  const id = ++buildingsId
  const data = await loadOptions({})
  if (data && id === buildingsId) buildingOptions.value = optionValues(data)
}

function resetLevels() {
  ++levelId
  filters.unit_no = ''
  filters.floor = ''
  unitNoOptions.value = []
  floorOptions.value = []
  unitSkipped.value = false
  floorSkipped.value = false
}

// 无单元的楼栋会直接返回楼层或房号，后发请求优先，避免快速切换时串楼栋。
async function loadLevels() {
  const id = ++levelId
  if (!filters.building) return
  const data = await loadOptions({ building: filters.building })
  if (!data || id !== levelId) return
  unitSkipped.value = data.level !== 'unit_no'
  unitNoOptions.value = unitSkipped.value ? [] : optionValues(data)
  if (unitSkipped.value) applyFloor(data)
  else if (filters.unit_no) await loadFloors()
}

function applyFloor(data) {
  floorSkipped.value = data.level !== 'floor'
  floorOptions.value = floorSkipped.value ? [] : optionValues(data)
}

async function loadFloors() {
  const id = ++levelId
  if (!filters.unit_no) return
  const data = await loadOptions({ building: filters.building, unit_no: filters.unit_no })
  if (data && id === levelId) applyFloor(data)
}

function onBuildingChange() {
  resetLevels()
  loadLevels()
  search()
}

function onUnitChange() {
  filters.floor = ''
  floorOptions.value = []
  floorSkipped.value = false
  loadFloors()
  search()
}

function resetFilters() {
  quality.value = 'all'
  typeFilter.value = ''
  quickKey.value = 'q'
  for (const key in filters) filters[key] = ''
  resetLevels()
  Object.assign(sort, { prop: null, order: null })
  tableRef.value?.clearSort?.()
  search()
}

function onSort({ prop, order }) {
  Object.assign(sort, { prop: order ? prop : null, order: order || null })
  search()
}

function search() {
  go(1)
}

function go(next) {
  page.value = next
  load()
}

function changePageSize(n) {
  pageSize.value = n
  search()
}

function refresh() {
  load()
  loadFilterOptions()
  loadLevels()
}

let observer
onMounted(() => {
  refresh()
  if (typeof ResizeObserver === 'undefined') return
  observer = new ResizeObserver(([entry]) => {
    compact.value = entry.contentRect.width < 730
  })
  observer.observe(panel.value)
})
onBeforeUnmount(() => observer?.disconnect())
</script>

<style scoped>
.registry-page { container-type:inline-size; }
.registry-page :deep(.ui-icon) { width:17px; height:17px; flex:none; margin-right:6px; vertical-align:middle; }
.registry-page .registry-panel { padding:0; overflow:hidden; font-variant-numeric:tabular-nums; }
.registry-panel { --edge:1px solid var(--line); --pad:clamp(12px,2cqi,22px); --contact-cols:minmax(0,1fr) minmax(112px,1.15fr); }
.registry-page button:not(.el-button) { cursor:pointer; border-style:none; color:var(--muted); background:transparent; font:inherit; font-size:14px; min-height:38px; font-weight:550; padding:0 8px; }
.registry-page button:not(.el-button):hover,.registry-page button[aria-pressed=true],.registry-page button.reset { color:var(--accent-text); }
.overview,.quality,.modes,.actions,.address,.mobile-sort,.chips,.unit-top { display:flex; align-items:center; gap:10px; }
.overview,.mobile-sort { justify-content:space-between; border-bottom:1px solid var(--line); padding:0 var(--pad); }
.quality { gap:clamp(10px,2cqi,30px); }
.quality button:not(.el-button) { display:flex; align-items:center; gap:6px; padding:0; min-height:60px; border-bottom:3px solid transparent; padding-top:3px; }
.quality button[aria-pressed=true] { border-color:var(--accent); }
.quality b { background:var(--glass); font-size:12px; padding:1px 7px; border-radius:var(--radius-sm); }
.quality button[aria-pressed=true] b,.modes button[aria-pressed=true],.symbol { background:var(--tint); color:var(--accent-text); }
.modes { padding:3px; border:var(--edge); border-radius:var(--radius-sm); gap:2px; }
.modes button:not(.el-button) { border-radius:var(--radius-sm); font-size:13px; min-height:34px; display:flex; align-items:center; }
.filter-grid { display:grid; grid-template-columns:minmax(240px,1fr) minmax(120px, .42fr) minmax(128px,.42fr) auto auto; gap:10px; align-items:center; padding:16px var(--pad); }
.filter-grid > *, .advanced > * { min-width:0; }
.quick { display:flex; align-items:center; border:var(--edge); border-color:var(--border-strong); background:var(--surface); border-radius:var(--radius-sm); padding-left:4px; }
.quick:focus-within { border-color:var(--accent); }
.quick .field-button { white-space:nowrap; color:var(--text); font-size:13px; }
.quick :deep(.el-input__wrapper) { box-shadow:none!important; background:transparent; min-height:42px; padding-inline:6px; }
.quick :deep(.el-input) { min-width:0; }
.advanced { grid-column:1/-1; display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:10px; align-items:center; }
.chips { padding:0 var(--pad) 12px; flex-wrap:wrap; }
.chips :deep(.el-tag) { height:auto; min-height:26px; white-space:normal; max-width:100%; overflow-wrap:anywhere; }
.mobile-sort { padding-block:0 10px; }
.mobile-sort .el-select { width:124px; }
.registry-table.detailed { min-width:980px; }
.registry-scroll { overflow-x:auto; min-height:70px; }
.registry-table :deep(.el-table__row .cell) { font-size:14px; line-height:1.55; word-break:normal; overflow-wrap:anywhere; }
.registry-table :deep(.el-table__cell:first-child .cell) { padding-left:var(--pad); }
.registry-table :deep(.el-table__cell:last-child .cell) { padding-right:var(--pad); }
.registry-table:not(.detailed) :deep(td.el-table__cell) { padding-block:12px; }
.registry-table :deep(.owner-col .cell) { padding-left:18px; }
.contacts-head { display:grid; grid-template-columns:var(--contact-cols); gap:8px; }
.symbol { display:grid; place-items:center; flex:none; width:34px; height:34px; border-radius:var(--radius-sm); }
.symbol svg { width:20px; height:20px; }
.symbol.SHOP { background:var(--success-bg); color:var(--success); }
.symbol.PARKING,.issue { background:var(--warning-bg); color:var(--warning); }
.issue { display:inline-block; border-radius:var(--radius-sm); padding:1px 7px; font-size:12px; }
.address b { font-weight:650; }
.actions { justify-content:flex-end; gap:4px; }
.actions button:not(.el-button) { font-size:13px; min-height:34px; }
.actions button.edit { color:var(--accent-text); border:var(--edge); border-radius:var(--radius-sm); padding-inline:12px; }
.actions button.edit:hover { background:var(--tint); border-color:var(--accent); }
.registry-panel .pager-bar { margin:0; padding:14px var(--pad); }
.feedback { padding:35px 12px; text-align:center; color:var(--muted); }
.unit-card { padding:14px var(--pad) 10px; border-bottom:1px solid var(--line); overflow-wrap:anywhere; }
.unit-top { flex-wrap:wrap; gap:5px 10px; margin-bottom:10px; }
.unit-top b { margin-right:auto; }
.unit-card .actions { margin-top:5px; }
.unit-card .actions button { min-height:40px; padding-inline:14px; }
@container (max-width:920px) {
  .registry-table:not(.detailed) .symbol { display:none; }
  .overview,.quality { gap:10px; }
  .quality button:not(.el-button) { font-size:13px; }
}
@container (max-width:731px) {
  .registry-page :deep(.page-head) { flex-direction:row; align-items:center; flex-wrap:wrap; gap:6px; }
  .registry-page :deep(.page-actions) { gap:5px; width:auto; }
  .registry-page :deep(.page-actions .el-button) { padding:0 10px; margin:0; font-size:13px; }
  .registry-page :deep(.page-title) { font-size:20px; margin:0; }
  .quality { width:100%; justify-content:space-between; gap:5px; display:grid; grid-template-columns:repeat(4,1fr); }
  .quality button:not(.el-button) { font-size:12px; gap:3px; flex-direction:column-reverse; justify-content:center; line-height:1.4; min-height:64px; }
  .quality b { font-size:15px; padding:0 4px; }
  .filter-grid { grid-template-columns:minmax(0,1fr) auto auto; gap:6px; padding:12px var(--pad); }
  .filter-grid .toggle { padding-inline:9px; }
  .filter-grid .reset { font-size:13px; padding:0 2px; }
  .filter-grid .ui-icon { display:none; }
  .filter-grid .field-button { padding:0 4px; font-size:12px; }
  .quick :deep(.el-input__inner) { font-size:13px; }
  .advanced { grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px; }
  .expanded { grid-template-columns:minmax(0,1fr) auto auto; }
  .expanded .building { grid-area:2/1/3/2; }
  .expanded .type { grid-area:2/2/3/4; min-width:110px; }
}
@container (max-width:390px) {
  .registry-page :deep(.page-actions .ui-icon) { display:none; }
  .filter-grid .toggle { font-size:12px; padding-inline:6px; }
  .filter-grid .reset { font-size:12px; }
  .quick :deep(.el-input__wrapper) { padding-inline:2px; }
  .quick :deep(.el-input__inner) { font-size:12px; }
}
</style>
