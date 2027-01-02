<template>
  <el-drawer v-model="open" append-to-body destroy-on-close size="min(510px, 100%)" class="membership-drawer"
             :title="title" :before-close="dismiss" @close="requestId++">
    <div v-if="row" ref="content" class="sheet">
      <div v-if="history.length" class="back">
        <el-button link type="primary" :disabled="busy" @click="back">‹ 返回上一级</el-button>
      </div>
      <div v-if="view !== 'unit'" class="identity">
        <div><strong>{{ personName(row) }}</strong>
          <small>{{ row.real_name ? row.user.nickname || '未设昵称' : row.user.nickname ? '昵称' : '未实名' }} · #{{ row.user.id }}</small>
        </div>
        <MembershipRole v-if="view === 'detail'" :role="row.role" />
        <router-link v-else :to="'/users/' + row.user.id + '/profile'" target="_blank" rel="noopener">用户资料 ↗</router-link>
      </div>
      <div v-if="view !== 'unit'" class="field">
        <span>手机号</span><b class="phone">{{ row.user.phone || '未绑定' }}</b>
        <el-button v-if="view === 'detail'" link type="primary" :disabled="busy" @click="navigate(row, 'user')">关联房屋 ›</el-button>
      </div>
      <div v-if="view !== 'user'" class="field">
        <span>专有部分</span>
        <div><b>{{ row.specific_part }}</b><small>{{ unitInfo(row) }}</small></div>
      </div>
      <div v-if="view === 'detail'" class="field">
        <span>认证时间</span><div>{{ formatDateTime(row.certified_at) }}<small>{{ sourceLabel(row) }}</small></div>
      </div>
      <div class="heading">
        <h3>{{ view === 'user' ? '关联房屋' : '全户成员' }} <small v-if="total !== null">{{ total }} {{ view === 'user' ? '处' : '人' }}</small></h3>
        <router-link v-if="view === 'detail'" :to="'/users/' + row.user.id + '/profile'" target="_blank" rel="noopener">用户资料 ↗</router-link>
      </div>
      <button v-for="item in rows" :key="item.id" class="related" :disabled="busy || (view === 'detail' && item.id === row.id)"
              @click="navigate(item, 'detail')">
        <span v-if="view === 'user'"><b>{{ item.specific_part }}</b><small>{{ unitInfo(item) }}</small></span>
        <span v-else>
          <b>{{ personName(item) }}</b> <small class="inline">#{{ item.user.id }}</small>
          <small class="phone">{{ item.user.phone || '未绑定手机号' }}</small>
        </span>
        <MembershipRole :role="item.role" />
        <span v-if="view !== 'detail' || item.id !== row.id" aria-hidden="true">›</span>
      </button>
      <p v-if="loading" role="status">正在查询…</p>
      <p v-else-if="failure" role="alert">{{ failure }} <el-button link type="primary" @click="load">重试</el-button></p>
      <p v-else-if="!total" class="muted">暂无有效关系</p>
      <el-button v-else-if="rows.length < total" link type="primary" :disabled="busy" @click="load">加载更多</el-button>
    </div>
    <template #footer>
      <div class="footer">
        <el-button v-if="view === 'detail'" plain type="danger" class="revoke" :loading="busy" @click="revoke">
          {{ row.role === 'RESIDENT' ? '移除同住人' : '撤销认证' }}
        </el-button>
        <el-button :disabled="busy" @click="dismiss()">关闭</el-button>
      </div>
    </template>
  </el-drawer>
</template>

