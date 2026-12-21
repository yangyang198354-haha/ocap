import { ref, onMounted } from 'vue'
import { categoryApi } from '@/shared/api'
import { errorText } from '@/shared/format'
export function useCategories(direction) {
  const categories = ref([]), categoryError = ref('')
  async function refreshCategories() {
    try {
      const result = await categoryApi.list()
      categories.value = result.filter(r => r.direction === direction).map(r => r.name)
      categoryError.value = ''
    } catch (e) { categoryError.value = errorText(e) }
  }
  onMounted(refreshCategories)
  return { categories, categoryError, refreshCategories }
}
