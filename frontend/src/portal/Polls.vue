<template>
  <div class="page">
    <MobilePolls v-if="mobile" ref="phoneList" @create="startMobile" />
    <template v-else>
    <PageHead :title="PORTAL_TITLES.polls" description="截止后统一汇总，结果公开">
      <el-button v-if="auth.isChairOrVice" type="primary" @click="showCreate = true">发起</el-button>
    </PageHead>
    <div class="community-line">
      <div class="community-tabs">
        <button v-for="(name,i) in ['全部','进行中','已参与','已结束']" :key="name" :aria-pressed="filter===i" @click="choose(i)">{{ name }}</button>
      </div>
      <span class="muted">共 {{ total }} 项 · 截止前任何人（含发起人）不可查看结果。</span>
    </div>
    <p v-if="loading" role="status">正在加载…</p>
    <el-empty v-else-if="!items.length" description="暂无投票或调查" />
    <div v-else class="survey-grid">
      <article v-for="item in items" :key="item.id" class="card poll-item community-stack">
        <BusinessArt :name="item.kind === 'REP_VOTE' ? 'vote' : 'survey'" />
        <div class="poll-copy">
          <div class="community-line">
            <span class="muted">{{ item.kind === 'REP_VOTE' ? '业主代表表决' : '意见收集' }} · <strong :class="{ 'is-open':item.status==='OPEN' }">{{ statusLabel('poll', item.status) }}</strong> · 截止 {{ formatDateTime(item.deadline) }}</span>
          </div>
          <router-link class="poll-link" :to="`/polls/${item.id}`">{{ item.title }}</router-link>
          <span class="muted">{{ item.kind==='REP_VOTE'?'受邀业主代表':item.survey_scope==='OWNERS_ONLY'?'仅产权业主':'产权业主和同住人' }} · {{ item.can_respond?'待填写':item.responded?'已参与':'未参与' }}</span>
        </div>
        <div class="community-line"><small>{{ item.question_count }} 道题</small>
          <b>{{ item.status==='CLOSED'?'查看结果':item.can_respond?'立即参与':'查看详情' }} ›</b>
        </div>
      </article>
    </div>
    <PagerBar panel :total="total" :page="page" :page-size="pageSize" @change="gotoPage" @update:page-size="setPageSize" />

    </template>
    <el-dialog class="activity-editor" :fullscreen="mobile" @closed="preview=false" :close-on-click-modal="!mobile" :show-close="!creating" :close-on-press-escape="!creating" v-model="showCreate" :title="mobile ? (form.kind==='REP_VOTE'?'发起表决':'发起征集') : '发起业主代表表决或意见收集'"  width="min(94vw,680px)">
      <ActivityPreview v-if="mobile && preview" :form="form" :files="files" :audience="audience" :deadline="deadline" />
      <template v-else>
      <p v-if="limits && limits.poll_max_questions" class="muted poll-limits">
        最多 {{ limits.poll_max_questions }} 道题；单选/多选题选项 {{ limits.poll_options_min }} ~ {{ limits.poll_options_max }} 个；表决窗口不少于 {{ limits.vote_min_window_minutes }} 分钟
      </p>
      <el-radio-group v-if="!mobile" v-model="form.kind">
        <el-radio-button value="SURVEY">意见收集</el-radio-button>
        <el-radio-button value="REP_VOTE">业主代表表决</el-radio-button>
      </el-radio-group>
      <el-select v-if="form.kind === 'SURVEY'" v-model="form.survey_scope" placeholder="征集对象" style="margin-top: 10px; width: 100%">
        <el-option label="仅产权业主" value="OWNERS_ONLY" />
        <el-option label="产权业主和同住人" value="OWNERS_AND_RESIDENTS" />
      </el-select>
      <p v-if="form.kind === 'SURVEY'" class="muted">每个专有部分限交一份。参与名单展示头像，仅本人可查看自己的答案。</p>
      <el-input v-model="form.title" placeholder="标题" maxlength="200" style="margin-top: 10px" />
      <el-input v-model="form.description" type="textarea" :rows="2" :placeholder="form.kind==='REP_VOTE' ? '表决事项（选填）' : '征集说明（选填）'" style="margin-top: 10px" />
      <ActivityUpload v-model="files" v-model:busy="uploading" purpose="POLL" />
      <label v-if="mobile">截止时间<input type="datetime-local" v-model="form.deadline" /></label>
      <el-date-picker v-else v-model="form.deadline" type="datetime" placeholder="截止时间" style="margin-top: 10px; width: 100%" />
      <div v-for="(q, qi) in form.questions" :key="qi" class="list-item-top" style="margin-top: 12px">
        <el-input v-model="q.title" :placeholder="`题目 ${qi + 1}`" />
        <div class="row" style="margin-top: 6px">
          <el-select v-model="q.qtype" style="width: 200px" @change="resetOptions(q)">
            <el-option label="同意/反对/弃权" value="AGREE_OPPOSE_ABSTAIN" />
            <el-option label="单选" value="SINGLE" />
            <el-option label="多选" value="MULTI" />
            <el-option label="打分（1~5）" value="SCORE" />
            <el-option label="文本" value="TEXT" />
          </el-select>
          <el-checkbox v-model="q.required">必答</el-checkbox>
          <el-button v-if="mobile && qi" size="small" @click="form.questions.splice(qi-1,0,...form.questions.splice(qi,1))">上移</el-button>
          <el-button v-if="form.questions.length > 1" size="small" @click="removeQuestion(qi)">删除题目</el-button>
        </div>
        <div v-if="['SINGLE', 'MULTI'].includes(q.qtype)" class="row" style="margin-top: 6px">
          <div v-for="(o, oi) in q.options" :key="oi" class="row">
            <el-input v-model="q.options[oi]" :placeholder="`选项 ${oi + 1}`" maxlength="200" style="max-width:160px" />
            <el-button v-if="mobile && q.options.length>(limits?.poll_options_min || 2)" link @click="q.options.splice(oi,1)">移除</el-button>
          </div>
          <el-button size="small" :disabled="q.options.length >= (limits?.poll_options_max || 10)" @click="q.options.push('')">加选项</el-button>
        </div>
      </div>
      <el-button :disabled="mobile && form.questions.length>=limits?.poll_max_questions" style="margin-top: 10px" @click="addQuestion">加题目</el-button>
      </template>
      <template #footer>
        <el-button :disabled="creating || uploading" @click="mobile && preview ? preview=false : showCreate=false">{{ mobile && preview ? '返回修改':'取消' }}</el-button>
        <el-button type="primary" :disabled="uploading" :loading="creating" @click="mobile ? proceed() : create()">{{ mobile ? (preview?'发布':'预览'):'提交' }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import ActivityPreview from './parts/ActivityPreview.vue'
import { ElMessageBox } from 'element-plus'
import MobilePolls from './parts/MobilePolls.vue'
import { inject } from 'vue'
import BusinessArt from './parts/BusinessArt.vue'
import ActivityUpload from './parts/ActivityUpload.vue'
import PageHead from '@/shared/PageHead.vue'
import { PORTAL_TITLES } from '@/layout/menus'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { meApi, pollApi } from '@/shared/api'
import PagerBar from '@/shared/PagerBar.vue'
import { useAuthStore } from '@/stores/auth'
import { errorText, formatDateTime } from '@/shared/format'
import { statusLabel } from '@/shared/labels'
import { usePaging } from '@/shared/usePaging'

const auth = useAuthStore()
const mobile = inject('mobileParticipation', ref(false))
const phoneList = ref(null)
const creating = ref(false)
watch(mobile, active => { if (!active) load() })
const filter = ref(0)
const filters = computed(() => ({ mobile: 1, ...[{}, {status:'OPEN'}, {responded:1}, {status:'CLOSED'}][filter.value] }))
const { items, total, page, pageSize, reload, goto, setPageSize, loading, clear } = usePaging({ fetch: pollApi.list, filters })
function choose(i) {
  filter.value = i
  clear()
  load()
}
const limits = ref(null)
const showCreate = ref(false)
const newQuestion = () => ({ title: '', qtype: 'AGREE_OPPOSE_ABSTAIN', required: true, options: ['', ''] })
const files = ref([])
const uploading = ref(false)
const form = reactive({
  kind: 'SURVEY', survey_scope: 'OWNERS_AND_RESIDENTS', title: '', description: '', deadline: null,
  questions: [newQuestion()]
})

function startMobile(kind) {
  if (!auth.isChairOrVice) return
  files.value = []
  Object.assign(form,{kind,title:'',description:'',deadline:null,survey_scope:'OWNERS_AND_RESIDENTS',questions:[newQuestion()]})
  showCreate.value = true
}
function addQuestion() {
  form.questions.push(newQuestion())
}

function resetOptions(q) {
  q.options = ['SINGLE', 'MULTI'].includes(q.qtype) ? ['', ''] : []
}

async function load() {
  try {
    await reload()
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function gotoPage(n) {
  try {
    await goto(n)
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

async function loadLimits() {
  try {
    limits.value = await meApi.limits()
  } catch (e) {
    limits.value = null
  }
}

const audience = computed(() => form.kind==='REP_VOTE'?'仅受邀业主代表':form.survey_scope==='OWNERS_ONLY'?'仅产权业主':'产权业主和同住人')
const deadline = computed(() => form.deadline)
async function removeQuestion(i) {
  if (mobile.value && !await ElMessageBox.confirm('将移除此题及其选项。','删除题目').catch(()=>false)) return
  form.questions.splice(i,1)
}
const preview = ref(false)
async function proceed() {
  if (creating.value || uploading.value || !auth.isChairOrVice) return
  if (!form.title.trim()) return ElMessage.warning('请填写标题')
  for (const [i,q] of form.questions.entries()) {
    if (!q.title.trim()) return ElMessage.warning('请填写第 '+(i+1)+' 题的题目')
    if (['SINGLE','MULTI'].includes(q.qtype)) {
      const options = q.options.map(o=>o.trim())
      if (options.some(o=>!o) || new Set(options).size!==options.length) return ElMessage.warning('第 '+(i+1)+' 题的选项不能为空或重复')
    }
  }
  if (!(Date.parse(deadline.value)>Date.now()+(limits.value?.vote_min_window_minutes || 0)*60000)) {
    return ElMessage.warning('请选择符合时间要求的截止时间')
  }
  if (!preview.value) {
    preview.value = true
    document.querySelector('.activity-editor')?.scrollTo?.(0,0)
    return
  }
  if (await ElMessageBox.confirm(form.title+' · '+audience.value,'确认发布',{confirmButtonText:'确认发布',cancelButtonText:'返回'}).catch(()=>false)) await create()
}

async function create() {
  if (uploading.value || creating.value) return
  const body = {
    kind: form.kind,
    title: form.title,
    description: form.description,
    ...(files.value.length ? { attachment_ids: files.value.map(f=>f.id) } : {}),
    deadline: form.deadline ? new Date(form.deadline).toISOString() : '',
    questions: form.questions.map((q) => ({
      title: q.title,
      qtype: q.qtype,
      required: q.required,
      options: ['SINGLE', 'MULTI'].includes(q.qtype) ? q.options.map((o) => o.trim()) : []
    }))
  }
  if (form.kind === 'SURVEY') body.survey_scope = form.survey_scope
  creating.value = true
  try {
    await pollApi.create(body)
    files.value = []
    showCreate.value = false
    ElMessage.success('已创建')
    if (mobile.value) phoneList.value?.refresh()
    else load()
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally { creating.value = false }
}

onMounted(async () => {
  await auth.fetchMe().catch(() => null)
  if (!mobile.value) load()
  loadLimits()
})
</script>

<style scoped>
.survey-grid .poll-item { grid-template-columns:auto minmax(0,1fr); grid-template-rows:1fr auto; align-items:center }
.poll-item .business-art { width:60px; height:54px }
.poll-copy { overflow-wrap:anywhere }
.poll-copy .poll-link { display:block; margin:6px 0 }
.poll-item > .community-line { grid-column:1/-1; border-top:1px solid var(--line); padding-top:14px }
@media(max-width:600px) {
  .poll-item .business-art { width:51px; height:46px }
}
</style>
