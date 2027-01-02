<template>
  <el-dialog :model-value="modelValue" title="批量导入业主清册" width="760px" top="6vh" class="registry-import"
             append-to-body :close-on-click-modal="false" :close-on-press-escape="!busy" :show-close="!busy"
             @update:model-value="close">
    <ol class="steps">
      <li v-for="(label, index) in ['选择文件','核对变更','导入结果']" :key="label"
          :aria-current="step === index ? 'step' : undefined" :class="{ current: step === index }">
        <b>{{ index + 1 }}</b>{{ label }}
      </li>
    </ol>
    <div v-if="!report" class="choose">
      <div class="file-box">
        <el-upload :auto-upload="false" :show-file-list="false" :on-change="pick" accept=".csv,.xlsx" :disabled="busy">
          <el-button :disabled="busy"><UiIcon name="upload" />{{ file ? '更换文件' : '选择文件' }}</el-button>
        </el-upload>
        <strong v-if="file">{{ file.name }}</strong>
        <span class="muted" v-if="spec">{{ spec.file_types.join(' / ') }} · 最大 {{ spec.max_file_mb }} MB · 最多 {{ spec.max_rows }} 行</span>
      </div>
      <div class="row">
        <el-button size="small" @click="downloadTemplate('xlsx')">下载 xlsx 模板</el-button>
        <el-button size="small" @click="downloadTemplate('csv')">下载 csv 模板</el-button>
      </div>
      <details v-if="spec">
        <summary>填写规则与示例</summary>
        <p>{{ spec.excel_sheet_note }}。支持 {{ spec.unit_types.map(item => item.label).join('、') }}。</p>
        <div v-for="column in spec.columns" :key="column.name" class="rule">
          <b>{{ column.name }} · {{ column.required }}</b>
          <span>{{ column.allowed }}　示例 {{ column.example }}</span>
        </div>
        <p v-for="note in plainNotes" :key="note">{{ note }}</p>
        <h4 v-if="suffixRules.length">后缀规则</h4>
        <p v-for="rule in suffixRules" :key="rule">{{ rule }}</p>
        <h4 v-if="examples.length">字段与生成的专有部分</h4>
        <p v-for="item in examples" :key="item.specific_part">{{ item.fields }} → {{ item.specific_part }}</p>
      </details>
      <el-button v-else-if="specError" link @click="loadSpec">重新加载填写规则</el-button>
    </div>
    <div v-else :key="step" class="report" role="status">
      <strong>{{ file.name }}</strong>
      <p>{{ formatImportResult(report) }}{{ preview ? '（预检结果，尚未写入）' : '' }}</p>
      <div class="metrics">
        <div v-for="[key, label] in metrics" :key="key" :class="{ warning: key === 'failed' && report.failed }">
          {{ label }}<b>{{ report[key] }}</b>
        </div>
      </div>
      <template v-if="report.errors?.length">
        <div class="row row-between">
          <h4>{{ preview ? '将跳过以下错误行' : '以下行未导入' }}</h4>
          <el-button size="small" @click="downloadErrors(report)">下载错误清单</el-button>
        </div>
        <div v-for="(err, i) in slice(report.errors, errorPage)" :key="i" class="rule">
          <b>第 {{ err.row }} 行 · {{ err.field }}</b><span>{{ err.reason }}</span>
        </div>
        <el-pagination v-if="report.errors.length > limit" v-model:current-page="errorPage" layout="prev, pager, next"
                       :pager-count="5" :page-size="limit" :total="report.errors.length" size="small" />
      </template>
      <template v-if="report.changes?.length">
        <h4>{{ preview ? '将修改' : '已修改' }}的类型与面积</h4>
        <p v-if="report.changes_truncated" class="warning">仅列出前 {{ report.changes.length }} 个专有部分，其余变更也会生效。</p>
        <div v-for="item in slice(report.changes, changePage)" :key="item.specific_part" class="rule">
          <b>{{ item.specific_part }}</b>
          <div>
            <div v-for="field in item.fields" :key="field">
              {{ field === 'area' ? '面积' : '类型' }}
              <template v-if="report.change_values?.[item.specific_part]?.[field]">
                <span class="muted">{{ changeText(item, field, 'before') }}</span>
                → <strong>{{ changeText(item, field, 'after') }}</strong>
              </template>
            </div>
          </div>
        </div>
        <el-pagination v-if="report.changes.length > limit" v-model:current-page="changePage" layout="prev, pager, next"
                       :pager-count="5" :page-size="limit" :total="report.changes.length" size="small" />
      </template>
    </div>
    <p v-if="busy" role="status">{{ preview ? '正在导入' : '正在预检' }}，请稍候…</p>
    <template #footer>
      <el-button :disabled="busy" @click="close">关闭</el-button>
      <el-button v-if="report" :disabled="busy" @click="restart">{{ result ? '继续导入' : '重新选择' }}</el-button>
      <el-button v-if="!report" type="primary" :disabled="!file || busy" @click="run(true)">预检</el-button>
      <el-button v-if="preview" type="primary" :disabled="busy || !preview.rows_total || preview.failed >= preview.rows_total" @click="run(false)">确认导入</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import UiIcon from '@/portal/UiIcon.vue'
