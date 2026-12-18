<template>
  <ThemeRoot>
    <view class="personal" :class="theme.current">
      <view class="nameplate" @click="go('/pages/account/index')">
        <image class="sky" :src="'/static/me/' + theme.current + '.svg'" mode="scaleToFill" />
        <MyAvatar :src="auth.me?.profile?.avatar_url" />
        <view class="who">
          <view class="nickname">{{ auth.me?.profile?.nickname || '社区用户' }}</view>
          <view class="phone">{{ maskPhone(auth.me?.profile?.phone) }}</view>
          <view class="badges">
            <text v-if="verified" class="tag is-success">✓ 已实名</text>
            <text class="tag">{{ auth.me ? auth.identitySummary.label : '加载中…' }}</text>
          </view>
        </view>
        <text class="arrow">›</text>
      </view>
      <view v-for="group in groups" :key="group.name">
        <view class="heading">{{ group.name }}</view>
        <view class="panel">
          <view v-for="item in group.rows" :key="item.key" class="settings-item" hover-class="pressed" @click="go(item.url)">
            <view class="glyph" :class="item.key"><image :src="'/static/me/' + theme.current + '-' + item.key + '.svg'" /></view>
            <text>{{ item.label }}</text>
            <text class="summary" :class="{ pending: item.alert }">{{ item.value }}</text>
            <text class="arrow">›</text>
          </view>
        </view>
      </view>
      <view class="heading">社区服务</view>
      <view class="panel">
        <button class="service" @click="go('/pages/cyber/index')">赛博 <text>›</text></button>
        <button v-if="auth.isCommittee" class="service" @click="go('/pages/approvals/index')">待我审批 <text>›</text></button>
        <button v-if="auth.isCommittee" class="service" @click="go('/pages/claims/index')">报销 / 备用金 <text>›</text></button>
        <button class="service" @click="expanded = !expanded">财务报表 <text>{{ expanded ? '收起' : '展开' }}</text></button>
        <view v-if="expanded" class="reports">
          <view v-if="reportError" @click="loadReports">加载失败，点击重试</view>
          <view v-else-if="!reports.length" class="muted">暂无已生成报表</view>
          <view v-for="item in reports" :key="item.id" class="list-item" @click="go('/pages/reports/detail?id=' + item.id)">
            {{ item.year }} 年{{ item.period_type === 'YEAR' ? '度' : '第 ' + item.quarter + ' 季度' }}
            <view class="muted">收入 ¥{{ item.total_income }} · 支出 ¥{{ item.total_expense }}</view>
          </view>
          <button v-if="hasMore" class="btn btn--secondary" @click="more">加载更多</button>
          <view v-else-if="reports.length" class="muted">没有更多了，共 {{ total }} 条</view>
        </view>
      </view>
      <button class="logout" @click="logout">退出登录</button>
    </view>
  </ThemeRoot>
</template>

<script setup>
import { ref, computed } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { api } from '@/utils/api'
import { usePaging } from '@/utils/paging'
import { useAuthStore } from '@/store/auth'
import { useThemeStore } from '@/store/theme'
import { MP_USER_ENTRIES, maskPhone, isOwner, housingUrl } from '@/utils/menu'
import ThemeRoot from '@/components/ThemeRoot.vue'
import MyAvatar from '@/components/MyAvatar.vue'

