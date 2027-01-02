<template>
  <el-drawer v-model="visible" class="flow-drawer" append-to-body destroy-on-close
             :title="title" size="min(580px, 100%)" :before-close="dismiss">
    <div ref="body" class="sheet" :inert="busy">
      <div v-if="failure" role="alert" class="error">
        {{ failure }}
        <el-button v-if="stale" link type="primary" @click="refresh">返回列表并刷新</el-button>
      </div>
      <template v-if="stage === 'rules'">
        <h3>指定负责人审批</h3>
        <p>按步骤依次处理，每步至少选择一名现任主任、副主任或委员。不同步骤可以选择同一人。</p>
        <div class="note">或签 · 任一人同意即通过，全部拒绝才驳回。<br />会签 · 全部同意才通过，任一人拒绝即驳回。</div>
        <h3>财务回避</h3>
        <p>报销、备用金和收入表禁止自审。每步都需要发起人以外的审批人，发起人若在会签名单内，该步将无法集齐同意。决议无需回避。</p>
        <h3>决议表决</h3>
        <FlowPath :flow="{ mode:'HALF_MAJORITY' }" detail :vote="vote" />
        <h3>修改、停用与删除</h3>
        <p>修改和停用只影响后续提交。已提交的单据沿用原流程，审批时仍需具备当前资格。已有审批记录引用的流程不能删除。</p>
      </template>
      <template v-else-if="stage === 'edit'">
        <label>流程名称
          <el-input v-model="draft.name" @input="clearNameError" placeholder="流程名称" maxlength="60" show-word-limit />
        </label>
        <div class="fields">
          <label>适用范围
            <el-select v-model="draft.scope" aria-label="流程适用范围" @change="onScope">
              <el-option v-for="(label,key) in FLOW_SCOPE_TEXT" :key="key" :label="label" :value="key" />
            </el-select>
          </label>
          <label>审批方式
            <el-select v-model="draft.mode" aria-label="流程审批方式" class="flow-mode">
              <el-option label="指定负责人审批" value="DESIGNATED" />
              <el-option v-if="draft.scope === 'RESOLUTION'" label="半数以上参与者同意" value="HALF_MAJORITY" />
            </el-select>
          </label>
        </div>
        <div v-if="row" class="active">启用流程 <el-switch v-model="draft.is_active" aria-label="启用流程" /></div>
        <div v-if="voting(draft)" class="note">
          <FlowPath :flow="draft" :vote="vote" detail />
          <p v-if="vote?.can_pass === false" class="warning">当前可投票人数不足，仍可保存流程。</p>
          <small>切回指定负责人审批可恢复本次草稿中的步骤。按投票方式保存将移除原步骤。</small>
        </div>
        <template v-else>
          <div class="note">{{ draft.scope === 'RESOLUTION' ? '决议允许发起人参与审批。' : '财务类禁止自审，请确保每步有发起人以外的现任成员。' }}
            <small>仅可选择账号有效、已绑定并在任期内的主任、副主任和委员。</small>
          </div>
          <StepsEditor ref="editor" :steps="draft.steps" :members="members" :financial="draft.scope !== 'RESOLUTION'"
                       @add="draft.steps.push(newStep())" @move="move" @remove="i => draft.steps.splice(i,1)"
                       @add-approver="addPerson" @remove-approver="removePerson" />
        </template>
      </template>
      <template v-else-if="shown">
        <div class="heading"><h2>{{ shown.name }}</h2><FlowStatus :active="shown.is_active" /></div>
        <small>{{ FLOW_SCOPE_TEXT[shown.scope] }} · {{ APPROVAL_MODE_TEXT[shown.mode] }}</small>
        <div v-if="row" class="note">
          <b>累计引用 {{ row.usage_count ?? 0 }} 次　·　在办 {{ row.pending_count ?? 0 }} 单</b>
          <small>编辑或停用只影响后续提交，已提交的单据沿用原配置。</small>
        </div>
        <div v-if="stage === 'toggle'" class="note">
          {{ row.is_active ? '停用后，新申请将无法选择此流程。' : '启用后，发起人可以选择此流程。请先核对下方审批路径。' }}
        </div>
        <template v-if="stage === 'preview'">
          <div v-if="!row" class="note">保存后将新建并启用流程。{{ copying ? '不继承原流程的审批记录。' : '' }}</div>
          <template v-else>
            <h3>变更对比</h3>
            <div v-for="item in diff" :key="item.field" class="change">
              <b>{{ item.field }}</b><small>原 · {{ item.from }}</small><div>新 · {{ item.to }}</div>
            </div>
          </template>
        </template>
        <div v-for="problem in problems" :key="problem" class="warning">{{ problem }}</div>
        <h3>{{ voting(shown) ? '表决规则' : '审批路径 · ' + shown.steps.length + ' 步' }}</h3>
        <FlowPath :flow="shown" :vote="vote" detail />
        <p v-if="shown.scope !== 'RESOLUTION'" class="note">本流程禁止自审，请核对每步是否有发起人以外的审批人。</p>
        <small v-if="row?.usage_count && stage === 'detail'">已有审批记录引用，不能删除。{{ row.is_active ? '如不再使用，请停用该流程。' : '' }}</small>
      </template>
    </div>
    <template #footer>
      <div class="buttons">
        <el-button v-if="stage === 'rules'" @click="visible=false">关闭</el-button>
        <template v-else-if="stage === 'detail'">
          <el-button plain type="danger" class="delete" :disabled="busy || !!row.usage_count || stale" @click="remove">删除</el-button>
          <el-button :disabled="busy || stale" @click="go('toggle')">{{ row.is_active ? '停用' : '启用' }}</el-button>
          <el-button class="push" :disabled="busy || stale" @click="start(row,true)">复制</el-button>
          <el-button type="primary" :disabled="busy || stale" @click="start(row)">编辑</el-button>
        </template>
        <template v-else-if="stage === 'toggle'">
          <el-button :disabled="busy" @click="go('detail')">返回详情</el-button>
          <el-button :loading="busy" :disabled="stale || (!row.is_active && !voting(row) && problems.length > 0)"
                     :type="row.is_active ? 'warning' : 'primary'" @click="toggle">
            {{ row.is_active ? '确认停用' : '确认启用' }}
          </el-button>
        </template>
        <template v-else-if="stage === 'edit'">
          <el-button @click="cancel">{{ row ? '取消编辑' : '取消' }}</el-button>
          <el-button type="primary" :disabled="stale || (!!row && !diff.length)" @click="preview">预览并核对 ›</el-button>
        </template>
        <template v-else>
          <el-button :disabled="busy" @click="go('edit')">返回编辑</el-button>
          <el-button :loading="busy" type="primary" :disabled="stale" @click="save">确认保存</el-button>
        </template>
      </div>
    </template>
  </el-drawer>
