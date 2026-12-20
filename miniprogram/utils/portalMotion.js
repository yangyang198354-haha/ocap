import { onBeforeUnmount, ref } from 'vue'
import { onHide, onShow } from '@dcloudio/uni-app'
import { MP_BOTTOM_TABS } from './portalTabs'

const tabIndex = path => MP_BOTTOM_TABS.findIndex(tab => tab.path === path)
let lastTab = -1
let visibleTab

// 仅一级页直接打开的详情做入场，分享直达、登录和更深的栈不重复推入。
export function isPortalDetail(stack) {
  return stack.length === 2 && tabIndex('/' + stack[0].route) >= 0 &&
    tabIndex('/' + stack[1].route) < 0
}

export function beginPortalLeave(target) {
  visibleTab?.leave(target)
}

// 在页面 setup 注册生命周期，兼容 switchTab 复用已挂载页面。
export function usePortalMotion(path) {
  const index = tabIndex(path)
  const motion = ref(null)
  let timer
  let returning = false

  function clear() {
    clearTimeout(timer)
    motion.value = null
  }
  function play(name, from = -1) {
    clear()
    motion.value = { name, from }
    // 导航失败、后台挂起或减少动效时都不能留下变换或遮罩。
    timer = setTimeout(clear, 360)
  }
  const tab = {
    leave(target) {
      if (target === index) return
      if (target < 0) play('recede')
      else play(target > index ? 'leave-left' : 'leave-right')
    }
  }

  onShow(() => {
    clear()
    if (lastTab >= 0 && lastTab !== index) {
      play(index > lastTab ? 'enter-right' : 'enter-left', lastTab)
    } else if (returning) {
      play('restore')
    }
    returning = false
    visibleTab = tab
    lastTab = index
  })
  onHide(() => {
    returning = motion.value?.name === 'recede'
    if (visibleTab === tab) visibleTab = undefined
    // 微信在转场开始时就可能触发 onHide，保留离场帧至计时结束。
  })
  onBeforeUnmount(() => {
    if (visibleTab === tab) visibleTab = undefined
    if (lastTab === index) lastTab = -1
    clear()
  })
  return motion
}
