<template>
  <div class="page">
    <PageHead title="业主清册">
      <el-button @click="showImport = true">批量导入</el-button>
      <el-button type="primary" @click="openCreate">新增</el-button>
    </PageHead>

    <div class="card">
      <!-- REQ-FUNC-281/282：筛选区与表格同一滚动容器、共用列宽网格；面积列无筛选控件保留空位 -->
      <div class="registry-scroll">
        <div class="filter-grid">
          <div class="filter-cell">
            <el-input v-model="keyword" clearable placeholder="专有部分标识" @change="search" />
          </div>
          <div class="filter-cell">
            <el-select v-model="filters.building" filterable clearable placeholder="楼栋" no-data-text="暂无数据"
                       @change="onBuildingChange">
              <el-option v-for="item in buildingOptions" :key="item" :label="item" :value="item" />
            </el-select>
          </div>
          <div class="filter-cell">
            <el-select v-if="!unitSkipped" v-model="filters.unit_no" filterable clearable placeholder="单元" no-data-text="暂无数据"
                       :disabled="!filters.building" @change="onUnitChange">
              <el-option v-for="item in unitNoOptions" :key="item" :label="item" :value="item" />
            </el-select>
            <span v-else class="muted skip-tip" title="该楼栋没有分单元，已自动跳过">未划分单元</span>
          </div>
          <div class="filter-cell">
            <el-select v-if="!floorSkipped" v-model="filters.floor" filterable clearable placeholder="楼层" no-data-text="暂无数据"
                       :disabled="floorDisabled" @change="search">
              <el-option v-for="item in floorOptions" :key="item" :label="item" :value="item" />
            </el-select>
            <span v-else class="muted skip-tip" title="该单元没有分楼层，已自动跳过">未划分楼层</span>
          </div>
          <div class="filter-cell">
            <el-input v-model="filters.room" clearable placeholder="房号" maxlength="32" @change="search" />
          </div>
          <div class="filter-cell">
            <el-select v-model="typeFilter" clearable placeholder="类型" no-data-text="暂无数据"
                       @change="search">
              <el-option label="全部类型" value="" />
              <el-option label="未登记类型" value="UNSET" />
              <el-option v-for="item in UNIT_TYPES" :key="item.value" :label="item.label" :value="item.value" />
            </el-select>
          </div>
          <div class="filter-cell" />
          <div class="filter-cell owner-cell">
            <el-input v-model="filters.owner_name" clearable placeholder="业主姓名" maxlength="64"
                      @change="search" />
            <el-input v-model="filters.owner_phone" clearable placeholder="业主电话" maxlength="11"
                      :formatter="digitsOnly" :parser="digitsOnly" @change="search" />
          </div>
          <div class="filter-cell action-cell">
            <el-button @click="resetFilters">重置</el-button>
          </div>
        </div>
        <!-- MOD-151：楼栋/单元/楼层/房号四列服务端排序（升序与降序两态），其余列不可排序 -->
        <el-table ref="tableRef" :data="items" empty-text="暂无数据" class="registry-table"
                  style="width: 100%" @sort-change="onSort">
          <el-table-column prop="specific_part" label="专有部分" min-width="154" show-overflow-tooltip />
          <el-table-column class-name="data-number" prop="building" label="楼栋" min-width="78" sortable="custom" :sort-orders="SORT_ORDERS" />
          <el-table-column class-name="data-number" prop="unit_no" label="单元" min-width="72" sortable="custom" :sort-orders="SORT_ORDERS" />
          <el-table-column class-name="data-number" prop="floor" label="楼层" min-width="72" sortable="custom" :sort-orders="SORT_ORDERS" />
          <el-table-column class-name="data-number" prop="room" label="房号" min-width="72" sortable="custom" :sort-orders="SORT_ORDERS" />
          <el-table-column label="类型" min-width="102">
            <template #default="{ row }">{{ row.unit_type_label || '未登记' }}</template>
          </el-table-column>
          <el-table-column label="面积" min-width="80">
            <template #default="{ row }">{{ row.area ? `${row.area} ㎡` : '未登记' }}</template>
          </el-table-column>
          <el-table-column label="业主" min-width="210" show-overflow-tooltip>
            <template #default="{ row }">{{ ownersText(row.owners) }}</template>
          </el-table-column>
          <el-table-column label="操作" min-width="140">
            <template #default="{ row }">
              <span class="row-actions">
                <el-button size="small" @click="openEdit(row)">编辑</el-button>
                <el-button type="danger" size="small" @click="remove(row)">删除</el-button>
              </span>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <PagerBar :total="total" :page="page" :page-size="pageSize" sizable
                @change="go" @update:page-size="changePageSize" />
    </div>

    <el-dialog v-model="showCreate" title="新增专有部分" width="min(560px, 94vw)">
      <el-form label-position="top" class="admin-form" @submit.prevent="create">
        <div class="admin-form-row">
          <el-form-item label="楼栋（必填）">
            <el-input v-model="createForm.building" placeholder="楼栋（必填）" />
          </el-form-item>
          <el-form-item label="单元（可空）">
            <el-input v-model="createForm.unit_no" placeholder="单元（可空）" />
          </el-form-item>
          <el-form-item label="楼层（可空）">
            <el-input v-model="createForm.floor" placeholder="楼层（可空）" />
          </el-form-item>
          <el-form-item label="户号（必填）">
            <el-input v-model="createForm.room" placeholder="户号（必填）" />
          </el-form-item>
        </div>
        <el-form-item label="专有部分类型">
          <el-select v-model="createForm.unit_type" placeholder="专有部分类型">
            <el-option v-for="item in UNIT_TYPES" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="专有部分面积">
          <el-input v-model="createForm.area" placeholder="专有部分面积（平方米，车位必填）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreate = false">取消</el-button>
        <el-button type="primary" @click="create">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showEdit" title="编辑专有部分" width="min(680px, 94vw)">
      <el-form label-position="top" class="admin-form" @submit.prevent="saveEdit">
        <div class="admin-form-row">
          <el-form-item label="楼栋">
            <el-input v-model="editForm.building" placeholder="楼栋" />
          </el-form-item>
          <el-form-item label="单元（可空）">
            <el-input v-model="editForm.unit_no" placeholder="单元（可空）" />
          </el-form-item>
          <el-form-item label="楼层（可空）">
            <el-input v-model="editForm.floor" placeholder="楼层（可空）" />
          </el-form-item>
          <el-form-item label="户号">
            <el-input v-model="editForm.room" placeholder="户号" />
          </el-form-item>
        </div>
        <el-form-item label="专有部分类型">
          <el-select v-model="editForm.unit_type" placeholder="专有部分类型">
            <el-option v-for="item in UNIT_TYPES" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="专有部分面积">
          <el-input v-model="editForm.area" placeholder="专有部分面积（平方米，车位必填）" />
        </el-form-item>

        <el-form-item label="业主（姓名 + 手机号）">
          <div class="admin-owner-list">
            <div v-for="(owner, index) in ownerDrafts" :key="index" class="row">
              <el-input v-model="owner.name" :placeholder="owner.id ? '业主姓名' : '业主姓名（必填）'" class="admin-owner-name" />
              <el-input v-model="owner.phonesText" placeholder="手机号，英文分号分隔" class="admin-owner-phones" />
              <el-button type="danger" size="small" @click="ownerDrafts.splice(index, 1)">删除</el-button>
            </div>
            <el-button size="small" @click="addOwner">添加业主</el-button>
          </div>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="showEdit = false">取消</el-button>
        <el-button type="primary" @click="saveEdit">保存</el-button>
      </template>
    </el-dialog>

    <RegistryImportDialog v-model="showImport" @imported="load" />
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { admin } from '@/shared/api'
import { errorText } from '@/shared/format'
import { confirmDanger } from '@/shared/confirm'
import PagerBar from '@/shared/PagerBar.vue'
import RegistryImportDialog from './RegistryImportDialog.vue'

