<template>
  <div class="seat-holder-picker">
    <el-radio-group v-model="byUnit" aria-label="查找方式">
      <el-radio-button :value="false">姓名 / 电话</el-radio-button>
      <el-radio-button :value="true">按房屋查找</el-radio-button>
    </el-radio-group>
    <div v-if="!byUnit" class="seat-holder-search">
      <el-input v-model="keyword" clearable placeholder="姓名或手机号（至少 2 个字符）" @keyup.enter="search" />
      <el-button :loading="searching" @click="search">搜索</el-button>
    </div>
    <UnitCascader v-else v-model="unitId" :fetcher="admin.unitOptions" />
    <p v-if="searchError" class="error-text" role="alert">{{ searchError }} <el-button link @click="search">重试</el-button></p>
    <p v-else-if="searched && !results.length" class="muted">{{ byUnit ? '该专有部分暂无可选的清册业主' : '未找到匹配的清册业主' }}</p>
    <el-radio-group v-if="results.length" :model-value="modelValue ?? 0" class="seat-holder-owners"
                    aria-label="清册业主" @update:model-value="value => emit('update:modelValue', value)">
      <el-radio v-for="o in results" :key="o.owner_id" :value="o.owner_id" :disabled="o.seated">
        <strong>{{ o.name }}</strong> · {{ o.phone || '无手机号' }}
        <small>{{ o.unit_text }} · {{ o.seated ? '已有有效的平台角色' : o.registered ? '可直接绑定' : '待绑定' }}</small>
      </el-radio>
    </el-radio-group>
    <p v-if="chosen" class="selected">已选 {{ chosen.name }} · {{ chosen.phone || '无手机号' }}<small>{{ chosen.unit_text }}</small></p>
  </div>
</template>
<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { admin } from '@/shared/api'
import { errorText } from '@/shared/format'
import UnitCascader from '@/portal/parts/UnitCascader.vue'

const props = defineProps({ modelValue: { type: Number, default: null } })
const emit = defineEmits(['update:modelValue'])
const byUnit = ref(false), unitId = ref(null), keyword = ref('')
const results = ref([]), searched = ref(false), searching = ref(false), searchError = ref('')
const chosen = computed(() => results.value.find(item => item.owner_id === props.modelValue))
let timer, requestId = 0
function clear() {
  clearTimeout(timer)
  ++requestId
  results.value = []
  searched.value = searching.value = false
  searchError.value = ''
  emit('update:modelValue', null)
}
async function search() {
  clear()
  const kw = keyword.value.trim()
  if (byUnit.value && !unitId.value) return
  if (!byUnit.value && kw.length < 2) return ElMessage.warning('请输入至少 2 个字符的姓名或手机号')
  const id = requestId
  searching.value = true
  try {
    const data = byUnit.value ? await admin.ownerCandidates({ unit_id: unitId.value }) : await admin.ownerSearch({ keyword: kw })
    if (id !== requestId) return
    results.value = data?.owners || []
    searched.value = true
  } catch (e) {
    if (id === requestId) searchError.value = errorText(e)
  } finally { if (id === requestId) searching.value = false }
}
watch(keyword, value => {
  clear()
  if (!byUnit.value && value.trim().length >= 2) timer = setTimeout(search, 300)
})
watch(unitId, () => { if (byUnit.value) search() })
watch(byUnit, () => { clear(); unitId.value = null; keyword.value = '' })
onBeforeUnmount(() => { clearTimeout(timer); ++requestId })
</script>
<style scoped>
.seat-holder-picker { display:grid; gap:12px; min-width:0; }
.seat-holder-picker :deep(.el-radio-button__inner) { display:inline-flex; align-items:center; justify-content:center; }
.seat-holder-picker :deep(.el-radio-button.is-active .el-radio-button__inner) { background:var(--tint); color:var(--accent-text); border-color:var(--accent); box-shadow:inherit; }
.seat-holder-owners { display:grid; gap:4px; max-height:215px; overflow:auto; }
.seat-holder-owners .el-radio { white-space:normal; height:auto; padding:8px 4px; line-height:1.6; margin:0; overflow-wrap:anywhere; }
.seat-holder-search { display:flex; gap:8px; }
.seat-holder-search .el-input { flex:1; }
small { display:block; color:var(--muted); font-size:12px; }
.selected { margin:0; padding:10px; color:var(--accent-text); background:var(--tint); border-radius:var(--radius-sm); }
</style>