import { typeLabel } from './registry'
import { admin } from '@/shared/api'
import {
  downloadBlob,
  downloadText,
  errorsCsv,
  formatImportResult,
  importErrorMessage
} from './registryImport'

const props = defineProps({ modelValue: Boolean })
const emit = defineEmits(['update:modelValue', 'imported'])

const spec = ref(null)
const file = ref(null)
const preview = ref(null)
const result = ref(null)
const busy = ref(false)

const suffixRules = computed(() => spec.value?.suffix_rules || [])
const examples = computed(() => spec.value?.examples || [])
// 后端 notes 同时含 suffix_rules 文案；说明区单独渲染后缀规则，避免重复
const plainNotes = computed(() =>
  (spec.value?.notes || []).filter((note) => !suffixRules.value.includes(note))
)

const metrics = [['imported', '新增'], ['updated', '更新'], ['owners_created', '新增业主'], ['failed', '错误行']]
const step = computed(() => result.value ? 2 : preview.value ? 1 : 0)
const report = computed(() => result.value || preview.value)
const errorPage = ref(1)
const changePage = ref(1)
const limit = 8
const slice = (items, page) => items.slice((page - 1) * limit, page * limit)
const specError = ref(false)

function changeText(item, field, side) {
  const value = report.value.change_values[item.specific_part][field][side]
  if (value == null) return '未登记'
  return field === 'area' ? value + ' ㎡' : typeLabel(value)
}

function restart() {
  file.value = null
  preview.value = null
  result.value = null
}

async function loadSpec() {
  specError.value = false
  try {
    spec.value = await admin.importSpec()
  } catch (e) {
    specError.value = true
    ElMessage.error(importErrorMessage(e))
  }
}

watch(() => props.modelValue, open => {
  if (!open) return
  restart()
  if (!spec.value) loadSpec()
}, { immediate: true })

function close() {
  if (!busy.value) emit('update:modelValue', false)
}

function pick(uploadFile) {
  const raw = uploadFile && uploadFile.raw
  if (busy.value || !raw) return
  restart()
  if (raw.size > 5 * 1024 * 1024) {
    ElMessage.error('文件超过 5 MB')
    return
  }
  file.value = raw
}

async function run(dryRun) {
  if (busy.value || !file.value || (!dryRun && !preview.value)) return
  busy.value = true
  try {
    const data = await admin.importRegistry(file.value, dryRun)
    errorPage.value = changePage.value = 1
    if (dryRun) {
      preview.value = data
    } else {
      result.value = data
      preview.value = null
      if (data.failed) ElMessage.warning('导入完成，部分行未写入')
      else ElMessage.success('导入完成')
      emit('imported', data)
    }
  } catch (e) {
    ElMessage.error(importErrorMessage(e))
  } finally {
    busy.value = false
  }
}

async function downloadTemplate(type) {
  try {
    const blob = await admin.importTemplate(type)
    downloadBlob(blob, `registry_import_template.${type}`)
  } catch (e) {
    ElMessage.error(importErrorMessage(e))
  }
}

function downloadErrors(payload) {
  downloadText('registry_import_errors.csv', errorsCsv(payload.errors))
}

</script>

<style scoped>
.steps,.metrics { list-style:none; padding:0; display:grid; gap:8px; grid-template-columns:repeat(3,1fr); margin:0 0 18px; }
.steps li,.metrics > div { display:flex; gap:6px; align-items:center; justify-content:center; padding:12px 4px; border-radius:var(--radius-sm); background:var(--glass); color:var(--muted); font-size:13px; }
.steps .current { background:color-mix(in srgb,var(--accent) 12%,var(--surface)); color:var(--accent-text); font-weight:650; }
.metrics { grid-template-columns:repeat(4,1fr); gap:6px; }
.metrics > div { flex-direction:column; font-size:12px; }
.metrics b { font-size:21px; color:var(--text); font-variant-numeric:tabular-nums; }
.metrics .warning,.warning,.warning b { color:var(--warning); background:var(--warning-bg); }
.choose,.report { overflow-wrap:anywhere; line-height:1.65; color:var(--text); }
.file-box { display:grid; justify-items:center; gap:12px; padding:24px 12px; background:var(--glass); border-style:dashed; border-width:1px; border-color:var(--accent-text); border-radius:var(--radius-md); }
.file-box strong { min-width:0; }
.file-box .ui-icon { width:17px; height:17px; margin-right:6px; }
.choose .row { margin:16px 0; }
.choose .row .el-button { margin:0; }
.rule { display:flex; gap:4px 14px; flex-wrap:wrap; padding:10px 0; border-bottom:1px solid var(--line); }
.rule b { min-width:min(100%,180px); }
summary { color:var(--accent-text); cursor:pointer; font-weight:600; }
h4 { margin:14px 0 8px; }
</style>
<style>
.registry-import.el-dialog { display:flex; flex-direction:column; max-height:88dvh; margin-bottom:0; max-width:94vw; }
.registry-import .el-dialog__body { overflow:auto; min-height:0; }
.registry-import .el-dialog__footer { display:flex; justify-content:flex-end; gap:8px; flex-wrap:wrap; }
.registry-import .el-dialog__footer .el-button { margin:0; padding-inline:10px; }
</style>
