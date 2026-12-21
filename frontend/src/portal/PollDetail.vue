<template>
  <div class="page">
    <PageHead :title="poll?.title || PORTAL_TITLES.polls + '详情'" />
    <div class="survey-layout" v-if="poll">
      <div class="community-stack">
      <div class="card">
      <p class="muted">{{ poll.description }}</p>
      <p class="muted">
        {{ poll.kind === 'REP_VOTE' ? '业主代表投票' : '调查' }} · 状态：{{ statusLabel('poll', poll.status) }} · 截止：{{ formatDateTime(poll.deadline) }}
      </p>
      </div>
      <div v-for="(q,i) in poll.questions || []" :key="q.id" class="card survey-question" :id="'question-'+q.id">
        <span class="muted">{{ i+1 }} / {{ poll.questions.length }}　</span>
        <strong>{{ q.title }}</strong>
        <span class="muted" style="margin-left: 6px">{{ q.required ? '必答' : '选答' }}</span>
        <div style="margin-top: 8px">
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
        <h2 class="section-title">结果（参与 {{ result.responses }}<template v-if="result.participants"> / {{ result.participants }}</template>）</h2>
        <div v-for="row in result.questions || []" :key="row.id" style="margin-bottom: 10px">
          <p style="margin: 4px 0">{{ row.title }}</p>
          <template v-if="row.options">
            <div v-for="o in row.options" :key="o.value" class="muted">{{ o.value }}：{{ o.count }}（{{ o.percentage }}%）<div class="community-meter"><i :style="{width:o.percentage+'%'}" /></div></div>
          </template>
          <template v-else-if="row.counts">
            <div class="muted">同意 {{ row.counts.AGREE }} · 反对 {{ row.counts.DISAGREE }} · 弃权 {{ row.counts.ABSTAIN }}</div>
            <div v-if="row.denominator" class="muted">分母 {{ row.denominator }}，{{ row.passed ? '通过' : '未通过' }}</div>
          </template>
          <div v-else-if="row.average !== undefined" class="muted">平均分 {{ row.average }}（{{ row.count }} 人）</div>
          <div v-else class="muted">共 {{ row.count }} 条文本回答</div>
        </div>
      </div>
      </div>
      <aside class="card survey-summary community-stack">
        <div class="community-line"><strong>填写进度</strong>{{ filled }} / {{ poll.questions.length }}</div>
        <div class="community-meter"><i :style="{width:100*filled/(poll.questions.length || 1)+'%'}" /></div>
        <small class="muted">截止 {{ formatDateTime(poll.deadline) }}</small>
        <template v-if="review">
          <strong>请核对回答，提交后无法修改</strong>
          <div v-for="q in poll.questions" :key="q.id">{{ q.title }}<p>{{ answerText(q) }}</p></div>
          <el-button :disabled="sending" @click="review=false">返回修改</el-button>
          <el-button type="primary" :loading="sending" @click="submit">确认提交</el-button>
        </template>
      <div class="row" style="margin-top: 14px">
        <el-button v-if="canAnswer && !review" type="primary" @click="check">一键提交</el-button>
        <span v-else-if="poll.my_response || submitted" class="muted">你已提交</span>
        <span v-else-if="poll.status === 'OPEN' && !poll.can_respond" class="muted">你不在本次参与范围内</span>
        <el-button v-if="poll.status === 'CLOSED'" @click="loadResult">查看结果</el-button>
      </div>
        <router-link to="/polls">返回列表</router-link>
      </aside>
    </div>
    <div class="card" v-else><el-empty description="投票不存在或无权查看" /></div>
  </div>
</template>

<script setup>
import { inject } from 'vue'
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
const answers = reactive({})

const review = ref(false)
const sending = ref(false)
const submitted = ref(false)
const answered = q => {
  const v = answers[q.id]
  return Array.isArray(v) ? v.length>0 : Boolean(v && String(v).trim())
}
const filled = computed(() => poll.value.questions.filter(answered).length)
function answerText(q) {
  const v = answers[q.id]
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
const canAnswer = computed(() => !submitted.value && poll.value?.status === 'OPEN' && poll.value?.can_respond && !poll.value?.my_response)

async function load() {
  try {
    poll.value = await pollApi.detail(route.params.id)
    for (const q of poll.value.questions || []) {
      if (!(q.id in answers)) answers[q.id] = q.qtype === 'MULTI' ? [] : q.qtype === 'SCORE' ? 0 : ''
    }
    for (const a of poll.value.my_response || []) {
      const q = poll.value.questions.find((x) => x.id === a.question_id)
      answers[a.question_id] = q?.qtype === 'MULTI' ? a.value.split(',') : q?.qtype === 'SCORE' ? Number(a.value) : a.value
    }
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
    const value = answers[q.id]
    if (!answered(q)) continue
    body.push({ question_id: q.id, value: q.qtype === 'SCORE' ? String(value) : value })
  }
  try {
    await pollApi.respond(route.params.id, body)
    refreshInbox()
    submitted.value = true
    review.value = false
    ElMessage.success('已提交')
    load()
  } catch (e) {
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
