<template>
  <view class="res-part" @click.stop>
    <view class="wb-pair">
      <button class="res-toggle" :aria-expanded="expanded" @click="toggle">
        已参与 {{ count }} / {{ expected ?? '—' }}
        <view v-if="!expanded" class="res-pile">
          <view v-for="(p,i) in preview" :key="i" class="res-mini"><Portrait :person="p" /></view>
        </view>
        <text class="res-carrot" :class="{up:expanded}" />
      </button>
      <text v-if="detail && row.rule?.required" class="wb-note">通过需 {{ row.rule.required }} 票同意</text>
      <text v-else-if="expected" class="res-percent">{{ percent }}%</text>
    </view>
    <view v-if="!detail && expected" class="res-track"><view class="res-progress" :style="{width: Math.min(100,percent)+'%'}" /></view>
    <view v-if="expanded" class="res-roster">
      <view v-if="loading" class="wb-note">正在加载参与人…</view>
      <button v-else-if="error" class="wb-button small" @click="load">加载失败，点击重试</button>
      <view v-else-if="!people.length" class="wb-note">本轮暂无人参与</view>
      <template v-else>
        <view class="wb-pair"><text>表决参与人</text><text class="wb-note">点击头像查看名片</text></view>
        <view class="wb-note">仅显示本人允许公开的实名，不展示个人表决选项。</view>
        <view class="res-people">
          <button v-for="p in people" :key="p.user_id" class="res-person" :aria-label="'查看'+p.display_name+'的名片'" @click="open(p)">
            <view class="res-face"><Portrait :person="p" /></view>
            <text class="res-name">{{ p.real_name || p.display_name }}</text>
            <text v-if="p.real_name && p.real_name!==p.display_name" class="res-name wb-note">{{ p.display_name }}</text>
            <text class="res-time">{{ formatDateTime(p.voted_at).slice(5,10) }}</text>
            <text class="res-time">{{ formatDateTime(p.voted_at).slice(11) }}</text>
          </button>
        </view>
      </template>
    </view>
    <view v-if="selected" class="res-veil" @click="close" @touchmove.stop>
      <view class="res-sheet" role="dialog" aria-label="个人名片" @click.stop>
        <view class="wb-pair"><text class="wb-title">个人名片</text><button class="res-x" aria-label="关闭名片" @click="close">×</button></view>
        <view v-if="profileError" class="wb-empty">{{ profileError }}<view class="wb-link" @click="open(selected)">重试</view></view>
        <view v-else-if="!profile" class="wb-empty">正在加载名片…</view>
        <view v-else class="res-business">
          <image class="res-sky" :src="'/static/profile/'+theme.current+'.png'" mode="aspectFill" />
          <view class="res-business-inner">
            <view class="res-big"><Portrait :person="profile" /></view>
            <view class="res-nick">{{ publicName || profile.nickname || selected.display_name }}</view>
            <view v-if="publicName && profile.nickname" class="wb-note">{{ profile.nickname }}</view>
            <text class="res-badge">{{ profile.identity?.label || '游客' }}</text>
            <view v-if="profile.signature" class="res-bio">{{ profile.signature }}</view>
            <view class="wb-note">{{ formatDateTime(selected.voted_at) }} 参与</view>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { api } from '@/utils/api'
import { useThemeStore } from '@/store/theme'
import { formatDateTime } from '@/utils/labels'
import Portrait from './Portrait.vue'

const props = defineProps({ row: { type: Object, required: true }, detail: Boolean, poll: Boolean })
const theme = useThemeStore()
const expanded = ref(false), people = ref([]), loading = ref(false), error = ref(false)
const selected = ref(null), profile = ref(null), profileError = ref('')
const publicName = computed(() => profile.value?.real_name === selected.value?.real_name ? profile.value?.real_name : null)
const count = computed(() => props.row.participation?.voted || 0)
const expected = computed(() => props.row.participation?.expected)
const percent = computed(() => expected.value ? Math.round(100 * count.value / expected.value) : 0)
const preview = computed(() => (people.value.length ? people.value : props.row.participant_preview || []).slice(0, 3))
let version = 0, request = 0
function toggle() {
  expanded.value = !expanded.value
  if (expanded.value && !people.value.length && !loading.value) load()
}
async function load() {
  const current = ++version
  loading.value = true
  error.value = false
  try {
    const data = await (props.poll ? api.pollParticipants(props.row.id) : api.resolutionParticipants(props.row.id))
    if (current === version) people.value = data.results || data
  } catch {
    if (current === version) error.value = true
  } finally {
    if (current === version) loading.value = false
  }
}
function close() {
  request++
  selected.value = profile.value = null
}
async function open(person) {
  if (!person.user_id) return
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
  version++
  people.value = []
  error.value = loading.value = false
  if (old && (old[0] !== id || old[1] !== rev)) { close(); expanded.value = false }
  if (count.value && (expanded.value || (props.detail && !props.poll))) load()
}, { immediate: true })
</script>
