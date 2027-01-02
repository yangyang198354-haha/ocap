<template>
  <div class="filter-grid" :class="{ expanded }">
    <div class="quick">
      <el-dropdown trigger="click" @command="key => quickKey = key">
        <button class="field-button" aria-label="选择搜索字段">{{ quickKey === 'q' ? '用户' : fields[quickKey] }} ﹀</button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item v-for="(label, key) in fields" :key="key" :command="key">
              {{ key === 'q' ? '用户（昵称、账号或姓名）' : label }}
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <el-input :key="quickKey" v-model="filters[quickKey]" clearable :aria-label="fields[quickKey]"
                :placeholder="fields[quickKey]" v-bind="inputProps(quickKey)" @keyup.enter="search" @clear="search" />
    </div>
    <el-select v-model="filters.building" filterable clearable placeholder="楼栋" aria-label="楼栋"
               no-data-text="暂无楼栋" @change="onBuildingChange">
      <el-option v-for="item in buildingOptions" :key="item" :label="item" :value="item" />
    </el-select>
    <el-button class="toggle" :aria-expanded="expanded" @click="expanded = !expanded">
      <UiIcon name="settings" />{{ expanded ? '收起' : '筛选' }}
    </el-button>
    <el-button class="submit" type="primary" @click="search">搜索</el-button>
    <button class="reset" @click="reset">重置</button>
    <div v-show="expanded" class="advanced">
      <el-select v-if="!unitSkipped" v-model="filters.unit_no" clearable filterable placeholder="单元" aria-label="单元"
                 :disabled="!filters.building" @change="onUnitChange">
        <el-option v-for="item in unitNoOptions" :key="item" :label="item" :value="item" />
      </el-select>
      <span v-else class="muted">未划分单元</span>
      <el-select v-if="!floorSkipped" v-model="filters.floor" clearable filterable placeholder="楼层" aria-label="楼层"
                 :disabled="floorDisabled" @change="search">
        <el-option v-for="item in floorOptions" :key="item" :label="item" :value="item" />
      </el-select>
      <span v-else class="muted">未划分楼层</span>
      <el-input v-for="[key, label] in others" :key="key" v-model="filters[key]" clearable :placeholder="label"
                :aria-label="label" v-bind="inputProps(key)" @keyup.enter="search" @clear="search" />
    </div>
    <small v-if="expanded || quickKey === 'phone'" class="muted">手机号可输入后四位，或连续 5 至 11 位数字。</small>
  </div>
  <div v-if="!expanded && chips.length" class="chips">
    <el-tag v-for="[key, label] in chips" :key="key" closable @close="clearField(key)">
      {{ label }} · {{ filters[key] }}
    </el-tag>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import UiIcon from '@/portal/UiIcon.vue'
import { useUnitLevels } from './useUnitLevels'

const emit = defineEmits(['search', 'reset'])
const fields = { q: '昵称 / 账号', name: '实名', phone: '手机号', unit_keyword: '专有部分', room: '房号' }
const filters = reactive({ q: '', name: '', phone: '', unit_keyword: '', room: '', building: '', unit_no: '', floor: '' })
const quickKey = ref('q')
const expanded = ref(false)
const others = computed(() => Object.entries(fields).filter(([key]) => key !== quickKey.value))
const chips = computed(() => [...others.value, ['unit_no', '单元'], ['floor', '楼层']].filter(([key]) => filters[key]))
const digits = value => String(value ?? '').replace(/\D/g, '').slice(0, 11)
const inputProps = key => key === 'phone'
  ? { maxlength: 11, formatter: digits, parser: digits, inputmode: 'numeric' }
  : { maxlength: key === 'unit_keyword' ? 64 : 32 }
const {
  buildingOptions, unitNoOptions, floorOptions, unitSkipped, floorSkipped, floorDisabled,
  loadFilterOptions, resetLevels, onBuildingChange, onUnitChange
} = useUnitLevels(filters, search)

function search() {
  const params = {}
  for (const [key, value] of Object.entries(filters)) {
    if (value?.trim()) params[key] = value.trim()
  }
  emit('search', params)
}

function reset() {
  for (const key in filters) filters[key] = ''
  quickKey.value = 'q'
  resetLevels()
  emit('reset')
}

function clearField(key) {
  filters[key] = ''
  if (key === 'unit_no') onUnitChange()
  else search()
}

onMounted(loadFilterOptions)
defineExpose({ reset, search })
</script>

<style scoped src="./registryList.css"></style>
<style scoped>
.filter-grid { grid-template-columns:minmax(220px,1fr) minmax(120px,.4fr) auto auto auto; }
.filter-grid .submit { margin:0; }
small { grid-column:1/-1; }
.advanced { grid-template-columns:repeat(6,minmax(0,1fr)); }
@container (max-width:900px) {
  .advanced { grid-template-columns:repeat(3,minmax(0,1fr)); }
}
@container (max-width:731px) {
  .filter-grid { grid-template-columns:minmax(0,1fr) auto auto auto; }
  .quick { grid-column:1/-1; }
  .filter-grid .submit { padding-inline:10px; }
  .advanced { grid-template-columns:repeat(2,minmax(0,1fr)); }
}
@container (max-width:340px) {
  .filter-grid { grid-template-columns:1fr 1fr auto; }
  .filter-grid > .el-select { grid-column:1/-1; }
}
</style>
