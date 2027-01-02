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
import { useUnitLevels } from './useUnitLevels'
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

const {
  buildingOptions, unitNoOptions, floorOptions, unitSkipped, floorSkipped, floorDisabled,
  loadFilterOptions, resetLevels, loadLevels, onBuildingChange, onUnitChange
} = useUnitLevels(filters, search)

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

<style scoped src="./registryList.css"></style>
<style scoped>
.mobile-sort { padding-block:0 10px; }
.mobile-sort .el-select { width:124px; }
.registry-table.detailed { min-width:980px; }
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
.unit-card { padding:14px var(--pad) 10px; border-bottom:1px solid var(--line); overflow-wrap:anywhere; }
.unit-top { flex-wrap:wrap; gap:5px 10px; margin-bottom:10px; }
.unit-top b { margin-right:auto; }
.unit-card .actions { margin-top:5px; }
.unit-card .actions button { min-height:40px; padding-inline:14px; }
@container (max-width:920px) {
  .registry-table:not(.detailed) .symbol { display:none; }
}
@container (max-width:731px) {
  .expanded { grid-template-columns:minmax(0,1fr) auto auto; }
  .expanded .building { grid-area:2/1/3/2; }
  .expanded .type { grid-area:2/2/3/4; min-width:110px; }
}
</style>
