<!-- MOD-123：待我确认的同住人申请。 -->
<template>
  <div>
    <div id="review" class="card">
      <h2 class="title">{{ RESIDENT_REVIEW_TITLE }} <el-badge v-if="toReview.length" :value="toReview.length" /></h2>
      <p v-if="pendingError" role="alert">待处理申请加载失败 <el-button @click="loadPending">重试</el-button></p>
      <p v-else-if="loading" role="status">正在加载…</p>
      <p v-else-if="!toReview.length" class="muted">暂无待确认的同住人申请</p>
      <div v-for="item in loading || pendingError ? [] : toReview" :key="item.id" class="row list-item-top">
        <span>
          <router-link v-if="item.applicant?.id" :to="`/users/${item.applicant.id}/profile`">{{ item.applicant?.nickname || item.applicant?.account_no }}</router-link>
          <template v-else>{{ item.applicant?.nickname || item.applicant?.account_no }}</template>
          → {{ item.unit?.specific_part }}
        </span>
        <span class="muted">{{ formatDateTime(item.created_at) }}</span>
        <ReviewActions v-if="managed" :item="item" @updated="loadApproved" />
        <template v-else>
        <el-button size="small" type="success" @click="decideResident(item.id, 'APPROVE')">通过</el-button>
        <el-button size="small" type="danger" @click="decideResident(item.id, 'REJECT')">拒绝</el-button>
        </template>
      </div>
    </div>

    <div class="card">
      <h2 class="title">已通过记录</h2>
      <p v-if="historyError" role="alert">已通过记录加载失败 <el-button @click="loadApproved">重试</el-button></p>
      <p v-else-if="!approved" role="status">正在加载…</p>
      <p v-else-if="!approved.length" class="muted">暂无已通过的同住人申请</p>
      <div v-for="item in approved" :key="item.id" class="list-item-top">
        <div class="row">
          <span>
            <router-link v-if="item.applicant?.id" :to="`/users/${item.applicant.id}/profile`">{{ item.applicant?.nickname || item.applicant?.account_no }}</router-link>
            <template v-else>{{ item.applicant?.nickname || item.applicant?.account_no }}</template>
            → {{ item.unit?.specific_part }}
          </span>
          <el-tag size="small" type="success">通过</el-tag>
        </div>
        <div class="muted">申请人实名：{{ item.applicant_name || '—' }}</div>
        <div class="muted">提交 {{ formatDateTime(item.created_at) }} · 处理 {{ item.decided_at ? formatDateTime(item.decided_at) : '—' }}</div>
        <div class="muted">处理备注：{{ item.decision_note || '—' }}</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { RESIDENT_REVIEW_TITLE } from '../../../../shared/portal-titles.mjs'
import { onMounted, ref } from 'vue'
import { storeToRefs } from 'pinia'
import { ElMessage } from 'element-plus'
import { unitApi } from '@/shared/api'
import { errorText, formatDateTime } from '@/shared/format'
import { useHousingStore } from '@/stores/housing'

import ReviewActions from './ReviewActions.vue'
const props = defineProps({ managed:Boolean, mobile:Boolean })
const store = useHousingStore()
const { toReview } = storeToRefs(store)
const approved = ref(null)
const historyError = ref(false)
const pendingError = ref(false)
const loading = ref(false)

async function loadApproved() {
  historyError.value = false
  approved.value = null
  try {
    const data = await unitApi.approvedResidentApplications()
    approved.value = data?.results || data || []
  } catch (e) {
    if (props.mobile) historyError.value = true
    else {
      ElMessage.error(errorText(e))
      approved.value = []
    }
  }
}

async function loadPending() {
  loading.value = true
  pendingError.value = false
  try {
    if (!props.mobile) return await store.loadLists()
    const data = await unitApi.residentApplicationsToReview()
    store.toReview = data?.results || data || []
    store.reviewLoaded = true
  } catch { pendingError.value = true }
  finally { loading.value = false }
}

async function decideResident(id, action) {
  try {
    await unitApi.decideResidentApplication(id, action)
    ElMessage.success('已处理')
    // 通过 refresh 同步更新侧栏角标（AC-214-03），并复查刚通过的记录
    await Promise.all([store.refresh(), loadApproved()])
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

onMounted(() => {
  loadPending()
  loadApproved()
})
</script>
