<template>
  <div class="page" :class="{'activity-reader':mobile}">
    <header v-if="mobile && poll" class="card">
      <div class="community-line"><strong>{{ rep?'业主代表表决':'意见收集' }}</strong><span>{{ poll.status==='CLOSED'?'已结束':expired?'已截止，结果统计中':'进行中' }}</span></div>
      <h1>{{ poll.title }}</h1>
      <small v-if="poll.creator_name">{{ poll.creator_name }} · {{ formatDateTime(poll.created_at) }} 发起<br></small>
      <small>截止 {{ formatDateTime(poll.deadline) }}</small>
    </header>
    <BusinessBanner v-else-if="poll" :name="poll.kind === 'REP_VOTE' ? 'vote' : 'survey'"
                    :label="poll.kind === 'REP_VOTE' ? '业主代表表决' : '意见收集'"
                    :description="`状态：${statusLabel('poll', poll.status)} · 截止：${formatDateTime(poll.deadline)}`">
      {{ poll.title }}
    </BusinessBanner>
    <PageHead v-else-if="!mobile" :title="PORTAL_TITLES.polls + '详情'" />
    <div v-if="mobile && poll && failure" class="card" role="alert">{{ failure }} <el-button @click="load">刷新状态</el-button></div>
    <div v-if="poll" :class="poll.status==='CLOSED' ? 'community-stack' : 'survey-layout'">
      <div class="community-stack">
      <div class="card">
      <p class="muted" v-if="!mobile && poll.creator_name">发起人 {{ poll.creator_name }} · {{ formatDateTime(poll.created_at) }} 发起</p>
      <ActivityContent :title="poll.kind==='REP_VOTE' ? '表决事项' : '征集说明'"
        :text="poll.description || poll.questions?.map(q=>q.title).join('\n')" :files="poll.attachments" />
      </div>
      <div v-if="mobile && poll.status==='OPEN'" class="card">
        <strong>{{ rep?'受邀业主代表':poll.survey_scope==='OWNERS_ONLY'?'产权业主':'产权业主和同住人' }} · {{ poll.questions.length }} 道题</strong>
        <p v-if="expired">已截止，结果统计中</p>
        <p v-else-if="!unit && (poll.my_response || submitted)">你已提交，本次回答无法修改。截止后可查看汇总结果。</p>
        <p v-else-if="!unit && !poll.can_respond">你不在本次参与范围内，截止后可查看汇总结果。</p>
        <p v-else-if="!unit">每人仅可提交一次，截止前不展示汇总结果。</p>
      </div>
      <div v-if="unit" class="card">
        <strong>本户反馈</strong>
        <p class="muted">每个专有部分限交一份，提交人和答案对本专有部分的产权业主可见。</p>
        <el-select v-if="poll.units.length > 1" v-model="unitId" aria-label="选择专有部分"
          :disabled="review || sending">
          <el-option v-for="u in poll.units" :key="u.unit_id" :value="u.unit_id"
            :label="u.specific_part + (u.responded ? ' · 已提交' : ' · 未提交')" />
        </el-select>
        <strong v-else>{{ unit.specific_part }}</strong>
        <p v-if="unit.response">提交人 {{ unit.response.submitted_by }} · {{ formatDateTime(unit.response.submitted_at) }}</p>
        <p v-else-if="unit.responded">本专有部分已提交，仅提交人和本专有部分的产权业主可查看答案。</p>
      </div>
      <div v-for="(q,i) in visibleQuestions" :key="q.id" class="card survey-question" :class="{invalid:mobile && invalid===q.id && !answered(q)}" :id="'question-'+q.id">
        <span class="muted">{{ i+1 }} / {{ poll.questions.length }}　</span>
        <strong>{{ q.title }}</strong>
        <span class="muted" style="margin-left: 6px">{{ q.required ? '必答' : '选答' }}</span>
        <p v-if="mobile && invalid===q.id && !answered(q)" role="alert">请完成这道必答题</p>
        <p v-if="unit?.response" style="white-space:pre-wrap;overflow-wrap:anywhere">{{ answerText(q) }}</p>
        <div v-else-if="!unit?.responded" style="margin-top: 8px">
          <el-radio-group v-if="q.qtype === 'AGREE_OPPOSE_ABSTAIN'" v-model="answers[q.id]" :disabled="!canAnswer || review">
            <el-radio value="AGREE">同意</el-radio>
            <el-radio value="DISAGREE">反对</el-radio>
            <el-radio value="ABSTAIN">弃权</el-radio>
          </el-radio-group>
          <el-radio-group v-else-if="q.qtype === 'SINGLE'" v-model="answers[q.id]" :disabled="!canAnswer || review">
            <el-radio v-for="o in q.options" :key="o" :value="o">{{ o }}</el-radio>
          </el-radio-group>
          <el-checkbox-group v-else-if="q.qtype === 'MULTI'" v-model="answers[q.id]" :disabled="!canAnswer || review">
            <el-checkbox v-for="o in q.options" :key="o" :value="o">{{ o }}</el-checkbox>
          </el-checkbox-group>
          <el-rate v-else-if="q.qtype === 'SCORE'" v-model="answers[q.id]" :max="5" :disabled="!canAnswer || review" />
          <el-input v-else v-model="answers[q.id]" type="textarea" :rows="2" :disabled="!canAnswer || review" />
        </div>
      </div>
      <div v-if="result" class="card" style="margin-top: 14px">
        <h2 v-if="poll.kind==='SURVEY'" class="section-title">汇总结果（{{ result.responses }} 份意见）</h2>
        <h2 v-else class="section-title">结果（参与 {{ result.responses }}<template v-if="result.participants"> / {{ result.participants }}</template>）</h2>
        <div v-for="row in result.questions || []" :key="row.id" style="margin-bottom: 10px">
          <p style="margin: 4px 0">{{ row.title }}</p>
          <template v-if="row.options">
            <div v-for="o in row.options" :key="o.value" class="muted">{{ o.value }}：{{ o.count }}（{{ o.percentage }}%）<div class="community-meter"><i :style="{width:o.percentage+'%'}" /></div></div>
          </template>
          <template v-else-if="row.counts">
            <VoteBreakdown :counts="{agree:row.counts.AGREE,disagree:row.counts.DISAGREE,abstain:row.counts.ABSTAIN}"
              :base="row.denominator" :passed="row.passed" />
          </template>
          <div v-else-if="row.average !== undefined" class="muted">平均分 {{ row.average }}（{{ row.count }} 份）</div>
          <div v-else class="muted">共 {{ row.count }} 条文本回答</div>
        </div>
      </div>
      <PollParticipants v-if="poll.status==='CLOSED'" :key="poll.id" :poll="poll" :count="result?.responses" />
      <div v-if="poll.status==='CLOSED'" class="community-line">
        <el-button v-if="!result" @click="loadResult">查看结果</el-button>
        <span v-if="poll.my_response" class="muted">你已提交</span>
        <router-link :to="mobile ? {path:'/polls',query:{status:'CLOSED',kind:poll.kind}} : '/polls'">返回列表</router-link>
      </div>
      </div>
      <template v-if="mobile">
        <div v-if="canAnswer" class="activity-dock">
          <div><small>{{ required.length ? '必答进度 '+complete+' / '+required.length : '全部为选答题' }}</small>
            <div v-if="required.length" class="community-meter"><i :style="{width:100*complete/required.length+'%'}" /></div>
          </div>
          <el-button type="primary" :disabled="sending" @click="check">{{ rep?'提交表决':'提交答卷' }}</el-button>
        </div>
        <InfoSheet v-if="review" title="提交前核对" @dismiss="!sending && (review=false)">
          <h3 v-if="unit">{{ unit.specific_part }}</h3>
          <div v-for="(q,i) in poll.questions" :key="q.id"><strong>{{ i+1 }}. {{ q.title }}</strong><p>{{ answerText(q) }}</p></div>
          <p>提交后无法修改，结果将在截止后统一公开。</p>
          <p v-if="issue" role="alert">{{ issue }}</p>
          <div class="community-line">
            <el-button :disabled="sending" @click="review=false">继续修改</el-button>
            <el-button type="primary" :disabled="!canAnswer" :loading="sending" @click="submit">{{ issue?'重新提交':'确认提交' }}</el-button>
          </div>
        </InfoSheet>
      </template>
      <aside v-else-if="poll.status!=='CLOSED'" class="card survey-summary community-stack">
        <strong v-if="unit?.responded">{{ unit.response?.mine ? '你已提交' : '本专有部分已提交' }}</strong>
        <template v-else>
        <div class="community-line"><strong>填写进度</strong>{{ filled }} / {{ poll.questions.length }}</div>
        <div class="community-meter"><i :style="{width:100*filled/(poll.questions.length || 1)+'%'}" /></div>
        </template>
        <small class="muted">截止 {{ formatDateTime(poll.deadline) }}</small>
        <template v-if="review">
          <strong v-if="unit">{{ unit.specific_part }}</strong>
          <strong>请核对回答，提交后无法修改</strong>
          <div v-for="q in poll.questions" :key="q.id">{{ q.title }}<p>{{ answerText(q) }}</p></div>
          <el-button :disabled="sending" @click="review=false">返回修改</el-button>
          <el-button type="primary" :loading="sending" @click="submit">确认提交</el-button>
        </template>
      <div class="row" style="margin-top: 14px">
        <el-button v-if="canAnswer && !review" type="primary" @click="check">一键提交</el-button>
        <span v-else-if="!unit && (poll.my_response || submitted)" class="muted">你已提交</span>
        <span v-else-if="!unit && poll.status === 'OPEN' && !poll.can_respond" class="muted">你不在本次参与范围内</span>

      </div>
        <router-link to="/polls">返回列表</router-link>
      </aside>
    </div>
    <div v-else-if="mobile" class="card" role="status">{{ failure || '正在加载…' }} <el-button v-if="failure" @click="load">重试</el-button></div>
    <div class="card" v-else><el-empty description="投票不存在或无权查看" /></div>
  </div>