</template>
<script setup>
import { computed, nextTick, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { admin } from '@/shared/api'
import { confirmDanger } from '@/shared/confirm'
import { errorText } from '@/shared/format'
import { APPROVAL_MODE_TEXT, FLOW_SCOPE_TEXT } from '@/shared/labels'
import { voting, newStep, issues, changes, draftOf, flowPayload } from './flowModel'
import FlowPath from './FlowPath.vue'
import FlowStatus from './FlowStatus.vue'
import StepsEditor from './parts/StepsEditor.vue'

const props = defineProps({ members:Array, vote:Object })
const emit = defineEmits(['changed'])
const nameError = '请填写流程名称'
function clearNameError() {
  if (failure.value === nameError) failure.value = ''
}
const visible = ref(false), body = ref(), editor = ref()
const row = ref(null), draft = ref(null), copying = ref(false)
const stage = ref('rules'), busy = ref(false), failure = ref(''), stale = ref(false)
const title = computed(() => ({
  rules:'审批规则', detail:'流程详情', edit:row.value ? '编辑流程' : copying.value ? '复制流程' : '新建流程',
  preview:'保存前核对', toggle:row.value?.is_active ? '停用流程' : '启用流程'
})[stage.value])
const shown = computed(() => stage.value === 'preview' ? draft.value : row.value)
const problems = computed(() => shown.value ? issues(shown.value,props.vote) : [])
const diff = computed(() => draft.value ? changes(row.value,draft.value) : [])
function top() { nextTick(() => { if (body.value) body.value.parentElement.scrollTop = 0 }) }
function go(next) {
  if (!stale.value) failure.value = ''
  stage.value = next
  visible.value = true
  top()
}
function detail(item) {
  stale.value = false
  row.value = item
  draft.value = null
  go('detail')
}
function start(item = null, copy = false) {
  stale.value = false
  copying.value = copy
  row.value = copy ? null : item
  draft.value = draftOf(item,copy)
  go('edit')
}
function cancel() {
  if (stale.value) return refresh()
  if (row.value) detail(row.value)
  else visible.value = false
}
function dismiss(done) {
  if (busy.value) return
  done()
  if (stale.value) emit('changed')
}
function onScope(scope) {
  if (scope !== 'RESOLUTION') draft.value.mode = 'DESIGNATED'
}
function move(i,d) {
  const steps = draft.value.steps
  if (i+d >= 0 && i+d < steps.length) steps.splice(i+d,0,steps.splice(i,1)[0])
}
function addPerson(i,a) {
  const list = draft.value.steps[i].approvers
  if (a.eligible !== false && !list.some(p => p.id === a.id)) list.push(a)
}
function removePerson(i,id) {
  const step = draft.value.steps[i]
  step.approvers = step.approvers.filter(a => a.id !== id)
}
function preview() {
  const form = draft.value
  form.name = form.name.trim()
  if (!form.name) { failure.value = nameError; top(); return }
  if (!voting(form)) {
    if (!editor.value.validate()) return
    form.steps.forEach(s => { s.name = s.name.trim() })
  }
  go('preview')
}
function refresh() { visible.value = false; emit('changed') }
async function submit(action, message) {
  if (busy.value || stale.value) return
  busy.value = true
  try {
    await action()
    ElMessage.success(message)
    refresh()
  } catch (e) {
    failure.value = errorText(e)
    stale.value = ['FLOW_CHANGED','FLOW_IN_USE','NOT_FOUND','APPROVER_NOT_COMMITTEE_MEMBER'].includes(e.code)
    top()
  } finally { busy.value = false }
}
function save() {
  const data = flowPayload(draft.value, row.value)
  if (row.value) return submit(() => admin.updateFlow(row.value.id, data), '流程已更新')
  return submit(() => admin.createFlow(data), '流程已创建')
}
function toggle() {
  const item = row.value
  return submit(() => admin.updateFlow(item.id, { is_active:!item.is_active, expected_version:item.version }),
    item.is_active ? '流程已停用' : '流程已启用')
}
async function remove() {
  const item = row.value
  if (busy.value || item.usage_count) return
  if (!(await confirmDanger('deleteFlow', { name:item.name }))) return
  await submit(() => admin.deleteFlow(item.id, item.version), '流程已删除')
}
defineExpose({ detail, create:() => start(), rules:() => { stale.value = false; go('rules') } })
</script>
<style>
.flow-drawer.el-drawer { --edge:1px solid var(--line); --tint:color-mix(in srgb,var(--accent) 10%,transparent); background:var(--surface); color:var(--text); }
.flow-drawer .el-drawer__header { color:var(--text); margin:0; padding:18px 20px; border-bottom:var(--edge); }
.flow-drawer .el-drawer__footer { padding:14px 16px max(14px,env(safe-area-inset-bottom)); border-top:var(--edge); }
.flow-drawer .warning { background:var(--warning-bg); color:var(--warning); font-size:13px; padding:10px; border-radius:var(--radius-sm); margin:10px 0; }
@media (max-width:440px) {
  .flow-drawer .el-drawer__body { padding:14px; }
  .flow-drawer .el-drawer__footer { padding-inline:10px; }
}
</style>
<style scoped>
.sheet { font-size:14px; overflow-wrap:anywhere; line-height:1.65; font-variant-numeric:tabular-nums; }
.heading,.buttons,.active { display:flex; align-items:center; gap:10px; }
.heading { justify-content:space-between; }
h2 { font-size:19px; margin:0; }
h3 { font-size:16px; margin:20px 0 12px; }
h3:first-child { margin-top:0; }
small { color:var(--muted); display:block; font-size:13px; margin-top:4px; }
.note,.error { padding:12px 14px; border-radius:var(--radius-sm); margin:14px 0; background:var(--glass); }
.error { color:var(--danger); background:var(--danger-bg); }
.fields { display:grid; grid-template-columns:1fr 1.2fr; gap:10px; }
label { min-width:0; display:grid; gap:5px; margin-bottom:11px; }
.active { justify-content:space-between; }
.buttons { justify-content:flex-end; flex-wrap:wrap; gap:8px; }
.buttons .el-button { margin:0; }
.buttons .push { margin-left:auto; }
.change { padding:10px 0; border-bottom:var(--edge); }
.change div { color:var(--accent-text); }
@media(max-width:450px) {
  .buttons .el-button { padding-inline:10px; }
  .fields { grid-template-columns:1fr; gap:0; }
}
</style>
