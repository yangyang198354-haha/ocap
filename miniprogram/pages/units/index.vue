<template>
  <ThemeRoot :hide-tabs="view === 'owner'">
    <IdentityPane v-if="view === 'owner'" :prefill="prefill" />
    <ResidentApplication v-else-if="view === 'apply' || view === 'mine'" :records="view === 'mine'" />
    <AppealPane v-else-if="view === 'proof'" />
    <view v-else-if="error || !housing" class="wb">
      <UiState :loading="!error" :error="error ? '房屋信息加载失败' : ''" @retry="load" />
    </view>
    <view v-else class="housing">
      <RegistryMatchCard v-if="view === 'list' || view === 'auth'" @resolved="resolved" />
      <view v-if="confirmed && auth.ownerUnits?.length" class="card">
        <view class="title">认证成功，欢迎加入赛博红枫</view>
        <InviteEntry label="邀请邻居或家人加入 ›"/>
      </view>
      <view v-if="view === 'list' && units.length">
        <view class="intro">已关联 {{ units.length }} 套房屋 · 汇总身份：{{ housing.summary?.label }}</view>
        <view v-if="housing.real_names?.length" class="intro">真实姓名：{{ housing.real_names.join('、') }}</view>
        <view v-for="unit in units" :key="unit.unit_id" class="card house" @click="goHousing('detail', unit.unit_id)">
          <view class="sky">
            <image :src="'/static/me/' + theme.current + '.svg'" mode="scaleToFill" />
            <view class="card-head">红枫岭 <text class="tag">{{ unit.role_label }}</text></view>
            <view class="address">{{ unit.specific_part }}</view>
          </view>
          <view class="card-head facts">
            <text>{{ unit.unit_type_label }} · {{ unit.area_display }}</text>
            <text>{{ isOwner(unit) ? (unit.residents || []).length + ' 位同住人' : '查看详情' }} ›</text>
          </view>
        </view>
        <button class="btn btn--secondary add" @click="goHousing('auth')">＋ 关联其他房屋</button>
      </view>
      <view v-else-if="view === 'auth' || view === 'list'" id="certify">
        <view class="card">
          <view class="title">{{ units.length ? '已关联 ' + units.length + ' 套房屋' : '暂无已认证房屋' }}</view>
          <view class="muted">请选择您与房屋的关系</view>
        </view>
        <view class="card choice" @click="goHousing('owner')">
          <image :src="'/static/me/' + theme.current + '-home.svg'" />
          <view><view class="title">我是业主</view><view class="muted">核验本人名下的房屋或提交产权证明</view></view><text>›</text>
        </view>
        <view class="card choice" @click="goHousing('apply')">
          <image :src="'/static/me/' + theme.current + '-people.svg'" />
          <view><view class="title">我是同住人</view><view class="muted">提交申请，由产权业主确认</view></view><text>›</text>
        </view>
        <view class="card card-head" @click="goHousing('records')">认证记录 <text>›</text></view>
      </view>
      <view v-else-if="view === 'detail' && selected">
        <view class="card">
          <view class="muted">红枫岭</view>
          <view class="address">{{ selected.specific_part }}</view>
          <view class="card-head facts">房屋类型 <text>{{ selected.unit_type_label }}</text></view>
          <view class="card-head facts">建筑面积 <text>{{ selected.area_display }}</text></view>
          <view class="card-head facts">我的身份 <text class="tag">{{ selected.role_label }}</text></view>
          <view v-if="isOwner(selected)" class="facts">共有产权人：{{ (selected.co_owners || []).join('、') || '无' }}</view>
        </view>
        <button v-if="isOwner(selected)" class="btn" @click="inviteHouse">＋ 邀请同住人</button>
        <view v-if="isOwner(selected)" class="card card-head" @click="goHousing('manage', selected.unit_id)">
          同住管理 <text>{{ (selected.residents || []).length }} 人 · {{ selected.pending_application_count || 0 }} 条待处理 ›</text>
        </view>
        <ResidentPane v-else :housing="housing" :selected="selected" detail @refresh="load" />
      </view>
      <view v-else-if="view === 'records'">
        <view v-if="units.length" class="card">
          <view class="title">当前有效关系</view>
          <view v-for="unit in units" :key="unit.unit_id" class="card-head facts">{{ unit.specific_part }} <text>{{ unit.role_label }}</text></view>
        </view>
        <AppealPane records />
        <ResidentApplication records />
      </view>
      <ResidentPane v-else-if="view === 'manage' || view === 'review'" :housing="housing" :selected="selected"
        :review="view === 'review'" @refresh="load" />
      <view v-else class="card">该房屋已不在您的关联列表中</view>
    </view>
  </ThemeRoot>
