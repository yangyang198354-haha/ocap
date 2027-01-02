<template>
  <el-drawer v-model="visible" append-to-body destroy-on-close size="min(510px, 100%)" title="人数与任期"
             class="seat-drawer seat-config" :before-close="dismiss">
    <div class="sheet">
      <div class="matrix">
        <b>职位</b><b>人数上限</b><b>任期（月）</b>
        <template v-for="p in positions" :key="p.value">
          <div>{{ p.label }}<small>已占 {{ config.occupied?.[p.value] ?? '—' }} 席</small></div>
          <el-input-number v-model="draft[p.cap]" :aria-label="p.label+'人数上限'" :min="0" :max="p.limit"
                           :precision="0" :controls="false" placeholder="未配置" :disabled="busy" />
          <el-input-number v-model="draft[p.months]" :aria-label="p.label+'任期月数'" :min="1" :max="120"
                           :precision="0" :controls="false" placeholder="未配置" :disabled="busy" />
        </template>
      </div>
      <p>业委会各职位可设 0–50 人，业主代表可设 0–500 人。任期可设 1–120 个月，仅影响后续登记和职位变更。</p>
      <p>待绑定、绑定冲突和待生效的任职均占用名额。下调人数上限不会自动撤销已有角色。</p>
      <template v-if="changes.length">
        <h3>变更预览</h3>
        <div v-for="c in changes" :key="c.key" class="diff">{{ c.label }}　{{ c.before ?? '未配置' }} → {{ c.after ?? '请填写' }}</div>
      </template>
      <div v-for="p in excess" :key="p.value" class="warning">
        {{ p.label }}超额 {{ config.occupied[p.value] - draft[p.cap] }} 席，暂时不能新增。
      </div>
      <div v-if="failure" role="alert" class="warning">{{ failure }}</div>
    </div>
    <template #footer>
      <div class="buttons">
        <el-button :disabled="busy" @click="visible = false">取消</el-button>
        <el-button type="primary" class="save" :disabled="!valid" :loading="busy" @click="save">保存配置</el-button>
      </div>
    </template>
  </el-drawer>
</template>
<script setup>
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { admin } from '@/shared/api'
import { errorText } from '@/shared/format'
import { positions } from './seats'

const props = defineProps({ config: Object })
const emit = defineEmits(['changed'])
const visible = ref(false), busy = ref(false), draft = ref({}), failure = ref('')
const fields = positions.flatMap(p => [
  { key:p.cap, label:p.label + '人数', min:0, max:p.limit },
  { key:p.months, label:p.label + '任期（月）', min:1, max:120 }
])
const changes = computed(() => fields.map(f => ({ ...f, before:props.config[f.key] ?? null, after:draft.value[f.key] ?? null }))
  .filter(c => c.before !== c.after))
const valid = computed(() => changes.value.length > 0 && changes.value.every(c => Number.isInteger(c.after) && c.after >= c.min && c.after <= c.max))
const excess = computed(() => positions.filter(p => draft.value[p.cap] != null && props.config.occupied?.[p.value] > draft.value[p.cap]))
function open() {
  draft.value = Object.fromEntries(fields.map(({key}) => [key, props.config[key] ?? null]))
  failure.value = ''
  visible.value = true
}
function dismiss(done) { if (!busy.value) done() }
async function save() {
  if (busy.value || !valid.value) return
  busy.value = true
  try {
    await admin.updateCommitteeConfig(Object.fromEntries(changes.value.map(c => [c.key, c.after])))
    visible.value = false
    ElMessage.success('人数与任期已更新')
    emit('changed')
  } catch (e) { failure.value = errorText(e) }
  finally { busy.value = false }
}
defineExpose({ open })
</script>
<style scoped>
.matrix { display:grid; grid-template-columns:1fr 1fr 1fr; gap:14px 10px; align-items:center; }
.matrix b:not(:first-child) { text-align:center; }
.matrix small { color:var(--muted); display:block; }
.matrix .el-input-number { width:100%; min-width:0; }
.diff { padding-block:8px; border-bottom:var(--edge); }
</style>
