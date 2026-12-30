<!-- MOD-SIG-05 / IFC-SIG-08：每次实际审批单/步骤签字确认。 -->
<template>
  <div class="approval-signature">
    <p v-if="loading">正在读取审批信息…</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <template v-if="timeline">
      <p><b>{{ timeline.subject_title }}</b></p>
      <p class="muted">第 {{ timeline.revision }} 轮 · 第 {{ timeline.current_step_order }} 步 · {{ action === 'APPROVE' ? '通过审批' : '拒绝审批' }}</p>
      <el-input v-model="comment" type="textarea" :rows="3" maxlength="500" show-word-limit :disabled="busy" placeholder="审批意见（可选，最多 500 字）" />
      <div class="row signature-options">
        <el-button :disabled="busy" :type="mode === 'draw' ? 'primary' : 'default'" @click="mode = 'draw'; confirmed = false">本次手写</el-button>
        <el-button v-if="saved?.version" :disabled="busy" :type="mode === 'reuse' ? 'primary' : 'default'" @click="mode = 'reuse'; confirmed = false">使用本人保存的签字</el-button>
      </div>
      <SignaturePad v-if="mode === 'draw'" v-model="drawing" :disabled="busy" @update:model-value="confirmed = false" />
      <img v-else :src="saved.preview" class="signature-preview" alt="本次审批将使用的本人签字" />
      <el-checkbox v-if="mode === 'draw'" v-model="saveForLater" :disabled="busy || !templateReady">保存为本人以后复用的签字（替换当前一份）</el-checkbox>
      <p><el-checkbox v-model="confirmed" :disabled="busy">我已核对本单、当前步骤及签字，确认本人{{ action === 'APPROVE' ? '通过' : '拒绝' }}本次审批</el-checkbox></p>
      <div class="row">
        <el-button :disabled="busy" @click="$emit('cancel')">取消</el-button>
        <el-button :type="action === 'APPROVE' ? 'success' : 'danger'" :loading="busy" :disabled="!timeline.can_decide" @click="submit">{{ action === 'APPROVE' ? '确认通过' : '确认拒绝' }}</el-button>
      </div>
    </template>
  </div>
</template>
<script setup>
import { onMounted, ref } from 'vue'
import { approvalApi } from '@/shared/api'
import { errorText } from '@/shared/format'
import SignaturePad from '@/shared/SignaturePad.vue'
const props = defineProps({ expectedStep:Number, expectedRevision:Number, initialComment:{type:String,default:''}, instanceId: { type: Number, required: true }, action: { type: String, required: true } })
const emit = defineEmits(['done', 'cancel', 'busy','changed'])
const timeline = ref(null), saved = ref(null), loading = ref(true), busy = ref(false), error = ref('')
const drawing = ref(null), mode = ref('draw'), confirmed = ref(false), saveForLater = ref(false), comment = ref(props.initialComment), templateReady = ref(false)
async function load() {
  loading.value = true
  try {
    const current = await approvalApi.instance(props.instanceId)
    if (props.expectedStep!=null && (!current.can_decide || current.current_step_order!==props.expectedStep || current.revision!==props.expectedRevision)) {
      timeline.value=null
      loading.value=false
      emit('changed')
      return
    }
    timeline.value=current
  } catch (e) { timeline.value=null; error.value = errorText(e) }
  try { saved.value = await approvalApi.signatureTemplate(); templateReady.value = true } catch { templateReady.value = false }
  loading.value = false
}
async function submit() {
  if (busy.value) return
  error.value = ''
  if (!confirmed.value || (mode.value === 'draw' && !drawing.value)) { error.value = '请完成签字并确认本次审批'; return }
  busy.value = true; emit('busy', true)
  const options = { signature_confirmed: true, step_order: timeline.value.current_step_order }
  if (mode.value === 'reuse') options.template_version = saved.value.version
  else {
    options.drawing = drawing.value
    options.save_signature = saveForLater.value
    if (saveForLater.value) options.save_expected_version = saved.value?.version || null
  }
  try { emit('done', await approvalApi.decide(props.instanceId, props.action, comment.value, options)) }
  catch (e) {
    error.value = errorText(e)
    if (e.status === 409 || !e.status) {
      confirmed.value = false
      await load()
      error.value += '；请核对最新审批记录后重新确认，不会自动重试。'
    }
  } finally { busy.value = false; emit('busy', false) }
}
onMounted(load)
</script>
<style scoped>.signature-options { margin: 14px 0; }.signature-preview { display: block; width: min(100%, 480px); background: white; }.approval-signature :deep(.el-checkbox__label) { white-space: normal; }</style>
