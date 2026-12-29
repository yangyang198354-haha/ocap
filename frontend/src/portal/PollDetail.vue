<template>
  <div class="page">
    <BusinessBanner v-if="poll" :name="poll.kind === 'REP_VOTE' ? 'vote' : 'survey'"
                    :label="poll.kind === 'REP_VOTE' ? '业主代表表决' : '意见收集'"
                    :description="`状态：${statusLabel('poll', poll.status)} · 截止：${formatDateTime(poll.deadline)}`">
      {{ poll.title }}
    </BusinessBanner>
    <PageHead v-else :title="PORTAL_TITLES.polls + '详情'" />
    <div v-if="poll" :class="poll.status==='CLOSED' ? 'community-stack' : 'survey-layout'">
      <div class="community-stack">
      <div class="card">
      <p class="muted" v-if="poll.creator_name">发起人 {{ poll.creator_name }} · {{ formatDateTime(poll.created_at) }} 发起</p>
      <ActivityContent :title="poll.kind==='REP_VOTE' ? '表决事项' : '征集说明'"
        :text="poll.description || poll.questions?.map(q=>q.title).join('\n')" :files="poll.attachments" />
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
      <div v-for="(q,i) in visibleQuestions" :key="q.id" class="card survey-question" :id="'question-'+q.id">
        <span class="muted">{{ i+1 }} / {{ poll.questions.length }}　</span>
        <strong>{{ q.title }}</strong>
        <span class="muted" style="margin-left: 6px">{{ q.required ? '必答' : '选答' }}</span>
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
        <router-link to="/polls">返回列表</router-link>
      </div>
      </div>
      <aside v-if="poll.status!=='CLOSED'" class="card survey-summary community-stack">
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
    <div class="card" v-else><el-empty description="投票不存在或无权查看" /></div>
  </div>
</template>

<script setup>
import BusinessBanner from './parts/BusinessBanner.vue'
import { inject } from 'vue'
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
function check() {
  const missing = poll.value.questions.find(q => q.required && !answered(q))
  if (missing) {
    document.getElementById('question-'+missing.id)?.scrollIntoView?.({ block:'center' })
    return ElMessage.warning('请完成必答题「'+missing.title+'」')
  }
  review.value = true
}
const canAnswer = computed(() => !submitted.value && poll.value?.status === 'OPEN' &&
  poll.value.can_respond && !unit.value?.responded && !poll.value.my_response)

async function load() {
  try {
    poll.value = await pollApi.detail(route.params.id)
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
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function submit() {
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
    submitted.value = true
    review.value = false
    ElMessage.success('已提交')
    await load()
  } catch (e) {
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
