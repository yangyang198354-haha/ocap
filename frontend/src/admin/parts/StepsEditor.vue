<template>
  <div ref="root" class="steps-editor">
    <div class="step-title"><h3>审批步骤 · {{ steps.length }} / {{ maxSteps }}</h3>
      <el-button type="primary" link :disabled="steps.length >= maxSteps" @click="add">＋ 添加步骤</el-button>
    </div>
    <section v-for="(step,index) in steps" :key="step.key ?? index" class="step" :class="{ open:current === index }">
      <button type="button" class="summary" :aria-expanded="current === index" @click="select(current === index ? -1 : index)">
        <span>{{ current === index ? '▾' : '▸' }} 第 {{ index + 1 }} 步</span>
        <b>{{ step.name || '未命名' }}</b>
        <span :class="{invalid:!step.approvers.length || step.approvers.some(a => a.eligible === false)}">
          {{ strategy(step) }} · {{ step.approvers.length }} 人
        </span>
      </button>
      <div v-show="current === index" class="editor">
        <div v-if="attempted && problem(step)" role="alert" class="invalid">{{ problem(step) }}</div>
        <label>步骤名称
          <el-input v-model="step.name" maxlength="60" show-word-limit placeholder="步骤名称（如财务初审）" />
        </label>
        <div>通过条件</div>
        <el-radio-group v-model="step.strategy" aria-label="通过条件">
          <el-radio value="ANY">或签（任一人同意）</el-radio>
          <el-radio value="ALL">会签（全部人同意）</el-radio>
        </el-radio-group>
        <small>{{ rule(step) }}</small>
        <p v-if="financial && financeWarning(step)" class="warning">{{ financeWarning(step) }}</p>
        <div class="selected">已选审批人 · {{ step.approvers.length }}</div>
        <div v-for="a in step.approvers" :key="a.id" class="member" :class="{invalid:a.eligible === false}">
          <AuthImage :src="a.avatar_url" :alt="person(a)" :size="28" />
          <div><b>{{ person(a) }}</b> · {{ a.identity_label }}<small>{{ a.phone || '未绑定手机' }} · {{ a.account_no || '#' + a.id }}</small></div>
          <el-button type="danger" link @click="emit('remove-approver',index,a.id)">移除</el-button>
        </div>
        <template v-if="current === index">
          <el-input v-model="keyword" clearable placeholder="搜索现任成员姓名、电话或账号" aria-label="搜索审批人" />
          <div class="candidates" aria-label="现任业委会成员">
            <button v-for="a in candidates" :key="a.id" type="button" class="member"
                    :aria-pressed="chosen(step,a)" :disabled="chosen(step,a)" @click="emit('add-approver', index, a)">
              <div><b>{{ person(a) }}</b> · {{ a.identity_label }}
                <small>{{ a.phone || '未绑定手机' }} · {{ a.account_no || '#' + a.id }}</small>
              </div>
              <span>{{ chosen(step,a) ? '✓ 已选' : '＋ 添加' }}</span>
            </button>
            <small v-if="!candidates.length">{{ members.length ? '无匹配成员' : '暂无可选的现任业委会成员，请检查任期与账号绑定。' }}</small>
          </div>
        </template>
        <div class="move">
          <el-button size="small" :disabled="!index" @click="move(index,-1)">↑ 上移</el-button>
          <el-button size="small" :disabled="index === steps.length-1" @click="move(index,1)">↓ 下移</el-button>
          <el-button link type="danger" :disabled="steps.length === 1" @click="remove(index)">移除步骤</el-button>
        </div>
      </div>
    </section>
    <el-button v-if="steps.length > 1" class="add" :disabled="steps.length >= maxSteps" @click="add">＋ 添加步骤</el-button>
  </div>
</template>
<script setup>
import { computed, nextTick, ref } from 'vue'
import AuthImage from '@/portal/parts/AuthImage.vue'
import { financeWarning, maxSteps, person, rule, strategy } from '../flowModel'
const props = defineProps({
  steps:{ type:Array, required:true }, members:{ type:Array, default:() => [] }, financial:Boolean
})
const emit = defineEmits(['add','remove','move','add-approver','remove-approver'])
const root = ref(), current = ref(0), keyword = ref('')
const candidates = computed(() => {
  const q = keyword.value.trim().toLowerCase()
  return props.members.filter(a => a.eligible !== false && [person(a), a.phone, a.account_no, a.nickname]
    .some(value => value && value.toLowerCase().includes(q)))
})
const chosen = (step, a) => step.approvers.some(user => a.id === user.id)
function select(i, scroll = false) {
  current.value = i
  keyword.value = ''
  if (scroll) nextTick(() => root.value?.querySelector('.step.open')?.scrollIntoView?.({ block:'start' }))
}
function add() {
  if (props.steps.length >= maxSteps) return
  const index = props.steps.length
  emit('add')
  select(index,true)
}
function move(i, delta) {
  emit('move',i,delta)
  select(i + delta,true)
}
function remove(i) {
  emit('remove',i)
  select(Math.max(i-1,0),true)
}
const attempted = ref(false)
function problem(step) {
  if (!step.name.trim()) return '请填写步骤名称。'
  if (step.approvers.some(a => a.eligible === false)) return '请移除已无审批资格的人员，并核对剩余审批人。'
  if (!step.approvers.length) return '请至少选择一名现任业委会成员。'
  return ''
}
function validate() {
  attempted.value = true
  const bad = props.steps.findIndex(problem)
  if (bad !== -1) select(bad, true)
  return bad === -1
}
defineExpose({ validate })
</script>
<style scoped>
.step-title,.summary,.move,.member { display:flex; align-items:center; gap:8px; }
.step-title { justify-content:space-between; margin:18px 0 10px; }
.step-title h3 { margin:0; }
.step { border:var(--edge); margin-bottom:10px; border-radius:var(--radius-sm); }
.step.open { border-color:var(--accent); }
.summary,.member { width:100%; text-align:left; padding:10px; background:transparent; font:inherit; color:var(--text); border-width:0; line-height:1.5; }
.summary,button.member { cursor:pointer; }
.summary { min-height:48px; font-size:13px; }
.summary span { flex:none; }
.summary b,.member div { flex:1; min-width:0; overflow-wrap:anywhere; }
.summary b { font-size:14px; }
.editor { border-top:var(--edge); padding:12px; font-size:13px; }
.editor > label { display:grid; gap:4px; margin-bottom:12px; }
.editor .el-radio { margin-right:10px; }
.editor small { color:var(--muted); font-size:12px; display:block; line-height:1.6; }
.selected { margin-top:12px; margin-bottom:6px; font-weight:600; }
.invalid { color:var(--danger); }
.editor > .member { padding:6px 0; }
.editor > .el-input { margin:8px 0; }
.candidates { max-height:183px; overflow:auto; background:var(--glass); border-radius:var(--radius-sm); }
.candidates > small { padding:10px; }
.candidates .member { padding:8px 10px; border-bottom:var(--edge); }
.candidates .member:disabled { cursor:default; }
.candidates .member span { color:var(--accent-text); font-weight:600; }
.candidates .member:hover,.candidates .member[aria-pressed=true] { background:var(--tint); }
.move { margin-top:12px; flex-wrap:wrap; }
.move .el-button { margin:0; }
.move .el-button:last-child { margin-left:auto; }
.add { width:100%; }
@media(max-width:420px) {
  .editor { padding:10px; }
  .editor :deep(.el-radio__label) { font-size:12px; padding-left:4px; }
  .editor .el-radio { margin:0; }
  .editor .el-radio-group { gap:0 6px; }
}
</style>
