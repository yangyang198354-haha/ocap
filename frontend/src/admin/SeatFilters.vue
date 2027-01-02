<template>
  <div class="filter-grid">
    <div class="quick">
      <el-dropdown trigger="click" @command="value => key = value">
        <button class="field-button" aria-label="选择搜索字段">{{ fields[key] }} ﹀</button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item v-for="(label, id) in fields" :key="id" :command="id">{{ label }}</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <el-input :key="key" v-model="filters[key]" clearable :aria-label="fields[key]" v-bind="attrs(key)"
                :placeholder="key === 'q' ? '姓名、昵称、账号、电话或房屋' : fields[key]" @keyup.enter="search" @clear="search" />
    </div>
    <el-select v-model="filters.position" clearable placeholder="全部职位" aria-label="职位" @change="search">
      <el-option v-for="p in positions" :key="p.value" :label="p.label" :value="p.value" />
    </el-select>
    <el-button class="toggle" :aria-expanded="expanded" @click="expanded = !expanded">
      <UiIcon name="settings" />{{ expanded ? '收起' : '筛选' }}
    </el-button>
    <el-button type="primary" class="submit" @click="search">搜索</el-button>
    <button class="reset" @click="reset()">重置</button>
    <div v-show="expanded" class="advanced">
      <el-select v-model="filters.building" placeholder="楼栋" aria-label="楼栋" filterable clearable @change="onBuildingChange">
        <el-option v-for="v in buildingOptions" :key="v" :label="v" :value="v" />
      </el-select>
      <el-select v-if="!unitSkipped" v-model="filters.unit_no" placeholder="单元" aria-label="单元" filterable clearable
                 :disabled="!filters.building" @change="onUnitChange">
        <el-option v-for="v in unitNoOptions" :key="v" :label="v" :value="v" />
      </el-select>
      <span v-else class="muted">未划分单元</span>
      <el-select v-if="!floorSkipped" v-model="filters.floor" placeholder="楼层" aria-label="楼层" filterable clearable
                 :disabled="floorDisabled" @change="search">
        <el-option v-for="v in floorOptions" :key="v" :label="v" :value="v" />
      </el-select>
      <span v-else class="muted">未划分楼层</span>
      <el-input v-for="[id,label] in others" :key="id" v-model="filters[id]" :placeholder="label"
                :aria-label="label" clearable v-bind="attrs(id)" @keyup.enter="search" @change="search" />
      <template v-if="!ended">
        <el-select v-model="filters.binding" placeholder="账号绑定" aria-label="账号绑定" clearable @change="search">
          <el-option v-for="(label, id) in bindLabels" :key="id" :label="label" :value="id" />
        </el-select>
        <el-select v-model="filters.term" placeholder="任期状态" aria-label="任期状态" clearable @change="search">
          <el-option v-for="(label, id) in terms" :key="id" :label="label" :value="id" />
        </el-select>
      </template>
    </div>
  </div>
  <div v-if="!expanded && chips.length" class="chips">
    <el-tag v-for="[id,label] in chips" :key="id" closable @close="clear(id)">{{ label }} · {{ display(id) }}</el-tag>
  </div>
</template>
<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import UiIcon from '@/portal/UiIcon.vue'
import { useUnitLevels } from './useUnitLevels'
import { bindLabels, positions } from './seats'

const props = defineProps({ ended: Boolean })
const emit = defineEmits(['search'])
const fields = { q: '综合', name: '姓名', nickname: '昵称', phone: '电话', unit_keyword: '专有部分', room: '房号' }
const terms = { effective: '任期内', future: '待生效', expiring: '30 天内到期' }
const filters = reactive({ position: '', building: '', unit_no: '', floor: '', binding: '', term: '',
  ...Object.fromEntries(Object.keys(fields).map(id => [id, ''])) })
const expanded = ref(false)
const key = ref('q')
const others = computed(() => Object.entries(fields).filter(([id]) => id !== key.value))
const chips = computed(() => {
  const labels = [...others.value, ['building', '楼栋'], ['unit_no', '单元'], ['floor', '楼层']]
  if (!props.ended) labels.push(['binding', '绑定'], ['term', '任期'])
  return labels.filter(([id]) => filters[id])
})
const display = id => ({ binding: bindLabels, term: terms })[id]?.[filters[id]] || filters[id]
const digits = value => String(value ?? '').replace(/\D/g, '').slice(0, 11)
const attrs = id => id === 'phone' ? { maxlength: 11, parser: digits, formatter: digits, inputmode: 'numeric' } : {}
const { buildingOptions, unitNoOptions, floorOptions, unitSkipped, floorSkipped, floorDisabled,
  loadFilterOptions, resetLevels, onBuildingChange, onUnitChange } = useUnitLevels(filters, search)
function search() {
  const params = {}
  for (const [k, v] of Object.entries(filters)) if (v?.trim()) params[k] = v.trim()
  emit('search', params)
}
function clear(id) {
  filters[id] = ''
  if (id === 'building') onBuildingChange()
  else if (id === 'unit_no') onUnitChange()
  else search()
}
function reset(notify = true) {
  for (const id in filters) filters[id] = ''
  key.value = 'q'
  resetLevels()
  if (notify) search()
}
function position(value) {
  filters.position = filters.position === value ? '' : value
  search()
}
onMounted(loadFilterOptions)
defineExpose({ reset, position, search })
</script>
<style scoped src="./registryList.css"></style>
<style scoped>
.filter-grid { grid-template-columns:minmax(230px,1fr) minmax(130px,.35fr) auto auto auto; }
.submit { margin:0; }
@container (max-width:850px) {
  .filter-grid { grid-template-columns:minmax(0,1fr) auto auto auto; }
  .quick { grid-column:1/-1; }
  .advanced { grid-template-columns:repeat(2,minmax(0,1fr)); }
  .submit { padding-inline:10px; }
}
@container (max-width:340px) {
  .filter-grid { grid-template-columns:1fr 1fr auto; }
  .filter-grid > .el-select { grid-column:1/-1; }
}
</style>
