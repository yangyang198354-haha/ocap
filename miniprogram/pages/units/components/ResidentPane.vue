<template>
  <view>
    <view v-if="review">
      <view v-if="owns" id="review" class="card">
        <view class="title">{{ RESIDENT_REVIEW_TITLE }}</view>
        <view v-if="failed" @click="load">加载失败，点击重试</view>
        <view v-else-if="!pending" class="muted">加载中…</view>
        <view v-else-if="!pending.length" class="muted">暂无待确认的同住人申请</view>
        <view v-for="item in pending" :key="item.id" class="list-item">
          <view>{{ item.applicant?.nickname || item.applicant?.account_no }} → {{ item.unit?.specific_part }}</view>
          <view class="muted mt-16">{{ formatDateTime(item.created_at) }}</view>
          <view class="row mt-16">
            <button class="btn btn--secondary" :disabled="busy" @click="decide(item,'REJECT')">拒绝</button>
            <button class="btn" :disabled="busy" @click="decide(item,'APPROVE')">通过</button>
          </view>
        </view>
        <view class="title mt-16">已通过记录</view>
        <view v-if="historyError" class="link" @click="load">已通过记录加载失败，点击重试</view>
        <view v-else-if="!approved.length" class="muted">暂无已通过的同住人申请</view>
        <view v-for="item in approved" :key="item.id" class="list-item">
          <text>{{ item.applicant?.nickname || item.applicant?.account_no }} → {{ item.unit?.specific_part }}</text>
          <view class="muted">申请人实名：{{ item.applicant_name || '—' }}</view>
          <view class="muted">提交 {{ formatDateTime(item.created_at) }} · 处理 {{ formatDateTime(item.decided_at) || '—' }}</view>
          <view class="muted">处理备注：{{ item.decision_note || '—' }}</view>
        </view>
      </view>
      <view v-else class="card">暂无可审批的房屋</view>
    </view>
    <view v-else>
      <view v-if="!detail">
        <view v-if="owns" class="card card-head" @click="goHousing('review')">
          待处理申请 <text class="tag is-warning">{{ housing.pending_review_count || 0 }} 条 ›</text>
        </view>
        <picker v-if="current" :range="housing.units" range-key="specific_part" :value="index" @change="switchUnit">
          <view class="card card-head">{{ current.specific_part }} <text>{{ current.role_label }} ▾</text></view>
        </picker>
        <view v-else class="card muted">暂无同住关系，您可以申请加入房屋。</view>
        <view v-if="isOwner(current)" class="card">
          <view class="title">同住成员 · {{ members.length }}</view>
          <view v-if="!members.length" class="muted">暂无同住成员</view>
          <view v-for="r in members" :key="r.user_id" class="member card-head" @click="memberId = memberId === r.user_id ? null : r.user_id">
            {{ r.nickname || r.account_no }} <text class="more">{{ memberId === r.user_id ? '收起' : '详情 ›' }}</text>
          </view>
          <view v-if="member" class="list-item">
            <view class="title">{{ member.nickname || member.account_no }}</view>
            <view class="muted">实名：{{ member.real_name || '—' }} · {{ member.account_no }}</view>
            <view v-if="member.joined_at" class="muted">加入时间 {{ formatDateTime(member.joined_at) }}</view>
            <button class="btn btn--danger mt-16" :disabled="busy" @click="remove">移除同住人</button>
          </view>
        </view>
      </view>
      <view v-if="current?.role === 'RESIDENT'" class="card">
        <view class="card-head">我的同住关系 <text class="tag is-success">已关联</text></view>
        <button class="btn btn--danger mt-16" :disabled="busy" @click="leave">退出该房屋</button>
      </view>
      <view v-if="!detail">
        <view class="card card-head" @click="goHousing('mine')">我的申请记录 <text>›</text></view>
        <button class="btn join" @click="goHousing('apply')">＋ {{ current ? '申请加入其他房屋' : '申请加入房屋' }}</button>
      </view>
    </view>
  </view>
</template>
<script setup>
import { RESIDENT_REVIEW_TITLE } from '../../../../shared/portal-titles.mjs'
import { ref, computed, watch } from 'vue'
import { useAuthStore } from '@/store/auth'
import { api } from '@/utils/api'
import { confirmDanger } from '@/utils/confirm'
import { formatDateTime } from '@/utils/labels'
import { goHousing, isOwner } from '@/utils/menu'
const props = defineProps({ housing:Object, selected:Object, review:Boolean, detail:Boolean })
const emit = defineEmits(['refresh'])
const auth = useAuthStore()
const busy = ref(false)
const historyError = ref(false)
const approved = ref([])
const pending = ref(null)
const failed = ref(false)
const owns = computed(() => props.housing.units.some(isOwner))
const unitId = ref(props.selected?.unit_id)
const memberId = ref(null)
const index = computed(() => Math.max(0, props.housing.units.findIndex(u => u.unit_id === unitId.value)))
const current = computed(() => props.housing.units[index.value])
const members = computed(() => current.value?.residents || [])
const member = computed(() => members.value.find(r => r.user_id === memberId.value))
const toast = title => uni.showToast({ title, icon:'none' })
function switchUnit(e) {
  unitId.value = props.housing.units[Number(e.detail.value)].unit_id
  memberId.value = null
}
async function load() {
  if (!props.review || !owns.value) return
  failed.value = false
  historyError.value = false
  try {
    const [data, history] = await Promise.all([api.residentApplicationsToReview(), api.approvedResidentApplications().catch(() => { historyError.value = true; return [] })])
    approved.value = history.results || history
    pending.value = data.results || data
  } catch { failed.value = true }
}
watch(() => props.housing, load, { immediate:true })
async function run(task) {
  if (busy.value) return
  busy.value = true
  try {
    if (await task() === false) return
    memberId.value = null
    toast('已处理')
    emit('refresh')
  } catch (e) { toast(e.message) }
  finally { busy.value = false }
}
function decide(item, decision) {
  run(async () => {
    const ok = await new Promise(resolve => uni.showModal({
      title:decision === 'APPROVE' ? '同意加入' : '拒绝申请',
      content:(item.applicant?.nickname || item.applicant?.account_no) + ' 申请加入 ' + item.unit.specific_part,
      success:result => resolve(result.confirm), fail:() => resolve(false)
    }))
    if (!ok) return false
    await api.decideResidentApplication(item.id, decision)
    pending.value = pending.value.filter(p => p.id !== item.id)
  })
}
function remove() {
  const unit = current.value
  const person = member.value
  run(async () => {
    if (!await confirmDanger('removeResident', { name:unit.specific_part + ' · ' + (person.nickname || person.account_no) })) return false
    await api.removeResident(unit.unit_id, person.user_id)
  })
}
function leave() {
  const unit = current.value
  run(async () => {
    if (!await confirmDanger('leaveUnit', { name:unit.specific_part })) return false
    await api.leaveUnit(unit.unit_id)
    await auth.fetchMe().catch(() => null)
    if (props.detail) uni.navigateBack({ delta:1 })
  })
}
</script>
<style scoped>
.member { min-height:96rpx; border-top:1px solid var(--line); }
.member .more { font-size:26rpx; color:var(--accent-text); }
.join { margin:24rpx; }
.row .btn { flex:1; }
</style>
