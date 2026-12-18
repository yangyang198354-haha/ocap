<!-- MOD-085 / IFC-284：逐级选择房屋（楼栋、单元、楼层、房号），不出现任何内部编号输入框；逻辑自 pages/units 抽出 -->
<template>
  <view>
    <picker class="unit-level" mode="selector" :range="buildings" @change="pickBuilding">
      <view class="muted">楼栋：{{ picked.building || '请选择' }}</view>
    </picker>
    <picker class="unit-level" v-if="show.unit" mode="selector" :range="unitLabels" @change="pickUnit">
      <view class="muted">{{ levelLabel }}：{{ picked.unitNo === '' ? '未划分单元' : picked.unitNo || '请选择' }}</view>
    </picker>
    <picker class="unit-level" v-if="show.floor" mode="selector" :range="floorLabels" @change="pickFloor">
      <view class="muted">楼层：{{ picked.floor === '' ? '未划分楼层' : picked.floor || '请选择' }}</view>
    </picker>
    <picker class="unit-level" mode="selector" :disabled="!rooms.length" :range="roomLabels" @change="pickRoom">
      <view class="muted">房号：{{ picked.roomLabel || '请选择' }}</view>
    </picker>
    <view v-if="skipHint" class="muted">{{ skipHint }}</view>
    <view v-if="failed" class="link" @click="init">加载失败，点击重新选房</view>
  </view>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { api } from '@/utils/api'

defineProps({ modelValue: { type: Number, default: null } })
const emit = defineEmits(['update:modelValue', 'change'])

const buildings = ref([])
const unitChoices = ref([])
const floorChoices = ref([])
const rooms = ref([])
const show = reactive({ unit: false, floor: false })
const skipHint = ref('')
const levelLabel = ref('单元') // IFC-300：商铺第二级由接口返回 level_label（"楼栋/门牌"），其余为"单元"
const picked = reactive({ building: '', unitNo: null, floor: null, roomLabel: '', unitId: null })
// 选项：[{ value, label }]；has_empty 时插入“未划分”项（IFC-152）
const unitLabels = computed(() => unitChoices.value.map((c) => c.label || c.value))
const floorLabels = computed(() => floorChoices.value.map((c) => c.label || c.value))
const roomLabels = computed(() => rooms.value.map((r) => r.label || r.value))

const failed = ref(false)
let sequence = 0

// 只接受最新选择的响应，避免快速切换楼栋后把旧房号关联到新地址。
async function load(params = {}) {
  const ticket = ++sequence
  failed.value = false
  rooms.value = []
  picked.roomLabel = ''
  picked.unitId = null
  emit('update:modelValue', null)
  try {
    const data = await api.options(params)
    if (ticket !== sequence) return
    const options = data.options || []
    if (!params.building) {
      buildings.value = options.map(o => o.value)
    } else if (data.level === 'unit_no') {
      show.unit = true
      levelLabel.value = data.level_label || '单元'
      unitChoices.value = data.has_empty ? [{ value:'', label:'未划分单元' }, ...options] : options
    } else if (data.level === 'floor') {
      show.floor = true
      floorChoices.value = data.has_empty ? [{ value:'', label:'未划分楼层' }, ...options] : options
    } else if (data.level === 'room') {
      rooms.value = options
    }
    skipHint.value = (data.skipped || []).length ? '已自动跳过未划分的层级' : ''
  } catch (e) {
    if (ticket !== sequence) return
    failed.value = true
    uni.showToast({ title:e.message, icon:'none' })
  }
}

function resetBuilding(building) {
  Object.assign(picked, { building, unitNo:null, floor:null })
  show.unit = false
  show.floor = false
  skipHint.value = ''
}
function init() {
  resetBuilding('')
  return load()
}
function pickBuilding(e) {
  resetBuilding(buildings.value[Number(e.detail.value)])
  return load({ building:picked.building })
}
function pickUnit(e) {
  picked.unitNo = unitChoices.value[Number(e.detail.value)].value
  picked.floor = null
  show.floor = false
  return load({ building:picked.building, unit_no:picked.unitNo })
}
function pickFloor(e) {
  picked.floor = floorChoices.value[Number(e.detail.value)].value
  return load({ building:picked.building, unit_no:picked.unitNo ?? '', floor:picked.floor })
}

function pickRoom(e) {
  const room = rooms.value[Number(e.detail.value)]
  picked.unitId = room?.unit_id ?? null
  picked.roomLabel = room?.label || room?.value || ''
  emit('update:modelValue', picked.unitId)
  if (picked.unitId) {
    const address = [
      '楼栋 ' + picked.building, picked.unitNo && levelLabel.value + ' ' + picked.unitNo,
      picked.floor && '楼层 ' + picked.floor, '房号 ' + picked.roomLabel
    ].filter(Boolean).join(' · ')
    emit('change', { unit_id: picked.unitId, specific_part: address, label: picked.roomLabel })
  }
}

onMounted(init)
</script>

<style scoped>
.unit-level { padding: 28rpx 0; border-bottom: 1px solid var(--line); }
.unit-level .muted { display: flex; justify-content: space-between; color: var(--text); font-size: 30rpx; }
.unit-level .muted::after { content: "›"; color: var(--muted); }
</style>