</template>

<script setup>
import BusinessBanner from './parts/BusinessBanner.vue'
import { inject, onBeforeUnmount, watch } from 'vue'
import InfoSheet from './parts/InfoSheet.vue'
import './parts/mobileActivity.css'
import VoteBreakdown from './parts/VoteBreakdown.vue'
import ActivityContent from './parts/ActivityContent.vue'
import PollParticipants from './parts/PollParticipants.vue'
import PageHead from '@/shared/PageHead.vue'
import { PORTAL_TITLES } from '@/layout/menus'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { pollApi } from '@/shared/api'
import { errorText, formatDateTime } from '@/shared/format'
import { statusLabel } from '@/shared/labels'

const refreshInbox = inject('refreshInbox', () => {})
const route = useRoute()
const poll = ref(null)
const mobile = inject('mobileParticipation',ref(false))
const pollKind = inject('pollKind',ref(''))
const rep = computed(() => poll.value?.kind==='REP_VOTE')
const failure = ref('')
const issue = ref('')
const invalid = ref(null)
const now = ref(Date.now())
const expired = computed(() => mobile.value && Date.parse(poll.value?.deadline)<=now.value)
let timer, disposed = false
onBeforeUnmount(() => { disposed = true; clearInterval(timer); pollKind.value='' })
const result = ref(null)
const unitId = ref(null)
const unit = computed(() => poll.value?.units?.find(u => u.unit_id === unitId.value))
const visibleQuestions = computed(() => poll.value.status==='CLOSED' && !unit.value?.response
  ? [] : poll.value.questions || [])
