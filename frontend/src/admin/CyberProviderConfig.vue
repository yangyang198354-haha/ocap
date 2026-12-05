<template>
  <section class="card">
    <h1>赛博供应方配置</h1>
    <p role="status">{{ message }}</p>
    <p>供应方状态：<strong :class="configured ? 'ok' : 'warn'">{{ configured ? '已配置' : '未配置' }}</strong>
      <span v-if="capacityChanged" class="warn">（容量已变更，需重启生效）</span></p>

    <h2>供应方主机白名单</h2>
    <el-input v-model="form.hosts" placeholder="逗号分隔，如 api.example.com" style="width:100%" />

    <h2>模型服务</h2>
    <article v-for="kind in kinds" :key="kind.key" class="provider">
      <h3>{{ kind.label }}</h3>
      <el-input v-model="form[kind.key].base_url" placeholder="https://..." aria-label="base_url" style="width:100%" />
      <el-input v-model="form[kind.key].api_key" type="password" show-password placeholder="留空表示不修改；填写则替换" aria-label="api_key" style="width:100%" />
      <small v-if="masked[kind.key]">当前密钥：{{ masked[kind.key] }}</small>
      <el-input v-model="form[kind.key].model" placeholder="模型名（如 gpt-4o-mini）" aria-label="model" style="width:100%" />
    </article>

    <h2>容量参数（修改后需重启生效）</h2>
    <div class="capacity">
      <label>单文件上限（MiB）<el-input v-model.number="form.maxFileMb" type="number" min="1" max="60" /></label>
      <label>最大切块数 <el-input v-model.number="form.maxChunks" type="number" min="100" max="20000" /></label>
      <label>最大排队任务 <el-input v-model.number="form.maxQueued" type="number" min="1" max="100" /></label>
    </div>
    <div><el-button @click="save">保存配置</el-button></div>

    <h2>重启生效</h2>
    <p>Worker：{{ status.worker.active ? '运行中' : '未运行' }} · Backend：{{ status.backend.active ? '运行中' : '未运行' }}</p>
    <el-button :disabled="cooldown > 0" @click="restart('worker')">重启 Worker</el-button>
    <el-button :disabled="cooldown > 0" @click="restart('all')">重启全部</el-button>
    <span v-if="cooldown > 0">冷却中，{{ cooldown }} 秒后可再操作</span>
    <span v-if="polling">等待服务恢复…</span>
  </section>
</template>

<script setup>
// MOD-410: admin provider config page (IFC-418/419/420/421) — masked keys, save, restart + status poll.
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { cyberApi } from '@/shared/api'

const KINDS = ['llm', 'embed', 'asr', 'ocr']
const kinds = [
  { key: 'llm', label: '对话（LLM）' },
  { key: 'embed', label: '向量（EMBED）' },
  { key: 'asr', label: '语音（ASR）' },
  { key: 'ocr', label: '文字识别（OCR）' }
]
const message = ref('')
const configured = ref(false)
const initialCapacity = ref({ max_file_bytes: 0, max_chunks: 0, max_queued: 0 })
const masked = reactive({ llm: '', embed: '', asr: '', ocr: '' })
const form = reactive({
  hosts: '',
  llm: { base_url: '', api_key: '', model: '' },
  embed: { base_url: '', api_key: '', model: '' },
  asr: { base_url: '', api_key: '', model: '' },
  ocr: { base_url: '', api_key: '', model: '' },
  maxFileMb: 10, maxChunks: 5000, maxQueued: 20
})
const capacityChanged = computed(() =>
  Math.round(form.maxFileMb) * 1048576 !== initialCapacity.value.max_file_bytes ||
  Number(form.maxChunks) !== initialCapacity.value.max_chunks ||
  Number(form.maxQueued) !== initialCapacity.value.max_queued
)
const status = reactive({ worker: { active: false }, backend: { active: false } })
const cooldown = ref(0)
const polling = ref(false)
let cooldownTimer = null
let pollTimer = null
let pollDeadline = 0

function applyConfig(cfg) {
  configured.value = !!cfg.configured
  form.hosts = cfg.hosts || ''
  for (const k of KINDS) {
    form[k].base_url = (cfg[k] && cfg[k].base_url) || ''
    form[k].model = (cfg[k] && cfg[k].model) || ''
    form[k].api_key = ''
    masked[k] = (cfg[k] && cfg[k].api_key_masked) || ''
  }
  const cap = cfg.capacity || {}
  initialCapacity.value = {
    max_file_bytes: cap.max_file_bytes || 0,
    max_chunks: cap.max_chunks || 0,
    max_queued: cap.max_queued || 0
  }
  form.maxFileMb = Math.round((cap.max_file_bytes || 10485760) / 1048576)
  form.maxChunks = cap.max_chunks || 5000
  form.maxQueued = cap.max_queued || 20
}

async function load() {
  try {
    applyConfig(await cyberApi.providerConfig())
  } catch (error) { message.value = error.message }
}

async function save() {
  try {
    const payload = { hosts: form.hosts, capacity: {
      max_file_bytes: Math.round(form.maxFileMb) * 1048576,
      max_chunks: Number(form.maxChunks),
      max_queued: Number(form.maxQueued)
    } }
    for (const k of KINDS) {
      payload[k] = { base_url: form[k].base_url, api_key: form[k].api_key, model: form[k].model }
    }
    applyConfig(await cyberApi.saveProviderConfig(payload))
    message.value = '已保存；密钥与白名单立即生效，容量变更需重启生效'
  } catch (error) { message.value = error.message }
}

function startCooldown(seconds) {
  cooldown.value = Math.max(cooldown.value, seconds)
  if (cooldownTimer) clearInterval(cooldownTimer)
  cooldownTimer = setInterval(() => {
    cooldown.value -= 1
    if (cooldown.value <= 0) { cooldown.value = 0; clearInterval(cooldownTimer); cooldownTimer = null }
  }, 1000)
}

async function refreshStatus() {
  try {
    const s = await cyberApi.servicesStatus()
    status.worker.active = !!s.worker?.active
    status.backend.active = !!s.backend?.active
  } catch (error) { /* probe failure keeps previous state */ }
}

function startPolling() {
  polling.value = true
  pollDeadline = Date.now() + 60000
  if (pollTimer) clearInterval(pollTimer)
  pollTimer = setInterval(async () => {
    await refreshStatus()
    if ((status.worker.active && status.backend.active) || Date.now() > pollDeadline) {
      clearInterval(pollTimer); pollTimer = null; polling.value = false
    }
  }, 2000)
}

async function restart(target) {
  try {
    await cyberApi.restartCyber(target)
    message.value = '已受理重启，等待服务恢复…'
    startCooldown(30)
    startPolling()
  } catch (error) {
    message.value = error.message
    if (error.details && error.details.retry_after) startCooldown(Number(error.details.retry_after))
  }
}

onMounted(() => { load(); refreshStatus() })
onUnmounted(() => {
  if (cooldownTimer) clearInterval(cooldownTimer)
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<style scoped>
.card { display: flex; flex-direction: column; gap: 8px; }
h1, h2, h3, p, article { width: 100%; overflow-wrap: anywhere; }
.provider { padding: 12px 0; display: flex; flex-direction: column; gap: 6px; }
.capacity { display: flex; flex-wrap: wrap; gap: 12px; }
.capacity label { display: flex; flex-direction: column; gap: 4px; }
.ok { color: var(--el-color-success); }
.warn { color: var(--el-color-warning); }
</style>
