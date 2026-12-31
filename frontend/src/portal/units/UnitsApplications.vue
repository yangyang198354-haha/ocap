<!-- MOD-171 / IFC-392c：同住申请中心宿主；双 Tab 承载“发起申请”与“申请记录” -->
<template>
  <div>
    <PageHead :title="managed ? '同住管理' : PORTAL_USER_TITLES.residents">
      <router-link v-if="managed" to="/units/pick?guide=resident"><el-button type="primary">申请成为同住人</el-button></router-link>
    </PageHead>
    <template v-if="managed">
      <div class="community-tabs">
        <button v-for="section in sections" :key="section.key" :aria-pressed="tab===section.key" @click="tab=section.key">{{ section.label }}</button>
      </div>
      <section v-if="tab==='linked'" class="personal-stack personal-enter">
        <div v-if="store.housingError" class="card">房屋加载失败 <el-button @click="refresh">重试</el-button></div>
        <p v-else-if="!store.housing.units.length" class="personal-panel">暂无已关联房屋</p>
        <article v-for="unit in store.housing.units" v-else :key="unit.unit_id" class="personal-panel">
          <div class="community-line"><h2>{{ unit.specific_part }}</h2>
            <router-link :to="{path:'/units',query:{unit:unit.unit_id}}">房屋详情 ›</router-link>
          </div>
          <p class="muted">{{ unit.role_label }}</p>
          <template v-if="['OWNER','HEAD'].includes(unit.role)">
            <p v-if="!unit.residents.length">暂无已关联同住人</p>
            <div v-for="r in unit.residents" :key="r.user_id" class="community-line property-member">
              <span class="personal-initial">{{ (r.real_name || r.nickname || '住').slice(0,1) }}</span>
              <div><router-link :to="'/users/'+r.user_id+'/profile'">{{ r.nickname || r.account_no }}</router-link>
                <small>实名：{{ r.real_name || '—' }} · {{ formatDateTime(r.joined_at) }} 加入</small>
              </div>
              <el-button type="danger" link @click="remove(unit,r)">解除关联</el-button>
            </div>
          </template>
        </article>
      </section>
      <UnitsReview v-else-if="tab==='review' && store.ownsAnyUnit" managed />
      <section v-else-if="tab==='records'" class="personal-panel personal-enter">
        <UnitsApplicationRecords @resubmit="onResubmit" />
        <router-link to="/units/appeal?tab=mine">查看业主身份核验申请 ›</router-link>
      </section>
      <section v-else-if="tab==='form'" class="personal-panel"><UnitsApplicationForm :prefill="prefill" @submitted="onSubmitted" /></section>
    </template>
    <div v-else class="card">
    <el-tabs v-model="tab">
      <el-tab-pane label="发起申请" name="form">
        <UnitsApplicationForm :prefill="prefill" @submitted="onSubmitted" />
      </el-tab-pane>
      <el-tab-pane label="申请记录" name="records">
        <UnitsApplicationRecords @resubmit="onResubmit" />
      </el-tab-pane>
    </el-tabs>
    </div>
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import { PORTAL_USER_TITLES } from '@/layout/menus'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useIsWide } from '@/layout/useBreakpoint'
import { useHousingStore } from '@/stores/housing'
import { confirmDanger } from '@/shared/confirm'
import { unitApi } from '@/shared/api'
import { errorText, formatDateTime } from '@/shared/format'
import { ElMessage } from 'element-plus'
import UnitsReview from './UnitsReview.vue'
import UnitsApplicationForm from './UnitsApplicationForm.vue'
import UnitsApplicationRecords from './UnitsApplicationRecords.vue'

const props = defineProps({ initialTab: { type: String, default: 'form' } })
const store = useHousingStore()
const wide = useIsWide('(min-width: 1100px)')
const managed = computed(() => wide.value || ['linked','review'].includes(props.initialTab))
const startTab = computed(() => managed.value && props.initialTab==='form' ? 'linked' : props.initialTab)
const tab = ref(startTab.value)
const sections = computed(() => [
  {key:'linked', label:'已关联'},
  ...(store.ownsAnyUnit ? [{key:'review',label:'待我确认 · '+store.pendingReviewCount}] : []),
  {key:'records',label:'我的申请'}
])
async function refresh() {
  try {
    await store.loadHousing()
    if (!store.ownsAnyUnit && tab.value==='review') tab.value='linked'
  } catch (e) {
    tab.value='linked'
    ElMessage.error(errorText(e))
  }
}
async function remove(unit,r) {
  if (!(await confirmDanger('removeResident', { name: r.nickname || r.account_no }))) return
  try {
    await unitApi.removeResident(unit.unit_id,r.user_id)
    await refresh()
    ElMessage.success('已解除关联')
  } catch(e) { ElMessage.error(errorText(e)) }
}
onMounted(() => { if (managed.value) refresh() })
watch(startTab, value => {
  tab.value = value
  if (managed.value) refresh()
})
const prefill = reactive({ unitId: null, applicantName: '', previousApplicationId: null, nonce: 0 })

function onSubmitted() {
  tab.value = 'records'
}

function onResubmit(row) {
  prefill.unitId = row.unit?.unit_id || null
  prefill.applicantName = row.applicant_name || ''
  prefill.previousApplicationId = row.id
  prefill.nonce += 1
  tab.value = 'form'
}
</script>
