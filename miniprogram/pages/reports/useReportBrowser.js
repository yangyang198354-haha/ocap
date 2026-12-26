import { ref } from 'vue'
import { onPullDownRefresh, onReachBottom } from '@dcloudio/uni-app'

export function useReportBrowser() {
  const browser = ref(null)
  onPullDownRefresh(async () => {
    try { await browser.value?.refresh() }
    finally { uni.stopPullDownRefresh() }
  })
  onReachBottom(() => browser.value?.loadMore())
  return browser
}
