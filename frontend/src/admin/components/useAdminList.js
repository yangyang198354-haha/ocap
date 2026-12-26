import { ref } from 'vue'
import { usePaging } from '@/shared/usePaging'
import { errorText } from '@/shared/format'

// usePaging already discards stale responses. Keep retry on the failed page and filters.
export function useAdminList(options) {
  const paging = usePaging(options)
  const listError = ref('')
  const withFeedback = request => async (...args) => {
    listError.value = ''
    try {
      await request(...args)
    } catch (error) {
      listError.value = errorText(error) || '加载失败，请重试'
    }
  }
  return {
    items: paging.items, total: paging.total, page: paging.page, pageSize: paging.pageSize,
    loading: paging.loading, listError,
    load: withFeedback(paging.reload),
    resetAndLoad: withFeedback(paging.resetAndLoad),
    gotoPage: withFeedback(paging.goto),
    changePageSize: withFeedback(paging.setPageSize)
  }
}
