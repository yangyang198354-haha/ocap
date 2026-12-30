<!-- MOD-SIG-05：独立于文字签名档的本人手写签字管理。 -->
<template>
  <section class="card">
    <h2 class="title">审批手写签字</h2>
    <p class="muted">保存后可在 Web 和微信小程序复用，每次审批仍须本人确认。更换或删除不会修改已签单据。</p>
    <p v-if="error" role="alert">{{ error }} <el-button v-if="!ready" @click="load">重试</el-button></p>
    <img v-if="saved?.preview" :src="saved.preview" class="signature-preview" alt="本人保存的审批手写签字" />
    <p v-else-if="ready" class="muted">尚未保存审批手写签字</p>
    <template v-if="editing">
      <SignaturePad v-model="drawing" :disabled="busy" />
      <div class="row"><el-button type="primary" :loading="busy" @click="save">保存本人的签字</el-button><el-button :disabled="busy" @click="editing = false">取消</el-button></div>
    </template>
    <div v-else class="row">
      <el-button :disabled="busy || !ready" @click="drawing = null; editing = true">{{ saved?.version ? '重新手写并替换' : '手写并保存' }}</el-button>
      <el-button v-if="saved?.version" type="danger" :loading="busy" @click="remove">删除保存的签字</el-button>
    </div>
  </section>
</template>
<script setup>
import { onMounted, ref } from 'vue'
import { ElMessageBox } from 'element-plus'
import { approvalApi } from '@/shared/api'
import { errorText } from '@/shared/format'
import SignaturePad from '@/shared/SignaturePad.vue'
const saved = ref(null), drawing = ref(null), busy = ref(false), editing = ref(false), ready = ref(false), error = ref('')
async function load() {
  error.value = ''
  try { saved.value = await approvalApi.signatureTemplate(); ready.value = true }
  catch (e) { error.value = errorText(e); ready.value = false }
}
async function save() {
  if (!drawing.value || busy.value) { error.value = '请手写本人姓名'; return }
  busy.value = true; error.value = ''
  try { saved.value = await approvalApi.saveSignatureTemplate(drawing.value, saved.value?.version || null); editing.value = false; drawing.value = null }
  catch (e) { error.value = errorText(e); if (e.status === 409) await load() }
  finally { busy.value = false }
}
async function remove() {
  try { await ElMessageBox.confirm('删除本人保存的签字？已签单据将保留原签字。', '删除保存的签字', { type: 'warning' }) } catch { return }
  busy.value = true; error.value = ''
  try { await approvalApi.deleteSignatureTemplate(saved.value.version); saved.value = null }
  catch (e) { error.value = errorText(e); if (e.status === 409) await load() }
  finally { busy.value = false }
}
onMounted(load)
</script>
<style scoped>.signature-preview { display: block; width: min(100%, 360px); background: white; border: 1px solid var(--line); margin-bottom: 12px; }</style>
