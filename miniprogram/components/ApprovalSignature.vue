<!-- MOD-SIG-06：详情内展开签字界面，避免原生canvas被普通浮层覆盖。 -->
<template>
  <view class="card">
    <view class="title">{{ action === 'APPROVE' ? '通过审批并签字' : '拒绝审批并签字' }}</view>
    <view>{{ timeline.subject_title }}</view>
    <view class="muted">第 {{ timeline.revision }} 轮 · 第 {{ timeline.current_step_order }} 步</view>
    <textarea v-model="comment" :disabled="busy" maxlength="500" class="field signature-comment" :placeholder="action === 'REJECT' ? '请填写拒绝原因（必填）' : '审批意见（可选，最多500字）'" />
    <view class="row">
      <button class="signature-action" size="mini" :disabled="busy" @click="mode = 'draw'; confirmed = false">本次手写</button>
      <button class="signature-action" v-if="saved?.version" size="mini" :disabled="busy" @click="mode = 'reuse'; confirmed = false">复用本人保存的签字</button>
    </view>
    <SignaturePad v-if="mode === 'draw'" :model-value="drawing" :disabled="busy" @update:model-value="updateDrawing" />
    <image v-else :src="saved.preview" class="signature-preview" mode="aspectFit" />
    <checkbox-group class="signature-check" v-if="mode === 'draw'" @change="saveForLater = $event.detail.value.includes('save')">
      <label><checkbox value="save" :checked="saveForLater" :disabled="busy || !templateReady" />保存为本人以后复用的签字（替换当前一份）</label>
    </checkbox-group>
    <checkbox-group class="signature-check" @change="confirmed = $event.detail.value.includes('confirm')">
      <label><checkbox value="confirm" :checked="confirmed" :disabled="busy" />我已核对本单、步骤和签字，确认本人{{ action === 'APPROVE' ? '通过' : '拒绝' }}本次审批</label>
    </checkbox-group>
    <view v-if="error" class="muted">{{ error }}</view>
    <button class="btn signature-action" :disabled="busy || !timeline.can_decide" :loading="busy" @click="submit">签字并确认{{ action === 'APPROVE' ? '通过' : '拒绝' }}</button>
    <button class="signature-action" :disabled="busy" @click="$emit('cancel')">取消</button>
  </view>
</template>
<script setup>
import { onMounted, ref } from 'vue'
import { api } from '@/utils/api'
import SignaturePad from './SignaturePad.vue'
const props = defineProps({ timeline: { type: Object, required: true }, action: { type: String, required: true } })
const emit = defineEmits(['done', 'cancel', 'refresh'])
const drawing = ref(null), saved = ref(null), templateReady = ref(false), mode = ref('draw'), busy = ref(false), error = ref(''), confirmed = ref(false), saveForLater = ref(false), comment = ref('')
function updateDrawing(value) {
  drawing.value = value
  confirmed.value = false
}
async function loadTemplate() {
  try { saved.value = await api.signatureTemplate(); templateReady.value = true }
  catch { templateReady.value = false }
}
async function submit() {
  if (busy.value) return
  error.value = ''
  if (!confirmed.value || (mode.value === 'draw' && !drawing.value)) { error.value = '请完成签字并确认本次审批'; return }
  if (props.action === 'REJECT' && !comment.value.trim()) { error.value = '请填写拒绝原因'; return }
  busy.value = true
  const signature = { signature_confirmed: true, step_order: props.timeline.current_step_order }
  if (mode.value === 'reuse') signature.template_version = saved.value.version
  else {
    signature.drawing = drawing.value; signature.save_signature = saveForLater.value
    if (saveForLater.value) signature.save_expected_version = saved.value?.version || null
  }
  try { emit('done', await api.decide(props.timeline.id, props.action, comment.value, signature)) }
  catch (e) {
    error.value = e.message || '处理失败'
    if (e.status === 409 || !e.status) {
      confirmed.value = false; await loadTemplate(); emit('refresh')
      error.value += '；请核对最新审批记录后重新确认，不会自动重试。'
    }
  } finally { busy.value = false }
}
onMounted(loadTemplate)
</script>
<style scoped>
.signature-preview { display:block; width:280px; max-width:100%; height:112px; background:white }
.signature-action { margin-top:16rpx }
.signature-check { margin:20rpx 0 }
.row { margin:16rpx 0 }
.signature-comment { width:100% }
</style>