</template>
<script setup>
import InviteEntry from '@/components/InviteEntry.vue'
import { computed, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import UiState from '@/components/UiState.vue'
import ThemeRoot from '@/components/ThemeRoot.vue'
import ResidentApplication from './components/ResidentApplication.vue'
import RegistryMatchCard from '@/components/RegistryMatchCard.vue'
import IdentityPane from './components/IdentityPane.vue'
import AppealPane from './components/AppealPane.vue'
import ResidentPane from './components/ResidentPane.vue'
import { api } from '@/utils/api'
import { goHousing, isOwner } from '@/utils/menu'
import { useAuthStore } from '@/store/auth'
import { useThemeStore } from '@/store/theme'
const theme = useThemeStore()
const auth = useAuthStore()
const titles = { list:'我的房屋', detail:'房屋详情', auth:'身份认证', proof:'提交证明材料', owner:'业主认证', apply:'同住申请',
  manage:'同住管理', review:'待处理申请', mine:'我的申请记录', records:'认证记录' }
const view = ref('list')
const requested = ref('')
const housing = ref(null)
const units = computed(() => housing.value?.units || [])
const selected = computed(() => units.value.find(u => String(u.unit_id) === requested.value))
const error = ref(false)
function inviteHouse() {
  uni.navigateTo({url:'/pages/invite/index?unit='+selected.value.unit_id})
}
function decodeQuery(value) {
  if (!value) return ''
  try {
    return decodeURIComponent(value)
  } catch {
    return String(value)
  }
}

const prefill = ref(null)
onLoad(query => {
  // 保留旧菜单、首页审批和绑定手机号后的回跳。
  if (query?.tab === 'appeal') view.value = 'proof'
  if (query?.tab === 'applications') view.value = 'apply'
  if (String(query?.certify) === '1' && Number(query.unit_id) > 0) {
    view.value = 'owner'
    prefill.value = { unitId:Number(query.unit_id), name:decodeQuery(query.name), unitLabel:decodeQuery(query.unit) }
  } else if (['1','true'].includes(String(query?.review))) view.value = 'review'
  else if (Object.keys(titles).includes(query?.view)) view.value = query.view
  requested.value = String(query?.unit || '')
  uni.setNavigationBarTitle?.({ title:titles[view.value] })
})
let version = 0
async function load() {
  if (['owner','apply','mine','proof'].includes(view.value)) return
  error.value=false
  const id = ++version
  try {
    const result = await api.housing()
    if (id !== version) return
    housing.value = result
    error.value = false
  } catch { if (id === version) error.value = true }
}
const confirmed=ref(false)
async function resolved(data) {
  confirmed.value=!!data?.succeeded
  await auth.fetchMe().catch(() => null)
  await load()
}
onShow(load)
</script>
<style scoped>
.housing { padding-bottom:calc(40rpx + env(safe-area-inset-bottom)); }
.intro { color:var(--muted); margin:var(--ui-gap) var(--ui-gutter); font-size:var(--ui-note); }
.housing .house { padding:0; overflow:hidden; }
.sky { position:relative; isolation:isolate; background:var(--profile-sky,var(--hero)); padding:26rpx; }
.sky image { position:absolute; inset:0; width:100%; height:100%; z-index:-1; }
.address { font-size:36rpx; font-weight:650; margin:22rpx 0; overflow-wrap:anywhere; }
.sky .address { max-width:68%; }
.tag { background:var(--surface); color:var(--accent-text); }
.facts { padding:26rpx 0; border-top:1px solid var(--line); }
.house .facts { padding:26rpx; font-size:26rpx; }
.add { margin:32rpx 24rpx; }
.choice { display:flex; gap:22rpx; align-items:center; }
.choice image { width:48rpx; height:48rpx; flex:none; }
.choice text { margin-left:auto; font-size:40rpx; }
</style>
