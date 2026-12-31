<template>
  <el-drawer v-if="record" :model-value="true" title="申请进度" size="min(94vw,460px)" append-to-body @close="$emit('close')">
    <div class="personal-stack">
      <h2>{{ record.unit?.specific_part }}</h2>
      <strong>{{ appeal ? '业主身份核验申请' : '同住申请' }}</strong>
      <el-timeline>
        <el-timeline-item :timestamp="formatDateTime(appeal ? record.submitted_at : record.created_at)" type="success">已提交</el-timeline-item>
        <el-timeline-item :timestamp="finished ? formatDateTime(finished) : ''">
          {{ statusLabel(appeal?'appeal':'application',record.status) }}
          <p v-if="record.status==='PENDING'">等待{{ appeal ? '管理员审核' : '产权业主确认' }}</p>
          <p v-if="record.reject_reason">驳回原因：{{ record.reject_reason }}</p>
          <p v-if="record.decision_note">处理备注：{{ record.decision_note }}</p>
        </el-timeline-item>
      </el-timeline>
    </div>
  </el-drawer>
</template>
<script setup>
import { computed } from 'vue'
import { formatDateTime } from '@/shared/format'
import { statusLabel } from '@/shared/labels'
const props = defineProps({ record:Object, appeal:Boolean })
defineEmits(['close'])
const finished = computed(() => props.record?.decided_at || props.record?.withdrawn_at)
</script>
