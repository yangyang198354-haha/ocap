<template>
  <section class="sync" aria-label="公众号文章同步">
    <div class="sync-header">
      <strong>同步到信息公开</strong>
      <el-tag :type="state.enabled ? 'success' : 'info'">{{ status }}</el-tag>
      <el-button text :loading="busy" @click="refresh(true)">刷新状态</el-button>
    </div>
    <p v-if="error" role="alert">{{ error }}</p>
    <template v-if="ready">
      <p class="muted">启用前请核实图文转载权限和原始署名。首次启用会匹配历史文章，缺失的图文将直接发布。之后仅同步新增和变化的文章。公众号正文优先，本地更改可能被覆盖。未发布修订稿将保留并提示处理。</p>
      <el-alert v-if="offlineTimer" type="warning" :closable="false"
                title="未收到近期调度信号，请检查服务器的 ocap-wechat-sync.timer" />
      <div class="controls">
        <el-switch v-model="form.enabled" active-text="定时同步" />
        <label>每 <el-input-number v-model="form.minutes" :min="1" :max="10080" :precision="0" aria-label="同步间隔分钟" /> 分钟</label>
        <el-switch v-model="form.offline" active-text="源文撤回后自动下线" />
        <el-button type="primary" :loading="busy" @click="save">保存设置</el-button>
        <el-button :disabled="busy || !state.enabled || state.running || state.queued"
                   @click="change({ action: 'run' })">立即同步</el-button>
      </div>
      <p class="muted">仅下线已关联文章，保留互动记录。源文明确删除或连续两次从完整非空目录消失后视为撤回。手动任务由下一次调度执行，通常在一分钟内。</p>
      <div class="stats">
        <span>已关联 {{ state.linked }} 篇</span>
        <span>最近调度 {{ time(state.heartbeat) }}</span>
        <span v-if="state.enabled && !state.running && !state.queued">下次同步 {{ time(state.next) }}</span>
        <span v-if="state.running">开始于 {{ time(state.started) }}</span>
      </div>
      <details v-if="state.pending_count" open>
        <summary>疑似重复 · 待确认 {{ state.pending_count }} 篇</summary>
        <p class="muted">关联后将以公众号正文更新所选文章，保留其互动记录。每次显示最近 30 篇。</p>
        <article v-for="row in state.pending" :key="row.id">
          <strong>{{ row.title }}</strong> · {{ time(row.published_at) }}
          <div v-for="item in row.candidates" :key="item.id" class="controls">
            <router-link :to="'/admin/content/posts/' + item.id" target="_blank">#{{ item.id }} {{ item.title }} · {{ time(item.published) }}</router-link>
            <el-button size="small" :disabled="locked" @click="resolve(row, item.id)">关联这篇</el-button>
          </div>
          <el-button size="small" :disabled="locked" @click="resolve(row, 'new')">作为新文章发布</el-button>
        </article>
      </details>
      <details open>
        <summary>同步日志 · 最近 50 次</summary>
        <p v-if="!state.logs.length" class="muted">暂无运行记录</p>
        <div class="logs">
          <article v-for="log in state.logs" :key="log.at">
            <strong>{{ time(log.at) }} · {{ log.status }}</strong>
            <span v-for="(n, key) in log.counts" :key="key"> {{ names[key] || key }} {{ n }}</span>
            <div v-for="(message, index) in log.errors" :key="index" role="alert">{{ message }}</div>
          </article>
        </div>
      </details>
    </template>
  </section>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { admin } from '@/shared/api'
import { formatDateTime } from '@/shared/format'

const props = defineProps({ account: Object })
const names = { created:'新增', matched:'关联', updated:'更新', skipped:'未变', pending:'待确认',
  offline:'下线', withdrawn:'确认撤回', missing:'待复核撤回', failed:'失败' }
const ready = ref(false), busy = ref(false), error = ref('')
const form = reactive({ enabled:false, minutes:60, offline:false })
const state = ref({})
const locked = computed(() => busy.value || !state.value.enabled || state.value.running)
const status = computed(() => !state.value.enabled ? '已关闭' : state.value.stale ? '运行超时'
  : state.value.running ? '同步中' : state.value.queued ? '等待执行' : '已启用')
const offlineTimer = computed(() => {
  const s = state.value
  return s.stale || (!s.running && (!s.heartbeat || Date.now() - Date.parse(s.heartbeat) > 180000))
})
const time = value => value ? formatDateTime(value) : '暂无'
let timer, version = 0

async function refresh(manual = false) {
  if (busy.value) return
  const request = ++version
  try {
    const data = await admin.wechatSync()
    if (version !== request) return
    state.value = data
    if (!ready.value) {
      for (const key of Object.keys(form)) form[key] = data[key]
      ready.value = true
    }
    error.value = ''
  } catch (e) {
    if (version === request && (manual || !ready.value)) error.value = e.message || '同步状态加载失败'
  }
}
async function change(payload) {
  version++
  busy.value = true
  try {
    state.value = await admin.changeWechatSync({ account_id:props.account.id, ...payload })
    error.value = ''
    ElMessage.success(payload.action === 'configure' ? '同步设置已保存' : '已加入同步队列')
  } catch (e) {
    error.value = e.message || '操作失败'
  } finally { busy.value = false }
}
async function save() {
  if (form.enabled && (!state.value.enabled || (form.offline && !state.value.offline))) {
    try {
      await ElMessageBox.confirm('同步将直接发布新增文章、更新关联正文。' +
        (form.offline ? '确认撤回的关联文章也会自动下线。' : '撤回的文章将在本地保留。'), '确认同步设置')
    } catch { return }
  }
  await change({ action:'configure', ...form })
}
async function resolve(row, decision) {
  try {
    await ElMessageBox.confirm(decision === 'new' ? '确认单独发布这篇文章？' : '确认用公众号内容更新文章 #' + decision + '？', row.title)
  } catch { return }
  await change({ action:'resolve', id:row.id, decision })
}
onMounted(() => { refresh(); timer = setInterval(refresh, 30000) })
onUnmounted(() => { version++; clearInterval(timer) })
</script>

<style scoped>
.sync { margin-top:18px; padding-top:16px; border-top:1px solid var(--line); overflow-wrap:anywhere }
.sync-header,.controls,.stats { display:flex; flex-wrap:wrap; gap:12px; align-items:center }
.controls { margin:12px 0 }
.controls .el-button { margin:0 }
.stats { gap:8px 22px; font-size:14px }
details { margin-top:16px }
summary { cursor:pointer; font-weight:600 }
article { padding:12px 0; border-bottom:1px solid var(--line) }
.logs { max-height:320px; overflow:auto; font-size:14px }
.logs span { margin-left:12px }
[role=alert] { color:var(--el-color-danger); margin-top:6px }
</style>
