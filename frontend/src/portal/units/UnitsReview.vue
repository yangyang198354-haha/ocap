<!-- MOD-123：待我确认的同住人申请。 -->
<template>
  <div>
    <div id="review" class="card">
      <h2 class="title">{{ RESIDENT_REVIEW_TITLE }} <el-badge v-if="toReview.length" :value="toReview.length" /></h2>
      <p v-if="!toReview.length" class="muted">暂无待确认的同住人申请</p>
      <div v-for="item in toReview" :key="item.id" class="row list-item-top">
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
      <p v-if="!approved.length" class="muted">暂无已通过的同住人申请</p>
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
defineProps({ managed:Boolean })
const store = useHousingStore()
const { toReview } = storeToRefs(store)
const approved = ref([])

async function loadApproved() {
  approved.value = await unitApi.approvedResidentApplications().catch(e => { ElMessage.error(errorText(e)); return [] })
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

onMounted(async () => {
  try {
    await Promise.all([store.loadLists(), loadApproved()])
  } catch (e) {
    ElMessage.error(errorText(e))
  }
})
</script>
