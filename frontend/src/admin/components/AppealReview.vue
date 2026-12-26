<template>
  <el-drawer v-model="open" class="appeal-review" :title="'申诉详情 · #' + row?.id"
             size="min(510px, 100%)" :close-on-click-modal="false" :show-close="!busy"
             :close-on-press-escape="!busy" destroy-on-close>
    <template v-if="row">
      <AdminStatusTag :tone="appealTone[row.status]">{{ statusLabel('appeal', row.status) }}</AdminStatusTag>
      <dl>
        <dt>申请人</dt><dd>{{ row.applicant?.nickname || '未设置' }}<span v-if="row.applicant?.account_no || row.applicant?.id"> · {{ row.applicant.account_no || row.applicant.id }}</span></dd>
        <dt>联系电话</dt><dd>{{ maskedPhone }}</dd>
        <dt>产权人姓名</dt><dd>{{ row.owner_name || '未提供' }}</dd>
        <dt>专有部分</dt><dd>{{ row.unit?.specific_part || row.unit_id }}</dd>
        <dt>申诉时间</dt><dd>{{ formatDateTime(row.submitted_at) }}</dd>
        <template v-if="row.decided_at"><dt>处理时间</dt><dd>{{ formatDateTime(row.decided_at) }}</dd></template>
        <template v-if="row.reject_reason"><dt>拒绝原因</dt><dd>{{ row.reject_reason }}</dd></template>
        <template v-if="row.decision_note"><dt>处理备注</dt><dd>{{ row.decision_note }}</dd></template>
      </dl>
      <p v-if="row.status === 'PENDING' && row.applicant?.has_phone === false" class="warning">通过后清册只写姓名、不写联系电话</p>
      <h3>证明材料 · {{ row.proof?.length || 0 }} 份</h3>
      <ProofThumbs v-if="row.proof?.length" :proofs="row.proof" :max="row.proof.length" />
      <p v-else class="muted">无证明材料</p>
      <template v-if="row.status === 'PENDING'">
        <h3>处理备注</h3>
        <el-input v-model="notes[row.id]" type="textarea" :rows="4" maxlength="500" show-word-limit
                  aria-label="处理备注" placeholder="处理备注（选填）" :disabled="busy" />
      </template>
    </template>
    <template v-if="row?.status === 'PENDING'" #footer>
      <el-button type="danger" plain :disabled="busy" @click="decide('REJECT')">拒绝</el-button>
      <el-button type="primary" :disabled="busy" @click="decide('APPROVE')">通过</el-button>
    </template>
  </el-drawer>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { admin } from '@/shared/api'
import { formatDateTime, errorText } from '@/shared/format'
import { statusLabel } from '@/shared/labels'
import ProofThumbs from '../parts/ProofThumbs.vue'
import AdminStatusTag from './AdminStatusTag.vue'
import { appealTone } from './recordLayout'

const row = defineModel({ type: Object, default: null })
const emit = defineEmits(['decided'])
const open = computed({
  get: () => Boolean(row.value),
  set: value => { if (!value) row.value = null }
})
const notes = reactive({})
const busy = ref(false)
const maskedPhone = computed(() => {
  const phone = row.value?.applicant?.phone
  return phone ? String(phone).replace(/(\d{3})\d{4}(\d{4})/, '$1****$2') : '未绑定'
})

async function decide(decision) {
  const current = row.value
  if (busy.value || current?.status !== 'PENDING') return
  const note = notes[current.id]?.trim() || undefined
  const target = `#${current.id} · ${current.owner_name || current.applicant?.nickname || '未提供姓名'} · ${current.unit?.specific_part || current.unit_id}`
  busy.value = true
  try {
    let reason
    if (decision === 'REJECT') {
      const { value } = await ElMessageBox.prompt(`${target}，请输入拒绝原因（必填，≤500 字）`, '拒绝申诉', {
        inputValidator: text => Boolean(text?.trim()) && text.length <= 500 || '请填写 1 至 500 字的拒绝原因',
        confirmButtonText: '确认拒绝', confirmButtonClass: 'button-confirm-danger', cancelButtonText: '返回核对'
      })
      reason = value.trim()
    } else {
      await ElMessageBox.confirm(`确认通过 ${target} 的产权申诉并更新清册？`, '通过申诉', {
        confirmButtonText: '确认通过', cancelButtonText: '返回核对', type: 'warning'
      })
    }
    if (row.value?.id !== current.id) return
    const result = await admin.decideAppeal(current.id, decision, reason, note)
    delete notes[current.id]
    open.value = false
    ElMessage.success('已处理')
    if (result?.registry_update?.notice) ElMessage.warning(result.registry_update.notice)
    emit('decided')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(errorText(error))
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
dl { display: grid; grid-template-columns: auto 1fr; gap: 14px 18px; padding-bottom: 20px; border-bottom: 1px solid var(--line) }
dt { color: var(--muted); }
dd { margin: 0; overflow-wrap: anywhere }
h3 { font-size: 15px; margin: 22px 0 12px }
.warning { color: var(--warning); }
</style>
