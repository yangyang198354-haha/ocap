<!-- MOD-SIG-06：本人单份签字管理，不与文字签名档混用。 -->
<template>
  <view class="card">
    <view class="title">手写签名</view>
    <view class="muted">两端共用，每次复用须本人确认；更换或删除不影响已签单据。</view>
    <view v-if="error" class="ui-error">{{ error }}</view>
    <button v-if="error && !ready" class="btn btn--secondary" @click="load">重新加载签名</button>
    <image v-if="saved?.preview" :src="saved.preview" class="signature-preview" mode="aspectFit" />
    <view v-else-if="ready" class="ui-help">尚未保存手写签名</view>
    <template v-if="editing">
      <SignaturePad v-model="drawing" :disabled="busy" />
      <button class="btn signature-action" :disabled="busy" @click="save">保存本人签字</button>
      <button class="signature-action" :disabled="busy" @click="editing = false">取消</button>
    </template>
    <template v-else>
      <button class="btn signature-action" :disabled="busy || !ready" @click="drawing = null; editing = true">{{ saved?.version ? '重新手写并替换' : '手写并保存' }}</button>
      <button class="btn btn--danger signature-action" v-if="saved?.version" :disabled="busy" @click="remove">删除保存的签字</button>
    </template>
  </view>
</template>
<script setup>
import { onMounted, ref } from 'vue'
import { api } from '@/utils/api'
import SignaturePad from './SignaturePad.vue'
const saved = ref(null), drawing = ref(null), editing = ref(false), busy = ref(false), ready = ref(false), error = ref('')
async function load() {
  error.value=''
  try { saved.value = await api.signatureTemplate(); ready.value = true } catch (e) { error.value = e.message; ready.value = false }
}
async function save() {
  if (!drawing.value || busy.value) { error.value = '请手写本人姓名'; return }
  busy.value = true; error.value = ''
  try { saved.value = await api.saveSignatureTemplate(drawing.value, saved.value?.version || null); editing.value = false; drawing.value = null }
  catch (e) { error.value = e.message; if (e.status === 409) await load() }
  finally { busy.value = false }
}
function remove() {
  uni.showModal({ title: '删除保存的签字', content: '已签单据仍保留原签字，确认删除本人保存的签字？',
    success: async result => {
      if (!result.confirm || busy.value) return
      busy.value = true; error.value = ''
      try { await api.deleteSignatureTemplate(saved.value.version); saved.value = null }
      catch (e) { error.value = e.message; if (e.status === 409) await load() }
      finally { busy.value = false }
    } })
}
onMounted(load)
</script>
<style scoped>
.signature-preview { display:block; width:280px; max-width:100%; height:112px; background:white }
.signature-action { margin-top:16rpx }
</style>
