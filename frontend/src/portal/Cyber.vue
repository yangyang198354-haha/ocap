<template>
  <section class="card">
    <h1>赛博</h1>
    <p>{{ capability.notice }}</p>
    <p>语音最长60秒，浏览器录音会转为WAV上传识别。</p>
    <label><input v-model="confirmed" type="checkbox">我已阅读并同意本次记录用途</label>
    <p v-if="!capability.eligible">请绑定手机号并完成有效业主或同住人认证。</p>
    <el-input v-model="question" type="textarea" maxlength="2000" :rows="4" aria-label="问题" />
    <el-button :disabled="busy || !confirmed || !capability.eligible" @click="send">发送</el-button>
    <el-button :disabled="busy || !confirmed || !capability.eligible" @click="record">{{ recording ? '停止录音并提问' : '语音提问' }}</el-button>
    <el-button v-if="busy" @click="cancel">停止回答</el-button>
    <p role="status">{{ state }}</p><pre style="white-space: pre-wrap">{{ answer }}</pre>
    <p v-for="(source, index) in sources" :key="index">来源 {{ source.source_id }} · {{ source.locator }} · {{ source.source_date || '时间未知' }}</p>
  </section>
</template>
<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { cyberApi } from '@/shared/api'
import { streamAnswer } from '@/shared/cyberStream'
import { toWav } from '@/shared/cyberAudio'
const capability = ref({}), confirmed = ref(false), question = ref(''), answer = ref(''), sources = ref([]), state = ref(''), busy = ref(false), recording = ref(false)
let current, recorder, media, timer, leaving = false, voiceGeneration = 0
onMounted(async () => { try { const result = await cyberApi.capabilities(); if (!leaving) capability.value = result } catch (error) { if (!leaving) state.value = error.message } })
async function send() {
  if (leaving) return
  if (!question.value.trim() || busy.value || !confirmed.value || !capability.value.eligible) { state.value = '请输入问题并确认告知'; return }
  busy.value = true; answer.value = ''; sources.value = []; state.value = '回答中'
  voiceGeneration++
  if (recording.value) {
    if (recorder?.state === 'recording') { recorder.onstop = null; recorder.stop() }
    clearTimeout(timer); media?.getTracks().forEach(track => track.stop()); recording.value = false
  }
  const request = { controller: new AbortController(), cancelled: false, id: null }
  current = request
  try {
    const response = await cyberApi.ask({ question: question.value.trim(), notice_version: capability.value.notice_version, client_request_id: crypto.randomUUID() })
    request.id = response.id
    if (leaving || request.cancelled || current !== request) { try { await cyberApi.cancel(request.id) } catch {} return }
    await streamAnswer(request.id, event => {
      if (leaving || request.cancelled || current !== request) return
      if (event.type === 'delta') answer.value += event.data.text
      if (event.type === 'sources') sources.value = event.data.sources
      if (event.type === 'done') { state.value = '已完成'; request.id = null }
    }, request.controller.signal)
  } catch (error) { if (!leaving && !request.cancelled && current === request) state.value = `未完成：${error.message}` }
  finally { if (current === request) { busy.value = false; current = null } }
}
async function cancel() {
  const request = current
  if (!request) return
  request.cancelled = true; request.controller.abort(); current = null
  if (!leaving) { busy.value = false; state.value = '已停止，回答未完成' }
  if (request.id) { try { await cyberApi.cancel(request.id) } catch {} }
}
async function record() {
  if (leaving) return
  if (recording.value) { recorder.stop(); return }
  const generation = ++voiceGeneration
  const valid = () => !leaving && generation === voiceGeneration
  let capturedMedia
  try {
    if (!navigator.mediaDevices || !window.MediaRecorder) throw new Error('此浏览器不支持录音')
    capturedMedia = await navigator.mediaDevices.getUserMedia({ audio: true })
    if (!valid()) { capturedMedia.getTracks().forEach(track => track.stop()); return }
    media = capturedMedia
    const mime = ['audio/webm', 'audio/mp4'].find(type => MediaRecorder.isTypeSupported(type))
    if (!mime) throw new Error('浏览器录音格式不可用')
    const activeRecorder = new MediaRecorder(capturedMedia, { mimeType: mime }); recorder = activeRecorder; const parts = []
    activeRecorder.ondataavailable = event => parts.push(event.data)
    activeRecorder.onstop = async () => {
      clearTimeout(timer); capturedMedia.getTracks().forEach(track => track.stop()); if (valid()) recording.value = false
      if (!valid()) return
      try {
        const wav = await toWav(new Blob(parts, { type: mime }))
        if (!valid()) return
        const form = new FormData(); form.append('audio', wav, 'voice.wav'); form.append('notice_version', capability.value.notice_version)
        const result = await cyberApi.transcribe(form)
        if (!valid()) return
        question.value = result.text; await send()
      } catch (error) { if (valid()) state.value = `语音失败：${error.message}` }
    }
    activeRecorder.start(); recording.value = true; timer = setTimeout(() => activeRecorder.stop(), 59000)
  } catch (error) { capturedMedia?.getTracks().forEach(track => track.stop()); if (valid()) state.value = `录音失败：${error.message}` }
}
onBeforeUnmount(() => { leaving = true; voiceGeneration++; cancel(); clearTimeout(timer); if (recorder?.state === 'recording') { recorder.onstop = null; recorder.stop() } media?.getTracks().forEach(track => track.stop()) })
</script>
<style scoped>
.card { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
h1, p, pre, .el-textarea { width: 100%; overflow-wrap: anywhere; }
</style>
