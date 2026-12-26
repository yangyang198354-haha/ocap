<template>
  <section class="page provider-config">
    <header><span class="eyebrow">赛博 · AI 服务</span><h1>模型与识别服务</h1><p>对话可选择豆包或 DeepSeek，知识检索使用火山引擎，语音与文档识别在本机独立运行。</p></header>
    <p v-if="message" role="status">{{ message }}</p>
    <div class="key-panel">
      <h2>赛博功能开关</h2>
      <el-switch v-if="featureEnabled !== null" :model-value="featureEnabled" :disabled="featureSaving" :loading="featureSaving" aria-label="启用赛博功能" active-text="已开启" inactive-text="已关闭" @change="toggleFeature" />
      <p v-else-if="featureSaving" class="muted">正在读取开关状态…</p>
      <p class="muted">关闭后，居民端暂停问答、语音输入及历史冥想，显示赛博宇宙充能中。保存后即时生效，无需重启服务。</p>
      <p v-if="featureError" role="alert" class="warn">{{ featureError }} <el-button :disabled="featureSaving" @click="loadFeature">重试</el-button></p>
    </div>
    <p v-if="conflict" class="warn" role="alert">历史对话与向量密钥不同，请填写统一火山 API Key 后保存。</p>
    <div class="provider-workspace">
      <div class="provider-main">
      <div class="key-panel model-panel"><h2>对话模型 <small v-if="unsaved" class="warn">有未保存修改</small></h2><label for="chat-provider">选择供应方</label><select id="chat-provider" v-model="chatProvider" :disabled="saving || checking || loading" aria-label="对话供应方"><option value="doubao">豆包 · 火山引擎</option><option value="deepseek">DeepSeek · 官方 API</option></select><p class="muted">模型：{{ providerModels[chatProvider] || '预设加载中' }} · 当前生效：{{ savedProvider === 'deepseek' ? 'DeepSeek' : '豆包' }}</p><p class="muted">切换对话供应方不会改变知识向量模型，无需重建知识索引。</p></div>
      <div class="provider-key-grid">
        <div class="key-panel"><h2>火山引擎 API Key</h2><p class="muted">用于知识向量检索；选择豆包时也用于对话。留空保存会保留已有密钥。</p><label for="ark-key">API Key</label><el-input id="ark-key" v-model="apiKey" :disabled="saving || checking || loading" type="password" show-password autocomplete="new-password" placeholder="填写火山引擎 API Key" aria-label="火山引擎 API Key" /><small>{{ masked ? `已设置：${masked}` : '尚未设置 API Key' }}</small></div>
        <div class="key-panel"><h2>DeepSeek API Key</h2><p class="muted">使用 DeepSeek 官方平台的 Key，独立保存。切换回豆包时保留，留空保存不会清除。</p><label for="deepseek-key">API Key</label><el-input id="deepseek-key" v-model="deepseekKey" :disabled="saving || checking || loading" type="password" show-password autocomplete="new-password" placeholder="填写 DeepSeek 官方 API Key" aria-label="DeepSeek API Key" /><small>{{ deepseekMasked ? `已设置：${deepseekMasked}` : '尚未设置 DeepSeek Key' }}</small></div>
      </div>
      <div class="save-box"><div class="actions"><el-button :disabled="saving || checking || loading" type="primary" @click="save">{{ saving ? '保存中…' : '保存配置' }}</el-button><el-button :disabled="checking || saving || loading || !configured || unsaved" @click="check">{{ checking ? '检测中…' : '检测连接' }}</el-button></div><small class="muted">{{ unsaved ? '请先保存模型选择和密钥，再检测连接。容量修改也需要保存。' : '检测会调用当前生效的对话模型和火山向量服务，可能产生少量费用；保存配置不会调用模型。' }}</small></div>
      </div>
      <div class="capability-grid"><h2>服务状态</h2><article v-for="item in kinds" :key="item.key"><h2>{{ item.label }}</h2><span :class="results[item.key]?.ready ? 'ok' : 'muted'">{{ capabilityLabel(item.key) }}</span><p>{{ item.local ? '本地只读模型 · 赛博独立进程' : presets[item.key] || '模型预设未就绪' }}</p></article></div>
    </div>
    <details class="advanced"><summary>高级设置与服务状态</summary>
      <p class="muted">容量修改后需重启对应进程。只操作赛博服务，不影响 FreeArk。</p>
      <div class="capacity"><label>单文件上限（MiB）<el-input :disabled="saving || checking || loading" v-model.number="capacity.maxFileMb" type="number" min="1" max="60" /></label><label>最大切块数<el-input :disabled="saving || checking || loading" v-model.number="capacity.maxChunks" type="number" min="100" max="20000" /></label><label>最大排队任务<el-input :disabled="saving || checking || loading" v-model.number="capacity.maxQueued" type="number" min="1" max="100" /></label></div>
      <p>Worker：{{ status.worker?.active ? '运行中' : '未运行' }} · Backend：{{ status.backend?.active ? '运行中' : '未运行' }}</p>
      <el-button :disabled="cooldown > 0 || restarting" @click="restart('worker')">重启 Worker</el-button><el-button :disabled="cooldown > 0 || restarting" @click="restart('all')">重启赛博 Worker 与 Backend</el-button><span v-if="cooldown">冷却中，{{ cooldown }} 秒</span>
    </details>
  </section>
