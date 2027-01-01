<template>
  <div class="page mobile-units">
    <section v-if="failed" class="card line" role="alert">加载失败，请重试 <el-button @click="load">重试</el-button></section>
    <div v-else-if="loading" class="card" role="status">正在加载…</div>
    <AssociationGuide v-else-if="view==='guide'" :key="route.query.guide" mobile />
    <section v-else-if="view==='proof' || view==='apply'" class="card">
      <p v-if="prefill">原申请房屋：{{ prefill.address }}。如需更换，请重新选择。</p>
      <component :is="view==='proof' ? UnitsAppeal : UnitsApplicationForm" :prefill="prefill" @submitted="showRecords" />
      <router-link class="line" :to="records">申请记录 <span>›</span></router-link>
    </section>
    <template v-else-if="view==='records'">
      <section v-if="units.length" class="card">
        <h2>当前有效关系</h2>
        <router-link v-for="u in units" :key="u.unit_id" class="line" :to="detail(u)">
          {{ u.specific_part }} <span>{{ u.role_label }} ›</span>
        </router-link>
      </section>
      <section class="card">
        <h2>房屋关联申请</h2><small>由平台管理员审核</small>
        <UnitsMyAppeals preloaded @resubmit="resubmit($event,true)" />
      </section>
      <section class="card">
        <h2>同住申请</h2><small>由产权业主确认</small>
        <UnitsApplicationRecords preloaded @resubmit="resubmit($event,false)" />
      </section>
    </template>
    <template v-else-if="view==='review'">
      <UnitsReview v-if="store.ownsAnyUnit" managed mobile />
      <section v-else class="card">暂无可审批的房屋</section>
      <router-link class="card line" to="/units/applications?tab=linked">同住管理 <span>›</span></router-link>
    </template>
    <template v-else-if="view==='list' || view==='auth'">
      <RegistryMatchPanel @resolved="confirmed=!!$event?.succeeded" />
      <section v-if="confirmed" class="card">
        <h2>房屋关联成功，欢迎加入赛博红枫</h2>
        <InviteButton label="邀请邻居或家人加入 ›" />
      </section>
      <template v-if="view==='list' && units.length">
        <div class="intro">已关联 {{ units.length }} 套房屋 · 汇总身份：{{ store.housing.summary?.label }}
          <div v-if="store.housing.real_names?.length">真实姓名：{{ store.housing.real_names.join('、') }}</div>
        </div>
        <router-link v-for="u in units" :key="u.unit_id" class="house" :to="detail(u)">
          <div class="sky">
            <img :src="art" alt="">
            <div class="line">我的房屋 <b>{{ u.role_label }}</b></div>
            <strong>{{ u.specific_part }}</strong>
          </div>
          <div class="line facts">{{ u.unit_type_label }} · {{ u.area_display }}
            <span>{{ owner(u) ? (u.residents?.length || 0)+' 位同住人' : '查看详情' }} ›</span>
          </div>
          <div v-if="owner(u) && u.pending_application_count" class="pending">{{ u.pending_application_count }} 条待处理申请</div>
        </router-link>
        <router-link class="card action" to="/units/pick?guide=1">＋ 关联其他房屋</router-link>
      </template>
      <template v-else>
        <section class="card">
          <h2>{{ units.length ? '已关联 '+units.length+' 套房屋' : '暂无已关联房屋' }}</h2>
          <small>请选择您与房屋的关系</small>
        </section>
        <router-link class="card line choice" to="/units/pick?guide=owner">
          <PersonalIcon name="home" /><div>我是业主<small>关联本人名下的房屋，或提交证明材料</small></div>›
        </router-link>
        <router-link class="card line choice" to="/units/pick?guide=resident">
          <PersonalIcon name="people" /><div>我是同住人<small>提交申请，由产权业主确认</small></div>›
        </router-link>
        <router-link class="card line" :to="records">申请记录 <span>›</span></router-link>
      </template>
    </template>
    <template v-else>
      <template v-if="view==='manage'">
        <router-link v-if="store.ownsAnyUnit" class="card line" to="/units/applications?tab=review">
          待处理申请 <span>{{ store.pendingReviewCount }} 条 ›</span>
        </router-link>
        <label v-if="units.length" class="card line picker">
          {{ current?.specific_part || '选择房屋' }} <span>{{ current?.role_label }} ▾</span>
          <select aria-label="切换房屋" :value="current?.unit_id" @change="switchUnit">
            <option v-for="u in units" :key="u.unit_id" :value="u.unit_id">{{ u.specific_part }} · {{ u.role_label }}</option>
          </select>
        </label>
        <section v-else class="card">暂无同住关系，您可以申请加入房屋。</section>
      </template>
      <section v-if="!current && route.query.unit" class="card">该房屋已不在您的关联列表中
        <router-link class="line" to="/units">返回我的房屋 ›</router-link>
      </section>
      <template v-if="current">
        <section v-if="view==='detail'" class="card">
          <h2>{{ current.specific_part }}</h2>
          <div class="line">房屋类型 <span>{{ current.unit_type_label }}</span></div>
          <div class="line">建筑面积 <span>{{ current.area_display }}</span></div>
          <div class="line">我的身份 <b>{{ current.role_label }}</b></div>
          <div v-if="owner(current)" class="line">共有产权人 <span>{{ current.co_owners?.join('、') || '无' }}</span></div>
        </section>
        <template v-if="owner(current)">
          <template v-if="view==='detail'">
            <InviteButton :unit-id="current.unit_id" label="＋ 邀请同住人" />
            <router-link class="card line" :to="{path:'/units/applications',query:{tab:'linked',unit:current.unit_id}}">
              同住管理 <span>{{ members.length }} 人 · {{ current.pending_application_count || 0 }} 条待处理 ›</span>
            </router-link>
          </template>
          <section v-else class="card" :key="current.unit_id">
            <h2>同住成员 · {{ members.length }}</h2>
            <small v-if="!members.length">暂无同住成员</small>
            <details v-for="r in members" :key="r.user_id" name="member">
              <summary>{{ r.nickname || r.account_no }}</summary>
              <router-link :to="'/users/'+r.user_id+'/profile'">实名：{{ r.real_name || '—' }} · {{ r.account_no }} ›</router-link>
              <small v-if="r.joined_at">加入时间 {{ formatDateTime(r.joined_at) }}</small>
              <el-button type="danger" plain :disabled="busy" @click="unlink(current,r)">移除同住人</el-button>
            </details>
          </section>
        </template>
        <section v-else-if="current.role==='RESIDENT'" class="card">
          <div class="line">我的同住关系 <b>已关联</b></div>
          <el-button type="danger" plain :disabled="busy" @click="unlink(current)">退出该房屋</el-button>
        </section>
      </template>
      <template v-if="view==='manage'">
        <router-link class="card line" :to="records">我的申请记录 <span>›</span></router-link>
        <router-link class="primary action" to="/units/pick?guide=resident">＋ {{ current ? '申请加入其他房屋' : '申请加入房屋' }}</router-link>
      </template>
    </template>
  </div>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useHousingStore } from '@/stores/housing'
