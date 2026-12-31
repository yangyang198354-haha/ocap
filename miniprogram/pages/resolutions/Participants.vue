<template>
  <view class="res-part" @click.stop>
    <view class="wb-pair">
      <button class="res-toggle" :aria-expanded="expanded" @click="toggle">
        <text v-if="poll && !row.participation">{{ roster.count == null ? '查看参与情况' : '已参与 ' + roster.count + ' 人' }}</text>
        <text v-else>已参与 {{ count }} / {{ expected ?? '—' }}</text>
        <view v-if="!expanded" class="res-pile">
          <view v-for="(p,i) in preview" :key="i" class="res-mini"><Portrait :person="p" /></view>
        </view>
        <view class="roster-chevron" :class="{up:expanded}" aria-hidden="true" />
      </button>
      <text v-if="detail && row.rule?.required" class="wb-note">通过需 {{ row.rule.required }} 票同意</text>
      <text v-else-if="expected" class="res-percent">{{ percent }}%</text>
    </view>
    <view v-if="!detail && expected" class="res-track"><view class="res-progress" :style="{width: Math.min(100,percent)+'%'}" /></view>
    <view v-if="expanded" class="res-roster">
      <view v-if="roster.rows.length" class="res-people">
        <button v-for="p in roster.rows" :key="p.user_id" class="res-person" :aria-label="'查看'+p.display_name+(row.kind==='SURVEY'?'的个人主页':'的名片')" @click="open(p)">
          <view class="res-face"><Portrait :person="p" /></view>
        </button>
      </view>
      <view v-else-if="roster.count===0" class="wb-note">本轮暂无人参与</view>
      <RosterMore :roster="roster" @more="load" />
    </view>
    <view v-if="selected" class="res-veil" @click="close" @touchmove.stop>
      <view class="res-sheet" role="dialog" aria-label="个人名片" @click.stop>
        <view class="wb-pair"><text class="wb-title">个人名片</text><button class="res-x" aria-label="关闭名片" @click="close">×</button></view>
        <view v-if="profileError" class="wb-empty">{{ profileError }}<view class="wb-link" @click="open(selected)">重试</view></view>
        <view v-else-if="!profile" class="wb-empty">正在加载名片…</view>
        <view v-else class="res-business">
          <view class="res-landscape" aria-hidden="true">
            <image class="res-sky" :src="'/static/profile/'+theme.current+'.jpg'" mode="widthFix" />
          </view>
          <view class="res-business-inner">
            <view class="res-big"><Portrait :person="profile" /></view>
            <view class="res-nick">{{ publicName || profile.nickname || selected.display_name }}</view>
            <view v-if="publicName && profile.nickname" class="wb-note">{{ profile.nickname }}</view>
            <text class="res-badge">{{ profile.identity?.label || '游客' }}</text>
            <view v-if="profile.signature" class="res-bio">{{ profile.signature }}</view>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { api } from '@/utils/api'
import { useThemeStore } from '@/store/theme'
import RosterMore from '@/components/RosterMore.vue'
import { createRoster, newRoster } from '../../../shared/participant-roster.mjs'
import Portrait from './Portrait.vue'

const props = defineProps({ row: { type: Object, required: true }, detail: Boolean, poll: Boolean })
const theme = useThemeStore()
const expanded = ref(false)
const roster = reactive(newRoster())
const { load, reset } = createRoster(roster, params => props.poll
  ? api.pollParticipants(props.row.id, params)
  : api.resolutionParticipants(props.row.id, params))
const selected = ref(null), profile = ref(null), profileError = ref('')
const publicName = computed(() => profile.value?.real_name === selected.value?.real_name ? profile.value?.real_name : null)
const count = computed(() => props.row.participation?.voted || 0)
const expected = computed(() => props.row.participation?.expected)
const percent = computed(() => expected.value ? Math.round(100 * count.value / expected.value) : 0)
const preview = computed(() => (roster.rows.length ? roster.rows : props.row.participant_preview || []).slice(0, 3))
let request = 0
function toggle() {
  expanded.value = !expanded.value
  if (expanded.value && props.poll && props.row.status === 'OPEN') reset()
  if (expanded.value && roster.count === null) load()
}
function close() {
  request++
  selected.value = profile.value = null
}
async function open(person) {
  if (!person.user_id) return
  if (props.row.kind === 'SURVEY') {
    uni.navigateTo({ url: '/pages/account/user?id=' + person.user_id })
    return
  }
  const current = ++request
  selected.value = person
  profile.value = null
  profileError.value = ''
  try {
    const data = await api.userProfile(person.user_id)
    if (current === request) profile.value = data
  } catch {
    if (current === request) profileError.value = '名片暂时无法查看'
  }
}
watch(() => [props.row.id, props.row.revision, count.value], ([id,rev], old) => {
  reset()
  if (old && (old[0] !== id || old[1] !== rev)) { close(); expanded.value = false }
  if (count.value && (expanded.value || (props.detail && !props.poll))) load()
}, { immediate: true })
</script>
