<template>
  <div class="activity-mobile">
    <nav class="act-segments" aria-label="活动类型">
      <button :aria-pressed="!rep" @click="select(false)">意见收集</button>
      <button :aria-pressed="rep" @click="select(true)">业主代表表决</button>
    </nav>
    <div class="poll-hero">
      <img class="scene" :src="images['../../../../miniprogram/static/me/'+theme.current+'.jpg']" alt="">
      <BusinessArt :name="rep?'vote':'survey'" />
      <small>{{ rep?'代表议事':'社区调查' }}</small>
      <strong>{{ rep?'参与小区事务表决':'听听你的想法' }}</strong>
      <small>{{ rep?'仅受邀业主代表可参与。':'每个专有部分限交一份。' }}<br>截止后统一公开汇总结果。</small>
    </div>
    <div class="act-line">
      <nav class="act-segments" aria-label="活动状态">
        <button :aria-pressed="!closed" @click="select(rep,false)">进行中{{ !closed && !loading && meta.pending_count ? ' · '+meta.pending_count+(rep?' 待表决':' 待填') : '' }}</button>
        <button :aria-pressed="closed" @click="select(rep,true)">已结束</button>
      </nav>
      <button v-if="auth.isChairOrVice" class="act-link" @click="$emit('create',kind)">{{ rep?'发起表决':'发起征集' }}</button>
    </div>
    <label class="mine"><input type="checkbox" :checked="mine" @change="select(rep,closed,!mine)"> 我参与的</label>
    <router-link v-for="r in rows" :key="r.id" class="act-card poll-item" :to="{path:'/polls/'+r.id,query:rep?{kind}:{} }">
      <div class="act-line"><b class="act-tag">{{ closed?'已结束':can(r)?(rep?'待表决':'待填写'):r.responded?'已提交':'仅查看' }}</b>
        <small>{{ r.question_count }} 道题 · 约 {{ Math.max(1,Math.ceil(r.question_count/3)) }} 分钟</small>
      </div>
      <h2>{{ r.title }}</h2>
      <div class="act-line"><small>{{ rep?'受邀业主代表':r.survey_scope==='OWNERS_ONLY'?'产权业主':'产权业主和同住人' }}</small>
        <small v-if="can(r)">{{ remainingText(r.deadline,now) }}</small>
      </div>
      <div class="act-line"><small>{{ formatDateTime(r.deadline) }} {{ closed?'结束':'截止' }}</small>
        <strong>{{ closed?'查看结果':can(r)?(rep?'去表决':'去填写'):'查看详情' }} ›</strong>
      </div>
    </router-link>
    <button v-if="error" class="act-link" @click="load(!!rows.length)">{{ error }} · 重试</button>
    <p v-else-if="loading" role="status">正在加载…</p>
    <div v-else-if="!rows.length" class="act-end">
      {{ mine?'暂无符合条件的记录':closed?'暂无已结束的记录':rep?'暂无进行中的代表表决':'暂无进行中的意见收集' }}
      <button v-if="mine" class="act-link" @click="select(rep,closed,false)">清除筛选</button>
      <button v-else-if="!closed" class="act-link" @click="select(rep,true)">查看历史</button>
    </div>
    <button v-else-if="rows.length<total" class="act-link" @click="load(true)">加载更多</button>
    <small v-else class="act-end">已显示全部 · 共 {{ total }} 项</small>
  </div>
</template>
<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useThemeStore } from '@/theme/store'
import { pollApi } from '@/shared/api'
import { formatDateTime } from '@/shared/format'
import BusinessArt from './BusinessArt.vue'
import { useActivityList, remainingText } from './useActivityList'
import './mobileActivity.css'

defineEmits(['create'])
const route = useRoute(), router = useRouter(), auth = useAuthStore(), theme = useThemeStore()
const images = import.meta.glob('../../../../miniprogram/static/me/*.jpg', { eager:true, query:'?no-inline', import:'default' })
const rep = computed(() => route.query.kind==='REP_VOTE')
const kind = computed(() => rep.value?'REP_VOTE':'SURVEY')
const closed = computed(() => route.query.status==='CLOSED')
const mine = computed(() => route.query.responded==='1')
const params = computed(() => ({mobile:1,kind:kind.value,status:closed.value?'CLOSED':'OPEN',...(mine.value?{responded:1}:{})}))
const { rows, meta, total, loading, error, now, load } = useActivityList(params,pollApi.list)
const can = r => !closed.value && r.can_respond && !(Date.parse(r.deadline)<=now.value)
function select(isRep,ended=false,participated=false) {
  router.replace({query:{kind:isRep?'REP_VOTE':undefined,status:ended?'CLOSED':undefined,responded:participated?'1':undefined}})
}
defineExpose({ refresh() { if (closed.value || mine.value) select(rep.value); else load() } })
</script>
<style scoped>
.poll-hero { position:relative; isolation:isolate; display:grid; overflow:hidden; padding:16px 12% 16px 25%; background:var(--surface); border-radius:var(--panel-radius); box-shadow:var(--panel-shadow) }
.scene { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; mask-image:linear-gradient(90deg,transparent 52%,black); z-index:-1 }
.poll-hero .business-art { position:absolute; left:2%; width:21%; height:100%; object-fit:contain }
.poll-hero strong { font-size:clamp(17px,5vw,24px); margin:4px 0 }
.mine { display:flex; align-items:center; gap:5px; font-size:13px; color:var(--muted); min-height:32px }
.mine input { accent-color:var(--accent); width:17px; height:17px }
</style>