import { useAuthStore } from '@/stores/auth'
import { useThemeStore } from '@/theme/store'
import { confirmDanger } from '@/shared/confirm'
import { unitApi } from '@/shared/api'
import { errorText, formatDateTime } from '@/shared/format'
import InviteButton from '../InviteButton.vue'
import PersonalIcon from '../parts/PersonalIcon.vue'
import RegistryMatchPanel from '../parts/RegistryMatchPanel.vue'
import AssociationGuide from './AssociationGuide.vue'
import UnitsAppeal from './UnitsAppeal.vue'
import UnitsReview from './UnitsReview.vue'
import UnitsMyAppeals from './UnitsMyAppeals.vue'
import UnitsApplicationRecords from './UnitsApplicationRecords.vue'
import UnitsApplicationForm from './UnitsApplicationForm.vue'

const props = defineProps({ section:String })
const route = useRoute()
const router = useRouter()
const store = useHousingStore()
const auth = useAuthStore()
const theme = useThemeStore()
const images = import.meta.glob('../../../../miniprogram/static/me/*.jpg', { eager:true, query:'?no-inline', import:'default' })
const art = computed(() => images['../../../../miniprogram/static/me/'+theme.current+'.jpg'])
const units = computed(() => store.housing.units)
const current = computed(() => route.query.unit ? units.value.find(u => String(u.unit_id)===route.query.unit) : units.value[0])
const members = computed(() => current.value?.residents || [])
const owner = u => ['OWNER','HEAD'].includes(u.role)
const detail = u => ({ path:'/units', query:{ unit:u.unit_id } })
const records = '/units/applications?tab=records'
const loading = ref(false)
const failed = ref(false)
const confirmed = ref(false)
const busy = ref(false)
const view = computed(() => {
  const { tab, guide, unit } = route.query
  if (props.section==='pick') return ['owner','resident'].includes(guide) ? 'guide' : 'auth'
  if (props.section==='appeal') return tab==='mine' ? 'records' : 'proof'
  if (tab==='review' || route.hash==='#review') return 'review'
  if (props.section==='applications') {
    if (tab==='records') return 'records'
    if (tab==='form') return 'apply'
    return 'manage'
  }
  return unit ? 'detail' : 'list'
})
const prefill = computed(() => {
  const proof = view.value==='proof'
  const row = (proof ? store.myAppeals : store.myApplications)
    .find(record => record.status==='WITHDRAWN' && String(record.id)===route.query.retry)
  if (!row) return null
  return { nonce:row.id, address:row.unit?.specific_part, unitId:row.unit?.unit_id, ...(proof
    ? { ownerName:row.owner_name, previousAppealId:row.id }
    : { applicantName:row.applicant_name, previousApplicationId:row.id }) }
})
function resubmit(row,proof) {
  router.push({ path:proof ? '/units/appeal' : '/units/applications', query:{ tab:proof?'appeal':'form', retry:row.id } })
}
function showRecords() { router.replace(records) }
function switchUnit(event) {
  router.replace({ query:{ tab:'linked', unit:event.target.value } })
}
let version = 0
async function load() {
  const request = ++version
  loading.value = true
  failed.value = false
  try {
    if (view.value==='records' || route.query.retry) {
      const [, appeals, applications] = await Promise.all([store.loadHousing(), unitApi.myAppeals(), unitApi.myResidentApplications()])
      if (request!==version) return
      store.myAppeals = appeals?.results || appeals || []
      store.myApplications = applications?.results || applications || []
    } else if (!['guide','proof','apply'].includes(view.value)) await store.loadHousing()
    if (request!==version) return
    if (['proof','apply'].includes(view.value) && route.query.retry && !prefill.value) return showRecords()
    if (view.value==='manage' && !route.query.tab && !route.query.unit && !units.value.length) {
      return router.replace('/units/pick?guide=resident')
    }
    if (view.value==='manage' && !route.query.tab && !route.query.unit && store.ownsAnyUnit && store.housing.pending_review_count) {
      router.replace({ query:{ tab:'review' } })
    }
  } catch {
    if (request===version) failed.value = true
  } finally {
    if (request===version) loading.value = false
  }
}
watch(() => route.fullPath, () => { if (route.path.startsWith('/units') || route.path==='/me/identity') load() }, { immediate:true })
async function unlink(unit,member) {
  if (busy.value) return
  const name = member ? member.nickname || member.account_no : unit.specific_part
  if (!(await confirmDanger(member?'removeResident':'leaveUnit',{ name }))) return
  busy.value = true
  try {
    if (member) await unitApi.removeResident(unit.unit_id,member.user_id)
    else await unitApi.leaveUnit(unit.unit_id)
    ElMessage.success(member?'已移除同住人':'已退出该房屋')
    if (!member) {
      await auth.fetchMe().catch(() => ElMessage.warning('请刷新查看最新身份'))
      await router.replace('/units')
    } else await load()
  } catch (e) { ElMessage.error(errorText(e)) }
  finally { busy.value = false }
}
</script>

