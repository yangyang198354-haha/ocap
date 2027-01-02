import { computed, ref } from 'vue'
import { admin } from '@/shared/api'

export function useUnitLevels(filters, search) {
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

  return {
    buildingOptions, unitNoOptions, floorOptions, unitSkipped, floorSkipped, floorDisabled,
    loadFilterOptions, resetLevels, loadLevels, onBuildingChange, onUnitChange
  }
}