const UNIT_TYPES = [
  { value: 'RESIDENCE', label: '住宅' },
  { value: 'APARTMENT', label: '公寓' },
  { value: 'SHOP', label: '商铺' },
  { value: 'PARKING', label: '车位' },
  { value: 'OTHER', label: '其他' }
]

const SORT_ORDERS = ['ascending', 'descending']
const tableRef = ref(null)
// 排序状态：随翻页与过滤保持；无排序时不带 sort/order，服务端按默认升序
const sort = reactive({ prop: null, order: null })
const items = ref([])
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const keyword = ref('')
const typeFilter = ref('')
const filters = reactive({ building: '', unit_no: '', floor: '', room: '', owner_name: '', owner_phone: '' })
const buildingOptions = ref([])
const unitNoOptions = ref([])
const floorOptions = ref([])
// IFC-152：后端按层返回 level，某层无值时 skipped 掉直接给下一层（如地下车位没有 unit_no）；
// 与成员端 UnitCascader 同口径——被跳过的层不渲染下拉，并让下一层可用。
const unitSkipped = ref(false)
const floorSkipped = ref(false)
const floorDisabled = computed(() => !filters.building || (!unitSkipped.value && !filters.unit_no))
const showCreate = ref(false)
const showEdit = ref(false)
const showImport = ref(false)
const currentUnit = ref(null)
const ownerDrafts = ref([])
const createForm = reactive({ building: '', unit_no: '', floor: '', room: '', unit_type: '', area: '' })
const editForm = reactive({ building: '', unit_no: '', floor: '', room: '', unit_type: '', area: '' })

