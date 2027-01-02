<template>
  <el-drawer v-model="visible" append-to-body destroy-on-close size="min(520px, 100%)" class="seat-drawer seat-record"
             :title="title" :before-close="dismiss" @close="requestId++">
    <div ref="content" class="sheet">
      <template v-if="row">
        <div class="identity"><SeatPerson :row="row" /><strong>{{ POSITION_LABELS[row.position] }}</strong></div>
        <div class="pair"><span>联系电话</span><b>{{ contact(row) }}</b></div>
        <div class="pair"><span>登记房屋</span><b>{{ address(row) }}<small>{{ unitInfo(row) }}</small></b></div>
        <div class="pair"><span>原定任期</span>{{ row.term_start }} 至 {{ row.term_end }}</div>
        <template v-if="history">
          <div class="pair"><span>实际结束</span>{{ endDate(row) }}</div>
          <div class="pair"><span>结束原因</span>{{ reason(row) }}</div>
        </template>
        <template v-else-if="!change">
          <h3>任期与权限</h3>
          <div class="pair"><span>任期状态</span>{{ termLabel(row,today) }}</div>
          <div class="pair"><span>账号绑定</span><SeatBinding :row="row" /></div>
          <div class="pair"><span>占用名额</span>是</div>
          <div class="pair"><span>平台角色权限</span>{{ row.effective && row.user?.id ? '可用' : '尚不可用' }}</div>
          <p v-if="stateOf(row) === 'CONFLICT'" class="warning">该账号已有其他有效平台角色。请核对该业主关联的房屋和现有任职，避免重复登记。</p>
          <p v-else-if="!row.user" class="warning">已占用名额。对应清册业主完成产权认证后，系统会尝试绑定账号。</p>
        </template>
      </template>
      <template v-else>
        <h3>选择清册业主</h3>
        <div :inert="busy"><SeatHolderPicker v-model="owner" /></div>
      </template>
      <template v-if="editing">
        <h3>{{ change ? '新任职信息' : '任职信息' }}</h3>
        <div class="fields">
          <label>职位
            <el-select v-model="position" aria-label="任职职位" placeholder="选择职位" :disabled="busy">
              <el-option v-for="p in positions" :key="p.value" :value="p.value"
                         :disabled="p.value === row?.position || blocked(config,p)" :label="p.label + ' · ' + optionInfo(p)" />
            </el-select>
          </label>
          <label v-if="!change">任期开始
            <el-date-picker v-model="start" value-format="YYYY-MM-DD" type="date" placeholder="默认今天" :disabled="busy" />
          </label>
        </div>
        <p v-if="!position" class="warning">暂无可用职位，请核对「人数与任期」中的配置及剩余名额。</p>
        <p v-if="change">原职位结束后保留历史记录。新任期{{ row.term_start > today ? '沿用原开始日' : '从今天开始' }}，按新职位重新计算到期日。</p>
        <p v-else>可补录任期，结束日须晚于今天。仅登记平台角色，实际任职以有效文件为准。</p>
        <div v-if="preview" class="preview" aria-live="polite">
          <strong>{{ preview.holder?.name || person(row) }} · {{ POSITION_LABELS[preview.position] }} · {{ bindLabels[preview.bind_state] }}</strong>
          <div class="pair"><span>预计任期<br />{{ preview.term_months }} 个月</span><div>{{ preview.term_start }} 至 {{ preview.term_end }}</div></div>
          <div v-if="change" class="pair"><span>{{ POSITION_LABELS[preview.previous] }}占用</span>{{ preview.previous_occupied }} → {{ preview.previous_occupied - 1 }}</div>
          <div class="pair"><span>{{ POSITION_LABELS[position] }}占用</span>{{ preview.occupied }} → {{ preview.occupied + 1 }} / {{ preview.cap }}</div>
          <p v-if="preview.term_start > today">现在占用名额，开始日才进入任期。</p>
          <p v-if="!preview.bound_id">未绑定账号前，无法使用该角色的平台权限。</p>
        </div>
        <p v-else-if="checking" role="status">正在核对任期及名额…</p>
      </template>
      <div v-if="failure" class="warning" role="alert">{{ failure }}
        <el-button v-if="editing" link :disabled="busy" @click="check">重新核对</el-button>
      </div>
    </div>
    <template #footer>
      <div class="buttons">
        <el-button v-if="row && !history && !change" class="revoke" type="danger" plain :disabled="busy" @click="revoke">撤销角色</el-button>
        <el-button :disabled="busy" @click="change ? showDetail() : visible = false">{{ change ? '返回详情' : '关闭' }}</el-button>
        <el-button v-if="editing" class="save" type="primary" :disabled="!preview || checking" :loading="busy" @click="submit">
          {{ change ? '确认变更' : '确认登记' }}
        </el-button>
        <el-button v-else-if="!history" type="primary" :disabled="busy" @click="startChange">变更职位</el-button>
      </div>
    </template>
  </el-drawer>