const drafts = reactive({})
const answers = computed(() => drafts[unitId.value] || {})

const review = ref(false)
const sending = ref(false)
const submitted = ref(false)
const answered = q => {
  const v = answers.value[q.id]
  return Array.isArray(v) ? v.length>0 : Boolean(v && String(v).trim())
}
const filled = computed(() => poll.value.questions.filter(answered).length)
function answerText(q) {
  const v = answers.value[q.id]
  if (!answered(q)) return '未填写'
  if (q.qtype==='AGREE_OPPOSE_ABSTAIN') return {AGREE:'同意',DISAGREE:'反对',ABSTAIN:'弃权'}[v]
  return Array.isArray(v) ? v.join('、') : v
}
const required = computed(() => poll.value.questions.filter(q=>q.required))
const complete = computed(() => required.value.filter(answered).length)
watch(unitId, () => { invalid.value=null })
function check() {
  now.value = Date.now()
  if (!canAnswer.value) return
  issue.value = ''
  const missing = poll.value.questions.find(q => q.required && !answered(q))
  invalid.value = missing?.id
  if (missing) {
    document.getElementById('question-'+missing.id)?.scrollIntoView?.({ block:'center' })
    return ElMessage.warning('请完成必答题「'+missing.title+'」')
  }
  review.value = true
}
const canAnswer = computed(() => !expired.value && !submitted.value && poll.value?.status === 'OPEN' &&
  poll.value.can_respond && !unit.value?.responded && !poll.value.my_response)

