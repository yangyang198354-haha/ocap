import { computed, watch } from 'vue'
import { onHide, onShow } from '@dcloudio/uni-app'
import { shareTarget } from './share'

// 固定封面避免微信截取头像、房屋、投票答案等当前页面内容。
const imageUrl = '/static/app-icon.png'
const menus = ['shareAppMessage', 'shareTimeline']

export function usePageShare(section, getRow = () => null) {
  const target = computed(() => shareTarget(section, getRow()))
  let visible = false
  function syncMenu() {
    if (!visible) return
    if (target.value) uni.showShareMenu?.({ menus })
    else uni.hideShareMenu?.({ menus })
  }
  onShow(() => { visible = true; syncMenu() })
  onHide(() => { visible = false })
  watch(target, syncMenu)

  // 菜单状态切换期间也不传递已失效的详情参数。
  function message() {
    const { title, path } = target.value || shareTarget('home')
    return { title, path, imageUrl }
  }
  function timeline() {
    const { title, query } = target.value || shareTarget('home')
    return { title, query, imageUrl }
  }
  return { message, timeline }
}
