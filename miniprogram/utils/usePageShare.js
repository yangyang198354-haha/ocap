import { computed, onScopeDispose, watch } from 'vue'
import { onHide, onShow } from '@dcloudio/uni-app'
import { shareTarget } from './share'

// 固定封面避免微信截取头像、房屋、投票答案等当前页面内容。
const imageUrl = '/static/app-icon.png'
const menus = ['shareAppMessage', 'shareTimeline']

// 显式提供 fail，让 uni-app 使用回调模式。也兼容返回 Promise 的适配器。
function setMenu(show, items, fail = () => {}) {
  const options = { menus: items, fail }
  try {
    const result = show ? uni.showShareMenu?.(options) : uni.hideShareMenu?.(options)
    result?.catch?.(fail)
  } catch (error) {
    fail(error)
  }
}

export function usePageShare(section, getRow = () => null) {
  const target = computed(() => shareTarget(section, getRow()))
  // 首页一直允许分享，由微信根据页面分享回调管理菜单。
  if (section !== 'home') {
    let visible = false
    let version = 0
    function syncMenu() {
      if (!visible) return
      const current = ++version
      if (!target.value) return setMenu(false, menus)
      // 微信拒绝组合请求时只尝试一次好友分享。迟到的失败不能重开受限页面的菜单。
      const stillAllowed = () => visible && current === version && target.value
      setMenu(true, menus, () => {
        if (!stillAllowed()) return
        setMenu(false, ['shareTimeline'])
        setMenu(true, ['shareAppMessage'], () => {
          if (stillAllowed()) setMenu(false, menus)
        })
      })
    }
    function deactivate() { visible = false }
    onShow(() => { visible = true; syncMenu() })
    onHide(deactivate)
    onScopeDispose(deactivate)
    watch(() => !!target.value, syncMenu)
  }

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