function ownersText(owners) {
  if (!owners || !owners.length) return '未登记'
  return owners
    .map((owner) => `${owner.name || '未登记姓名'}${owner.phones && owner.phones.length ? `（${owner.phones.join('/')}）` : ''}`)
    .join('；')
}

async function load() {
  try {
    const data = await admin.registryUnits({
      page: page.value,
      page_size: pageSize.value,
      q: keyword.value || undefined,
      unit_type: typeFilter.value || undefined,
      building: filters.building || undefined,
      unit_no: filters.unit_no || undefined,
      floor: filters.floor || undefined,
      room: filters.room || undefined,
      owner_name: filters.owner_name || undefined,
      owner_phone: filters.owner_phone || undefined,
      sort: sort.prop && sort.order ? sort.prop : undefined,
      order: sort.prop && sort.order ? (sort.order === 'descending' ? 'desc' : 'asc') : undefined
    })
    items.value = data.results || data || []
    total.value = data.count ?? items.value.length
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

function digitsOnly(value) {
  return String(value ?? '').replace(/\D/g, '')
}

// 楼栋 → 单元 → 楼层逐级联动（/admin/registry/unit-options，IFC-152/IFC-351）
const optionValues = (data) => (data?.options || []).map((o) => o.value)

async function loadOptions(params) {
  try {
    return await admin.unitOptions(params)
  } catch (e) {
    return null
  }
}

async function loadFilterOptions() {
  buildingOptions.value = optionValues(await loadOptions({}))
}

function resetLevels() {
  filters.unit_no = ''
  filters.floor = ''
  unitNoOptions.value = []
  floorOptions.value = []
  unitSkipped.value = false
  floorSkipped.value = false
}

async function onBuildingChange() {
  resetLevels()
  if (filters.building) applyUnitLevel(await loadOptions({ building: filters.building }))
  search()
}

// 楼栋下没有分单元时，接口返回的已经是楼层（level=floor）或房号（level=room）
function applyUnitLevel(data) {
  if (!data) return
  if (data.level === 'unit_no') {
    unitNoOptions.value = optionValues(data)
    return
  }
  unitSkipped.value = true
  if (data.level === 'floor') floorOptions.value = optionValues(data)
  else floorSkipped.value = true
}

async function onUnitChange() {
  filters.floor = ''
  floorOptions.value = []
  floorSkipped.value = false
  if (filters.unit_no) {
    const data = await loadOptions({ building: filters.building, unit_no: filters.unit_no })
    if (data) {
      if (data.level === 'floor') floorOptions.value = optionValues(data)
      else floorSkipped.value = true
    }
  }
  search()
}

function resetFilters() {
  keyword.value = ''
  typeFilter.value = ''
  Object.assign(filters, { building: '', unit_no: '', floor: '', room: '', owner_name: '', owner_phone: '' })
  resetLevels()
  Object.assign(sort, { prop: null, order: null }) // "重置"恢复默认升序并清除表头指示
  tableRef.value?.clearSort?.()
  search()
}

function onSort({ prop, order }) {
  Object.assign(sort, { prop: order ? prop : null, order: order || null })
  page.value = 1
  load()
}

function search() {
  page.value = 1
  load()
}

function go(next) {
  page.value = next
  load()
}

// REQ-FUNC-283：切换每页条数后回到第 1 页，保留筛选与排序
function changePageSize(n) {
  pageSize.value = n
  page.value = 1
  load()
}

function openCreate() {
  Object.assign(createForm, { building: '', unit_no: '', floor: '', room: '', unit_type: '', area: '' })
  showCreate.value = true
}

async function create() {
  if (!createForm.building.trim() || !createForm.room.trim()) {
    ElMessage.error('请填写楼栋与户号')
    return
  }
  if (!createForm.unit_type) {
    ElMessage.error('请选择专有部分类型')
    return
  }
  if (createForm.unit_type === 'PARKING' && !createForm.area.trim()) {
    ElMessage.error('车位须填写专有部分面积')
    return
  }
  try {
    await admin.createRegistryUnit({
      building: createForm.building.trim(),
      unit_no: createForm.unit_no.trim(),
      floor: createForm.floor.trim(),
      room: createForm.room.trim(),
      unit_type: createForm.unit_type,
      area: createForm.area.trim() === '' ? null : createForm.area.trim()
    })
    ElMessage.success('已新增')
    showCreate.value = false
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

function openEdit(row) {
  currentUnit.value = row
  Object.assign(editForm, {
    building: row.building,
    unit_no: row.unit_no,
    floor: row.floor,
    room: row.room,
    unit_type: row.unit_type || '',
    area: row.area || ''
  })
  ownerDrafts.value = (row.owners || []).map((owner) => ({
    id: owner.id,
    name: owner.name || '',
    phonesText: (owner.phones || []).join(';')
  }))
  showEdit.value = true
}

function addOwner() {
  ownerDrafts.value.push({ id: null, name: '', phonesText: '' })
}

async function saveEdit() {
  if (!editForm.building.trim() || !editForm.room.trim()) {
    ElMessage.error('请填写楼栋与户号')
    return
  }
  const payload = {
    building: editForm.building.trim(),
    unit_no: editForm.unit_no.trim(),
    floor: editForm.floor.trim(),
    room: editForm.room.trim()
  }
  // 既有记录类型/面积未登记时允许只改业主（AC-101-04）
  if (editForm.unit_type) payload.unit_type = editForm.unit_type
  if (String(editForm.area).trim() !== '') payload.area = String(editForm.area).trim()
  if (payload.unit_type === 'PARKING' && payload.area === undefined) {
    ElMessage.error('车位须填写专有部分面积')
    return
  }
  const owners = []
  for (const owner of ownerDrafts.value) {
    const name = owner.name.trim()
    if (!owner.id && !name) {
      ElMessage.error('新增业主必须填写姓名')
      return
    }
    const item = {
      name: name || null,
      phones: owner.phonesText.split(/[;；,，\s]+/).filter(Boolean)
    }
    if (owner.id) item.id = owner.id
    owners.push(item)
  }
  try {
    await admin.updateRegistryUnit(currentUnit.value.id, payload)
    await admin.registryOwners(currentUnit.value.id, owners)
    ElMessage.success('已保存')
    showEdit.value = false
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function remove(row) {
  if (!(await confirmDanger('deleteUnit', { name: row.specific_part }))) return
  try {
    await admin.deleteRegistryUnit(row.id)
    ElMessage.success('已删除')
    load()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

onMounted(() => {
  load()
  loadFilterOptions()
})
</script>

<style scoped>
/* REQ-FUNC-281：筛选区与表格同宽，按 min-width 比例伸展；窄屏仅本容器横向滚动 */
.registry-scroll { --registry-min-width: 980px; overflow-x: auto; }
.filter-grid {
  display: grid;
  grid-template-columns: 154fr 78fr 72fr 72fr 72fr 102fr 80fr 210fr 140fr;
  width: 100%;
  min-width: var(--registry-min-width);
  margin-bottom: 12px;
}
.filter-cell {
  display: flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
  padding: 0 5px;
  box-sizing: border-box;
}
.filter-cell :deep(.el-input),
.filter-cell :deep(.el-select) { width: 100%; }
.filter-cell :deep(.el-input__wrapper),
.filter-cell :deep(.el-select__wrapper) { padding-inline: 7px; }
.filter-cell :deep(.el-select__wrapper) { gap: 4px; }
.owner-cell :deep(.el-input) { width: auto; flex: 1; min-width: 0; }
.skip-tip { overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.action-cell :deep(.el-button) { width: 100%; }
.registry-table { min-width: var(--registry-min-width); }
.row-actions { white-space: nowrap; }
.admin-owner-list { display: grid; gap: 8px; width: 100%; justify-items: start; }
.admin-owner-list .row { width: 100%; }
.admin-owner-name { width: 170px; }
.admin-owner-phones { flex: 1; min-width: 0; }
</style>