<script setup>
import { computed, nextTick, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { admin } from '@/shared/api'
import { confirmDanger } from '@/shared/confirm'
import { errorText, formatDateTime } from '@/shared/format'
import { ROLE_LABELS } from '@/shared/labels'
import MembershipRole from './MembershipRole.vue'
import { personName, sourceLabel, unitInfo } from './memberships'

const emit = defineEmits(['changed'])
const content = ref(null)
const open = ref(false)
const busy = ref(false)
const loading = ref(false)
const failure = ref('')
const row = ref(null)
const rows = ref([])
const total = ref(null)
const view = ref('')
const history = ref([])
const title = computed(() => ({ detail: '关系详情', user: '用户房屋', unit: '全户成员' })[view.value])
let requestId = 0
let page = 1

function show(item, kind = 'detail') {
  history.value = []
  open.value = true
  select(item, kind)
}
defineExpose({ show })

function select(item, kind) {
  row.value = item
  view.value = kind
  page = 1
  rows.value = []
  total.value = null
  nextTick(() => content.value?.parentElement?.scrollTo?.(0, 0))
  load()
}

function navigate(item, kind) {
  history.value.push({ item: row.value, kind: view.value })
  select(item, kind)
}

function back() {
  const previous = history.value.pop()
  select(previous.item, previous.kind)
}

function dismiss(done) {
  if (busy.value) return
  if (done) done()
  else open.value = false
}

async function load() {
  const id = ++requestId
  loading.value = true
  failure.value = ''
  try {
    const scope = view.value === 'user' ? { user_id: row.value.user.id } : { unit_id: row.value.unit_id }
    const data = await admin.memberships({ ...scope, page, page_size: 20 })
    if (requestId !== id) return
    rows.value.push(...data.results)
    total.value = data.count
    page++
  } catch (e) {
    if (requestId === id) failure.value = errorText(e)
  } finally {
    if (requestId === id) loading.value = false
  }
}

async function revoke() {
  if (busy.value) return
  busy.value = true
  const target = row.value
  try {
    const { expected, new_head_name: headName } = await admin.membershipImpact(target.id)
    if (expected?.membership_id !== target.id || expected.role !== target.role) {
      throw Object.assign(new Error('该关系已变更，请刷新后核对'), { code: 'MEMBERSHIP_CHANGED' })
    }
    const resident = target.role === 'RESIDENT'
    const successor = (headName || '用户') + '（#' + expected.new_head_id + '）'
    const effects = []
    if (target.role === 'HEAD') effects.push(expected.new_head_id ? '预计由' + successor + '接任户主' : '没有其他产权业主，户主将暂时空缺')
    if (expected.seat_invalidated) effects.push('这是该用户最后一处产权认证，当前平台任职资格将失效')
    const name = [personName(target) + '（#' + target.user.id + '）', target.user.phone, target.specific_part, ROLE_LABELS[target.role]].filter(Boolean).join(' · ')
    if (resident) {
      if (!(await confirmDanger('removeResident', { name }))) return
    } else if (!(await confirmDanger('revokeMembership', { name, effects }))) return
    const result = await admin.revokeMembership(target.user.id, target.unit_id, expected)
    const messages = [resident ? '已移除同住人' + personName(target) : '已撤销' + personName(target) + '在' + target.specific_part + '的认证']
    if (result.was_head) messages.push(result.new_head_id ? successor + '已接任户主' : '户主暂时空缺')
    if (result.seat_invalidated) messages.push('相关平台任职资格已失效')
    ElMessage.success({ message: messages.join('，'), duration: 5500 })
    open.value = false
    emit('changed')
  } catch (e) {
    ElMessage.error(errorText(e))
    if (e.code === 'MEMBERSHIP_CHANGED') {
      open.value = false
      emit('changed')
    }
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.sheet { --edge:1px solid var(--line); overflow-wrap:anywhere; font-size:14px; font-variant-numeric:tabular-nums; }
.identity,.field,.related,.heading,.footer { display:flex; align-items:center; gap:12px; }
.identity,.heading,.footer { justify-content:space-between; }
.identity { background:var(--tint); padding:16px; border-radius:var(--radius-sm); }
.identity strong { font-size:18px; }
.sheet small { display:block; font-weight:400; color:var(--muted); font-size:13px; margin-top:4px; }
.sheet small.inline,.heading small { display:inline; }
.sheet a { color:var(--accent-text); text-decoration:none; white-space:nowrap; }
.field { border-bottom:1px solid var(--line); padding:15px 0; }
.field > span { color:var(--muted); width:65px; flex:none; }
.phone { font-family:var(--mono); }
.field .el-button { margin-left:auto; }
.heading h3 { font-size:15px; margin:22px 0 14px; }
.back { margin-bottom:14px; }
.related { text-align:left; width:100%; background:var(--glass); color:var(--text); border:var(--edge); border-radius:var(--radius-sm); padding:12px; margin-bottom:9px; font:inherit; }
.related > span:first-child { margin-right:auto; overflow-wrap:anywhere; }
.related:disabled { background:var(--tint); }
.related:enabled:hover { border-color:var(--accent); cursor:pointer; }
.footer > :last-child { margin-left:auto; }
@media (max-width:380px) {
  .field { flex-wrap:wrap; gap:6px; }
  .field > span { width:auto; }
}
</style>
<style>
.membership-drawer.el-drawer { background:var(--surface); color:var(--text); }
.membership-drawer .el-drawer__header { color:var(--text); margin:0; padding:18px 20px; border-bottom:1px solid var(--line); }
.membership-drawer .el-drawer__footer { padding:14px 20px max(14px,env(safe-area-inset-bottom)); border-top:1px solid var(--line); }
</style>
