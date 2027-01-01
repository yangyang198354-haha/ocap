<template>
  <div v-if="selected" class="personal-split">
    <aside class="personal-stack">
      <div class="community-line"><h2>已关联房屋</h2><span class="muted">共 {{ units.length }} 处</span></div>
      <button v-for="unit in units" :key="unit.unit_id" class="personal-panel property-choice"
              :aria-pressed="unit.unit_id===selected.unit_id" @click="picked=unit.unit_id">
        <span class="property-choice-title">
          <PersonalIcon :name="unit.unit_type_label==='车位' ? 'parking' : 'home'" />
          <strong>{{ unit.specific_part }}</strong>
        </span>
        <span class="community-line">
          <span>{{ unit.role_label }} · {{ unit.unit_type_label }} · {{ unit.area_display }}</span>
          <span v-if="unit.pending_application_count"><i class="personal-dot" /> {{ unit.pending_application_count }} 待确认</span>
          <span v-else-if="isOwner(unit) && unit.residents?.length">{{ unit.residents.length }} 位同住人</span>
          <span v-else>已关联 ›</span>
        </span>
      </button>
      <router-link class="personal-dashed" to="/units/appeal?tab=mine">查看房屋关联申请记录 ›</router-link>
      <small class="muted">汇总身份：{{ store.housing.summary.label }}　{{ store.housing.real_names?.join('、') }}</small>
    </aside>
    <div :key="selected.unit_id" class="personal-stack personal-enter">
      <section class="personal-panel property-overview">
        <PropertyScene :parking="selected.unit_type_label==='车位'">
          <small>我的专有部分 · {{ selected.unit_type_label }}</small>
          <h2>{{ selected.specific_part }}</h2>
          <span>✓ 已关联 · {{ selected.role_label }}</span>
        </PropertyScene>
        <div class="property-facts">
          <div>房屋类型<b>{{ selected.unit_type_label }}</b></div>
          <div>建筑面积<b>{{ selected.area_display }}</b></div>
          <div>关联日期<b>{{ selected.certified_at?.slice(0,10) || '未登记' }}</b></div>
        </div>
        <p v-if="selected.co_owners?.length" class="property-owners">共有产权人：{{ selected.co_owners.join('、') }}</p>
      </section>
      <template v-if="isOwner(selected)">
        <section v-if="pending.length || selected.pending_application_count" class="personal-panel">
          <div class="community-line"><h2>待我确认 · {{ pending.length || selected.pending_application_count }}</h2>
            <router-link to="/units/applications?tab=review">全部申请 ›</router-link>
          </div>
          <p v-if="failed" role="alert">申请加载失败 <el-button link @click="load">重试</el-button></p>
          <div v-for="item in pending" :key="item.id" class="community-line property-request">
            <div><b>{{ item.applicant?.nickname || item.applicant?.account_no }}</b>
              <p class="muted">{{ item.unit.specific_part }} · {{ formatDateTime(item.created_at) }}</p>
            </div>
            <ReviewActions :item="item" />
          </div>
        </section>
        <section class="personal-panel">
          <div class="community-line"><h2>同住人 · {{ selected.residents?.length || 0 }}</h2>
            <router-link to="/units/applications?tab=linked">同住管理 ›</router-link>
          </div>
          <InviteButton :unit-id="selected.unit_id" label="＋ 邀请同住人" />
          <p v-if="!selected.residents?.length" class="muted">暂无已关联同住人</p>
          <div v-for="r in selected.residents" :key="r.user_id" class="community-line property-member">
            <span class="personal-initial">{{ (r.real_name || r.nickname || '住').slice(0,1) }}</span>
            <div><router-link :to="'/users/'+r.user_id+'/profile'">{{ r.nickname || r.account_no }}</router-link>
              <small>实名：{{ r.real_name || '—' }} · {{ formatDateTime(r.joined_at) }} 加入</small>
            </div>
            <el-button link type="danger" @click="$emit('remove',selected,r)">移除</el-button>
          </div>
        </section>
      </template>
      <section v-else-if="selected.role==='RESIDENT'" class="personal-panel community-line">
        <span>你以同住人身份关联了此房屋</span>
        <el-button type="danger" plain @click="$emit('leave',selected)">退出</el-button>
      </section>
    </div>
  </div>
  <section v-else class="personal-panel personal-empty">
    <PropertyScene />
    <h2>还没有关联房屋</h2>
    <p class="muted">请选择你与房屋的关系，申请关联房屋。</p>
    <div class="row">
      <router-link to="/units/pick?guide=owner"><el-button type="primary">我是产权业主</el-button></router-link>
      <router-link to="/units/pick?guide=resident"><el-button>我是同住人</el-button></router-link>
    </div>
    <router-link to="/units/appeal?tab=mine">查看我的申请 ›</router-link>
  </section>
</template>
<script setup>
import PersonalIcon from '@/portal/parts/PersonalIcon.vue'
import InviteButton from '@/portal/InviteButton.vue'
import { useRoute } from 'vue-router'
import { computed, ref, onMounted } from 'vue'
import { useHousingStore } from '@/stores/housing'
import { formatDateTime } from '@/shared/format'
import PropertyScene from '../parts/PropertyScene.vue'
import ReviewActions from './ReviewActions.vue'

defineEmits(['remove','leave'])
const store = useHousingStore()
const units = computed(() => store.housing.units)
const isOwner = unit => ['HEAD','OWNER'].includes(unit.role)
const picked = ref(Number(useRoute().query.unit))
const selected = computed(() => units.value.find(u => u.unit_id === picked.value) || units.value[0])
const pending = computed(() => store.toReview.filter(a => a.unit?.unit_id === selected.value?.unit_id))
const failed = ref(false)
async function load() {
  failed.value = false
  try { await store.loadLists() } catch { failed.value = true }
}
onMounted(() => { if (store.ownsAnyUnit) load() })
</script>