</template>
<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { admin } from '@/shared/api'
import { confirmDanger } from '@/shared/confirm'
import { errorText } from '@/shared/format'
import { POSITION_LABELS } from '@/shared/labels'
import { positions, person, contact, address, unitInfo, reason, endDate, termLabel, stateOf, bindLabels, blocked, capacity } from './seats'
import SeatHolderPicker from './parts/SeatHolderPicker.vue'
import SeatBinding from './SeatBinding.vue'
import SeatPerson from './SeatPerson.vue'

const props = defineProps({ config: Object, today: String })
const emit = defineEmits(['changed', 'reload'])
const visible = ref(false), content = ref(), row = ref(null), change = ref(false)
const owner = ref(null), position = ref(''), start = ref(null)
const preview = ref(null), checking = ref(false), busy = ref(false), failure = ref('')
const history = computed(() => row.value && row.value.status !== 'ACTIVE')
const editing = computed(() => !row.value || change.value)
const title = computed(() => !row.value ? '登记任职信息' : change.value ? '变更职位' : history.value ? '任职记录' : '任职详情')
let requestId = 0
function optionInfo(p) {
  if (row.value?.position === p.value) return '原职位'
  return props.config[p.months] ? capacity(props.config, p) : '任期未配置'
}
function available() {
  const list = positions.filter(p => p.value !== row.value?.position && !blocked(props.config,p))
  return (list.find(p => p.value === 'MEMBER') || list[0])?.value || ''
}
function open(item = null) {
  row.value = item
  owner.value = start.value = preview.value = null
  position.value = item ? '' : available()
  showDetail()
  visible.value = true
}
function dismiss(done) { if (!busy.value) done() }
function showDetail() {
  failure.value = ''
  change.value = false
  nextTick(() => { if (content.value) content.value.parentElement.scrollTop = 0 })
}
function startChange() {
  position.value = available()
  change.value = true
}
const body = computed(() => change.value ? { seat_id: row.value.id, position: position.value }
  : { registry_owner_id: owner.value, position: position.value, ...(start.value ? { term_start: start.value } : {}) })
async function check() {
  const id = ++requestId
  preview.value = null
  checking.value = false
  failure.value = ''
  if (!visible.value || !editing.value || !position.value || (!change.value && !owner.value)) return
  checking.value = true
  try {
    const plan = await admin.previewSeat(body.value)
    if (id === requestId) preview.value = plan
  } catch (e) {
    if (id === requestId) { failure.value = errorText(e); emit('reload') }
  } finally { if (id === requestId) checking.value = false }
}
watch([body, visible], check)
function done(message) {
  visible.value = false
  ElMessage.success(message)
  emit('changed')
}
async function submit() {
  if (busy.value || checking.value || !preview.value) return
  busy.value = true
  try {
    if (change.value) await admin.updateSeat(row.value.id, { position: position.value, expected: preview.value })
    else await admin.createSeat({ ...body.value, expected: preview.value })
    done(change.value ? '已变更职位，原任职已归入历史记录' : '已登记任职信息')
  } catch (e) {
    preview.value = null
    failure.value = errorText(e)
    emit('reload')
  } finally { busy.value = false }
}
async function revoke() {
  if (busy.value || history.value) return
  const item = row.value
  const name = [person(item), contact(item), POSITION_LABELS[item.position]].join(' · ')
  const effects = [address(item), '本条记录归入历史，释放 1 个名额，房屋关系不受影响。']
  busy.value = true
  try {
    if (!(await confirmDanger('revokeSeat', { name, effects }))) return
    await admin.deleteSeat(item.id, { position: item.position, bound_id: item.user?.id ?? null })
    done('已撤销平台角色，可在历史记录查看')
  } catch (e) {
    failure.value = errorText(e)
    emit('changed')
  } finally { busy.value = false }
}
defineExpose({ open })
</script>
<style src="./seatDrawer.css"></style>
<style scoped>
.identity { display:flex; align-items:center; gap:10px; justify-content:space-between; padding-bottom:12px; border-bottom:var(--edge); }
.identity > strong { color:var(--accent-text); flex:none; }
.pair { display:grid; grid-template-columns:96px 1fr; gap:8px; padding:10px 0; border-bottom:var(--edge); }
.pair span,.pair small { color:var(--muted); }
.pair small { display:block; font-weight:400; }
.fields { display:flex; flex-wrap:wrap; gap:12px; }
.fields label { display:grid; gap:4px; flex:1 1 180px; }
.fields :deep(.el-date-editor.el-input) { width:100%; }
.preview { background:var(--tint); padding:14px; border-radius:var(--radius-sm); }
.preview .pair { grid-template-columns:80px 1fr; align-items:center; }
.preview strong { color:var(--accent-text); }
.buttons .revoke { margin-right:auto; }
</style>