async function load() {
  failure.value = ''
  try {
    const data = await pollApi.detail(route.params.id)
    if (disposed) return
    poll.value = data
    now.value = Date.now()
    pollKind.value = poll.value.kind
    clearInterval(timer)
    const delay = Date.parse(poll.value.deadline)-Date.now()
    if (mobile.value && poll.value.status==='OPEN' && delay>0) {
      timer = setInterval(() => {
        now.value = Date.now()
        if (expired.value) {
          clearInterval(timer)
          review.value = false
          if (!sending.value) load()
        }
      },1000)
    }
    const units = poll.value.units || []
    if (!units.some(u => u.unit_id === unitId.value)) {
      unitId.value = (units.find(u => !u.responded) || units[0])?.unit_id ?? null
    }
    for (const u of units.length ? units : [{ unit_id: null }]) {
      if (!u.responded && drafts[u.unit_id] && !poll.value.my_response) continue
      const draft = drafts[u.unit_id] = {}
      for (const q of poll.value.questions || []) {
        draft[q.id] = q.qtype === 'MULTI' ? [] : q.qtype === 'SCORE' ? 0 : ''
      }
      for (const a of u.response?.answers || poll.value.my_response || []) {
        const q = poll.value.questions.find(x => x.id === a.question_id)
        draft[a.question_id] = q?.qtype === 'MULTI' ? a.value.split(',') : q?.qtype === 'SCORE' ? Number(a.value) : a.value
      }
    }
    submitted.value = false
    if (poll.value.status==='CLOSED' && poll.value.results) result.value = poll.value.results
    else if (mobile.value && poll.value.status==='CLOSED') await loadResult()
  } catch (e) {
    failure.value = errorText(e)
    ElMessage.error(failure.value)
  }
}

async function submit() {
  now.value = Date.now()
  if (!review.value || !canAnswer.value || sending.value) return
  sending.value = true
  const body = []
  for (const q of poll.value.questions) {
    const value = answers.value[q.id]
    if (!answered(q)) continue
    body.push({ question_id: q.id, value: q.qtype === 'SCORE' ? String(value) : value })
  }
  try {
    await pollApi.respond(route.params.id, body, unitId.value)
    refreshInbox()
    if (disposed) return
    submitted.value = true
    review.value = false
    ElMessage.success('已提交')
    await load()
  } catch (e) {
    if (disposed) return
    issue.value = errorText(e)
    if (['ALREADY_VOTED', 'POLL_CLOSED'].includes(e.code)) {
      review.value = false
      submitted.value = true
      await load()
      refreshInbox()
    }
    ElMessage.error(errorText(e))
  } finally {
    sending.value = false
  }
}

async function loadResult() {
  if (poll.value.status !== 'CLOSED') return
  try {
    const data = await pollApi.result(route.params.id)
    result.value = data.results
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

onMounted(load)
</script>