</template>
<script setup>
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { ElMessageBox } from 'element-plus'
import { cyberApi } from '@/shared/api'
const apiKey = ref(''), masked = ref(''), message = ref(''), configured = ref(false), conflict = ref(false)
const featureEnabled = ref(null), featureSaving = ref(false), featureError = ref('')
const chatProvider = ref('doubao'), savedProvider = ref('doubao'), deepseekKey = ref(''), deepseekMasked = ref(''), loading = ref(true)
const providerModels = reactive({})
const capacity = reactive({ maxFileMb: 10, maxChunks: 5000, maxQueued: 20 })
const savedCapacity = ref('')
const unsaved = computed(() =>
  (savedCapacity.value !== '' && JSON.stringify(capacity) !== savedCapacity.value) ||
  chatProvider.value !== savedProvider.value || !!apiKey.value || !!deepseekKey.value
)
const saving = ref(false), checking = ref(false), restarting = ref(false), cooldown = ref(0)
const presets = reactive({}), results = reactive({}), status = reactive({})
const kinds = [{ key: 'llm', label: '对话模型' }, { key: 'embed', label: '知识向量' }, { key: 'asr', label: '语音识别', local: true }, { key: 'ocr', label: '文档识别', local: true }]
let timer, disposed = false
async function loadFeature() {
  featureSaving.value = true
  featureError.value = ''
  try {
    const config = await cyberApi.featureConfig()
    if (!disposed) featureEnabled.value = config.enabled
  } catch (error) { if (!disposed) featureError.value = error.message || '无法读取赛博功能开关' }
  finally { featureSaving.value = false }
}
async function toggleFeature(enabled) {
  if (featureSaving.value || featureEnabled.value === null) return
  featureSaving.value = true
  featureError.value = ''
  try {
    if (!enabled) {
      try {
        await ElMessageBox.confirm('关闭后居民将暂时无法使用问答、语音输入和历史冥想。确认关闭？', '关闭赛博功能', {
          type: 'warning', confirmButtonText: '确认关闭', cancelButtonText: '取消'
        })
      } catch { return }
    }
    if (disposed) return
    const config = await cyberApi.saveFeatureConfig(enabled)
    if (!disposed) {
      featureEnabled.value = config.enabled
      message.value = config.enabled ? '赛博功能已开启。' : '赛博功能已关闭。'
    }
  } catch (error) { if (!disposed) featureError.value = error.message || '保存开关失败' }
  finally { featureSaving.value = false }
}
function apply(cfg) {
  chatProvider.value = savedProvider.value = cfg.chat_provider || 'doubao'; deepseekMasked.value = cfg.deepseek?.api_key_masked || ''; deepseekKey.value = ''
  providerModels.doubao = cfg.doubao?.model || cfg.llm?.model || ''; providerModels.deepseek = cfg.deepseek?.model || ''
  configured.value = !!cfg.configured; conflict.value = !!cfg.key_conflict; masked.value = cfg.api_key_masked || ''; apiKey.value = ''
  for (const kind of ['llm', 'embed']) presets[kind] = cfg[kind]?.model || ''
  const cap = cfg.capacity || {}
  capacity.maxFileMb = (cap.max_file_bytes || 10485760) / 1048576; capacity.maxChunks = cap.max_chunks || 5000; capacity.maxQueued = cap.max_queued || 20
  savedCapacity.value = JSON.stringify(capacity)
}
function capabilityLabel(kind) {
  const result = results[kind]
  if (result?.ready) return kind === 'asr' || kind === 'ocr' ? '服务及模型文件就绪' : '连接验证通过'
  if (result) return ({ KEY_CONFLICT: '密钥冲突', KEY_OR_PRESET_MISSING: '密钥或预设未就绪', PROVIDER_CHECK_FAILED: '连接失败，请核对 Key 权限及模型状态', MODEL_OR_DEPENDENCY_MISSING: '模型或依赖未就绪', SERVICE_UNAVAILABLE: '本地服务未就绪' })[result.state] || '暂不可用'
  return kind === 'asr' || kind === 'ocr' ? '等待检测' : configured.value ? '已保存，尚未验证' : '尚未设置 Key'
}
async function save() {
  if (saving.value || checking.value || loading.value) return
  saving.value = true
  try {
    const cfg = await cyberApi.saveProviderConfig({ chat_provider: chatProvider.value, api_key: apiKey.value, deepseek_api_key: deepseekKey.value, capacity: { max_file_bytes: Math.round(capacity.maxFileMb * 1048576), max_chunks: Number(capacity.maxChunks), max_queued: Number(capacity.maxQueued) } })
    if (disposed) return
    apply(cfg); for (const key of Object.keys(results)) delete results[key]
    message.value = '已保存。模型选择和 Key 将在数秒内生效，无需重启；如修改了容量，请在高级设置中重启对应服务。'
  } catch (error) { if (!disposed) message.value = error.message }
  finally { saving.value = false }
}
async function check() {
  if (checking.value || saving.value || loading.value || unsaved.value || !configured.value) return
  checking.value = true
  try { const result = await cyberApi.checkProviderConfig(); if (!disposed) { Object.assign(results, result.capabilities); message.value = '检测完成，请查看各项服务状态。' } }
  catch (error) { if (!disposed) message.value = error.message }
  finally { checking.value = false }
}
async function restart(target) {
  if (restarting.value || cooldown.value || saving.value || checking.value) return
  restarting.value = true
  try {
    const name = target === 'worker' ? '赛博 Worker' : '赛博 Worker 与 Backend'
    await ElMessageBox.confirm(`重启 ${name} 将短暂中断服务，确认继续？`, '重启服务', {
      type: 'warning', confirmButtonText: '确认重启', cancelButtonText: '取消'
    })
  } catch {
    restarting.value = false
    return
  }
  if (disposed) return
  try { await cyberApi.restartCyber(target); if (disposed) return; message.value = '重启已受理，请稍后刷新服务状态。'; cooldown.value = 30; clearInterval(timer); timer = setInterval(() => { cooldown.value--; if (cooldown.value <= 0) clearInterval(timer) }, 1000) }
  catch (error) { if (!disposed) message.value = error.message }
  finally { restarting.value = false }
}
onMounted(async () => { loadFeature(); try { const [cfg, service] = await Promise.all([cyberApi.providerConfig(), cyberApi.servicesStatus()]); if (!disposed) { apply(cfg); Object.assign(status, service); Object.assign(results, service.local || {}) } } catch (error) { if (!disposed) message.value = error.message } finally { if (!disposed) loading.value = false } })
onUnmounted(() => { disposed = true; clearInterval(timer) })
</script>
<style scoped>
.provider-config { display: flex; flex-direction: column; gap: 22px; }.provider-config h1 { margin: 8px 0; }.provider-config h2 { font-size: 16px; margin: 0 0 12px; }.provider-config p { line-height: 1.8; margin: 8px 0; }.eyebrow,.ok { color: var(--accent-text); }.eyebrow { font-size: 12px; }.muted,small { color: var(--muted); font-size: 12px; }.warn { color: var(--warning); }.key-panel,.capability-grid article,.advanced { padding: 20px; border-width: 1px; border-style: solid; border-color: var(--line); border-radius: var(--radius-md); background: var(--surface); }.key-panel { min-width: 0; }.provider-key-grid { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 16px; }.model-panel select { width: min(100%, 360px); padding: 12px; border-width: 1px; border-style: solid; border-color: var(--line); border-radius: var(--radius-sm); background: var(--bg); color: var(--text); font: inherit; }.key-panel label,.key-panel small { display: block; margin: 10px 0; }.actions { display: flex; gap: 12px; margin: 18px 0; }.capability-grid { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 14px; }.capability-grid p { overflow-wrap: anywhere; font-size: 12px; color: var(--muted); }.capacity { display: flex; flex-wrap: wrap; gap: 16px; margin: 20px 0; }.capacity label { display: flex; flex-direction: column; gap: 8px; font-size: 13px; }.advanced summary { cursor: pointer; font-weight: 600; }@media(max-width:1000px) { .provider-key-grid { grid-template-columns: 1fr; } .capability-grid { grid-template-columns: repeat(2,minmax(0,1fr)); } }@media(max-width:500px) { .capability-grid { grid-template-columns: 1fr; } }
.provider-workspace { display: grid; grid-template-columns: minmax(0, 2fr) minmax(245px, 1fr); gap: var(--admin-gap); align-items: start }
.provider-main, .capability-grid { display: grid; gap: var(--admin-gap); min-width: 0; grid-template-columns: minmax(0, 1fr) }
.capability-grid, .save-box { padding: var(--admin-pad); background: var(--admin-panel); border: var(--admin-border); border-radius: var(--admin-radius) }
.capability-grid article { border: var(--border-none); border-top: 1px solid var(--line); padding: 14px 0 0; border-radius: 0; background: transparent; }
.capability-grid h2, .save-box .actions { margin-top: 0; margin-bottom: 8px }
.provider-config .key-panel, .advanced { border-radius: var(--admin-radius); padding: var(--admin-pad); background: var(--admin-panel); }
.advanced .el-button { max-width: 100%; white-space: normal; margin: 4px 8px 4px 0 }
@container admin-main (max-width: 1050px) {
  .provider-key-grid { grid-template-columns: 1fr }
}
@container admin-main (max-width: 820px) {
  .provider-workspace { grid-template-columns: minmax(0, 1fr) }
  .capability-grid { grid-template-columns: repeat(2,minmax(0,1fr)) }
  .capability-grid > h2 { grid-column: 1/-1 }
}
</style>