const auth = useAuthStore()
const theme = useThemeStore()
const housing = ref(null)
const verified = ref(false)
const expanded = ref(false)
const reportError = ref(false)
const { items: reports, total, hasMore, loadMore, reset } = usePaging({ fetch: params => api.reports(params) })
const groups = computed(() => {
  const units = housing.value?.units || []
  const owners = units.filter(isOwner)
  const count = owners.reduce((n, u) => n + (u.residents?.length || 0), 0)
  const pending = housing.value?.pending_review_count || 0
  const home = [
    { key:'home', label:'我的房屋', url:housingUrl(), value:units.length ? units.length + ' 套' : '去关联' },
    { key:'verify', label:'身份认证', url:housingUrl('auth'), value:owners.length ? '已认证' : units.length ? '已关联' : '去认证' },
    { key:'people', label:'同住管理', url:housingUrl('manage'), alert:!!pending,
      value:pending ? pending + ' 条待处理' : owners.length ? count + ' 位同住人' : units.length ? '我的同住关系' : '申请加入' }
  ]
  if (!housing.value) home.forEach(row => { row.value = '查看' })
  const settings = MP_USER_ENTRIES.map(row => ({ ...row, value:row.key === 'paint' ? theme.list.find(t => t.key === theme.current)?.name : '' }))
  return [{ name:'我的家', rows:home }, { name:'账号与偏好', rows:settings }]
})
function go(url) { uni.navigateTo({ url }) }
async function loadReports() {
  reportError.value = false
  try { await reset() } catch { reportError.value = true }
}
async function more() {
  try { await loadMore() } catch { uni.showToast({ title:'加载失败，请重试', icon:'none' }) }
}
onShow(async () => {
  await Promise.all([
    auth.fetchMe().catch(() => null),
    api.housing().then(data => { housing.value = data }).catch(() => { housing.value = null }),
    api.profile().then(p => { verified.value = !!(p.can_show_real_name || p.real_name) }).catch(() => { verified.value = false }),
    loadReports()
  ])
})
function logout() {
  uni.showModal({ title:'退出登录', content:'退出后需要重新登录，确认退出吗？', success:async res => {
    if (!res.confirm) return
    try { await api.logout() } catch { /* 即使离线也清除本机登录态 */ }
    auth.clear()
    uni.reLaunch({ url:'/pages/login/index' })
  } })
}
</script>
<style scoped>
.personal { min-height:100vh; box-sizing:border-box; padding:20rpx 32rpx 60rpx; }
.neon { background:radial-gradient(ellipse at 10% 8%,var(--glass),transparent 55%); }
.nameplate,.panel,.logout { border:1px solid var(--line); border-radius:var(--radius-lg); background:var(--surface); overflow:hidden; }
.bento .panel,.bento .logout,.bento .nameplate { border-color:transparent; }
.nameplate { display:flex; align-items:center; gap:24rpx; background:var(--hero); position:relative; isolation:isolate; padding:32rpx; min-height:172rpx; }
.sky { position:absolute; inset:0; width:100%; height:100%; z-index:-1; }
.who { max-width:62%; }
.nickname { font-size:40rpx; font-weight:700; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.phone { font-size:27rpx; margin:6rpx 0 14rpx; }
.badges { display:flex; gap:10rpx; flex-wrap:wrap; }
.tag { padding:6rpx 12rpx; background:var(--surface); color:var(--accent-text); }
.tag.is-success { background:var(--success-bg); color:var(--success); }
.heading { margin:38rpx 6rpx 16rpx; font-size:30rpx; font-weight:650; }
.terminal .heading::before { content:"// "; color:var(--accent); }
.settings-item,.service { display:flex; align-items:center; min-height:108rpx; gap:20rpx; margin:0 26rpx; font-size:30rpx; }
.settings-item + .settings-item,.service + .service { border-top:1px solid var(--line); }
.glyph { width:62rpx; height:62rpx; display:flex; align-items:center; justify-content:center; border-radius:var(--radius-sm); background:var(--glass); }
.glyph image { width:40rpx; height:40rpx; }
.bento .glyph { background:var(--surface-tint); }
.bento .verify,.bento .lock { background:var(--success-bg); }
.bento .people { background:var(--warning-bg); }
.terminal .glyph { background:transparent; }
.terminal .nameplate { border-color:var(--accent); }
.neon .panel { background:var(--overlay); box-shadow:var(--inset-highlight); }
.arrow { color:var(--muted); font-size:40rpx; }
.nameplate .arrow { position:absolute; top:20rpx; right:24rpx; }
.summary,.service text { margin-left:auto; color:var(--muted); font-size:26rpx; }
.pending { color:var(--warning); background:var(--warning-bg); border-radius:var(--radius-md); padding:5rpx 12rpx; }
.pressed { opacity:.7; }
.panel .service { margin:0 26rpx; padding:0; border:0; background:transparent; color:var(--text); border-radius:0; font-weight:400; }
.panel .service + .service { border-top:1px solid var(--line); }
.service::after,.logout::after { border:0; }
.personal .logout { color:var(--danger); margin-top:36rpx; font-size:30rpx; min-height:92rpx; border-radius:var(--radius-lg); }
.reports { padding:10rpx 28rpx 30rpx; }
</style>