<style scoped>
.mobile-units { display:flex; flex-direction:column; gap:12px; overflow-wrap:anywhere; line-height:1.55 }
.mobile-units .card,.house { margin:0; border:1px solid var(--panel-edge); background:var(--panel-bg); border-radius:var(--panel-radius); box-shadow:var(--panel-shadow); color:var(--text); padding:16px }
.mobile-units a { text-decoration:none }
.mobile-units h2,.sky strong { font-size:18px; margin:0; font-weight:700 }
.intro,small { display:block; font-size:14px; color:var(--muted); line-height:1.75 }
.line { display:flex; align-items:center; justify-content:space-between; gap:12px; min-height:44px; box-sizing:border-box }
.line span { text-align:right; color:var(--accent-text) }
.line b { font-size:13px; padding:3px 8px; border-radius:var(--radius-btn); background:var(--surface); color:var(--accent-text) }
.choice div { flex:1; font-weight:600 }
.choice small { font-weight:400; margin-top:4px }
.choice .personal-icon { width:42px; height:42px }
.mobile-units .house { overflow:hidden; padding:0 }
.sky { position:relative; isolation:isolate; min-height:100px; padding:8px 16px 16px }
.sky img { position:absolute; inset:0; width:100%; height:100%; z-index:-1 }
.sky strong { display:block; margin-top:10px; max-width:80%; text-shadow:0 0 5px var(--surface) }
.facts { padding:12px 16px; font-size:14px }
.pending { padding:0 16px 12px; font-size:13px; color:var(--accent-text) }
.mobile-units .action,.mobile-units > :deep(.invite-trigger) { text-align:center; font-weight:600; padding:13px; color:var(--accent-text) }
.mobile-units .primary,.mobile-units > :deep(.invite-trigger) { background:var(--accent); color:var(--on-accent); border-radius:var(--radius-btn) }
.picker { position:relative }
.picker span { flex-shrink:0 }
.picker select { position:absolute; inset:0; width:100%; height:100%; opacity:0 }
.picker:focus-within { outline:2px solid var(--accent) }
summary { line-height:44px; cursor:pointer }
details,.card .line + .line { border-top:1px solid var(--line) }
details small { margin-bottom:10px }
.card > .el-button,.card details .el-button { width:100%; min-height:44px }
.mobile-units :deep(.personal-stack) { gap:12px }
.mobile-units :deep(.personal-panel) { padding:16px; min-width:0 }
.mobile-units :deep(.row) { flex-wrap:wrap }
.mobile-units :deep(.row > *) { max-width:100%; min-width:0 }
</style>