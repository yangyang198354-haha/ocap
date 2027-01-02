<template>
  <view class="home-weather" :class="{ 'weather-banner': nickname }">
    <view class="home-weather-capsule" role="group" aria-label="日期、农历与天气">
      <view v-if="nickname" class="welcome-avatar"><slot name="avatar" /></view>
      <view class="home-calendar">
        <view class="home-calendar-main">
          <view v-if="nickname" class="calendar-icon" aria-hidden="true" />
          <text class="home-calendar-date" aria-current="date">{{ calendar.solar }}</text>
          <text class="home-calendar-weekday">{{ calendar.weekday }}</text>
        </view>
        <view v-if="calendar.lunar" class="home-calendar-lunar">{{ calendar.lunar }}</view>
      </view>
      <view v-if="nickname" class="home-greeting">{{ greeting }}，<text class="welcome-name">{{ nickname }}</text></view>
      <view class="home-weather-summary" role="status" :aria-label="locationLabel">
        <view v-if="weather" class="home-weather-reading">
          <view v-if="weather.icon === '☀'" class="home-weather-icon home-weather-sun" aria-hidden="true">
            <view class="sun-center" />
            <view class="sun-ray sun-ray-vertical" />
            <view class="sun-ray sun-ray-horizontal" />
            <view class="sun-ray sun-ray-forward" />
            <view class="sun-ray sun-ray-back" />
          </view>
          <text v-else class="home-weather-icon" aria-hidden="true">{{ weather.icon }}</text>
          <text class="home-weather-temperature">{{ weather.temperature }}<text class="home-weather-unit">°C</text></text>
          <view class="home-weather-description">
            <text>{{ weather.condition }}</text>
            <text class="home-weather-location">{{ locationLabel }}</text>
          </view>
        </view>
        <text v-else>{{ loading ? '正在获取天气' : '天气暂不可用' }}</text>
      </view>
      <view class="weather-identity"><slot /></view>
    </view>
    <view class="home-weather-panel">
      <view class="home-weather-details">
        <view class="home-weather-toggle" role="button" :aria-expanded="expanded" @click="expanded = !expanded">
          <text aria-hidden="true">{{ expanded ? '▾' : '▸' }} </text><text>定位与数据来源</text>
        </view>
        <template v-if="expanded">
          <view class="home-weather-actions">
            <button class="home-weather-locate" type="button" :disabled="locating" @click="useCurrentLocation">
              {{ locating ? '正在获取当前位置' : '使用当前位置' }}
            </button>
            <text class="home-weather-source" role="button" aria-label="复制天气数据 Open-Meteo 链接" @click="copySource">天气数据 Open-Meteo</text>
          </view>
          <text class="home-weather-note">允许后将向天气服务发送近似位置</text>
        </template>
      </view>
      <text v-if="locationIssue" class="home-weather-note" role="status">{{ locationIssue }}{{ defaultWeather ? '，已切回成华区' : '' }}</text>
    </view>
  </view>
</template>

<script setup>
import { copyText, failureKind, showFailure } from '@/utils/permissions'
import { computed, onMounted, onUnmounted, ref } from 'vue'
import {
  CURRENT_FIELDS, DEFAULT_COORDS, WEATHER_ENDPOINT, WEATHER_SOURCE_URL, WEATHER_TIMEOUT_MS,
  approximateWeatherLocation, readCurrentWeather, welcomeDate
} from '../../shared/home-weather.mjs'

defineProps({ nickname: String })
const emit = defineEmits(['tick'])
const now = ref(new Date())
const greeting = computed(() => {
  const hour = now.value.getHours()
  if (hour < 5 || hour >= 18) return '晚上好'
  if (hour < 11) return '早上好'
  return hour < 14 ? '中午好' : '下午好'
})
const calendar = computed(() => welcomeDate(now.value))
const defaultWeather = ref(null)
const localWeather = ref(null)
const weather = computed(() => localWeather.value || defaultWeather.value)
const locationLabel = computed(() => localWeather.value ? '当前位置' : '成都市成华区')
const loading = ref(true)
const locating = ref(false)
const locationIssue = ref('')
const expanded = ref(false)
const requests = new Set()
let active = true
let dateTimer
let cancelLocation = null

function fetchCurrentWeather(coords) {
  return new Promise((resolve, reject) => {
    let completed = false
    let task
    task = uni.request({
      url: WEATHER_ENDPOINT,
      data: { ...coords, current: CURRENT_FIELDS },
      timeout: WEATHER_TIMEOUT_MS,
      success(response) {
        try {
          if (response.statusCode < 200 || response.statusCode >= 300) throw new Error('Weather request failed')
          resolve(readCurrentWeather(response.data?.current))
        } catch (error) {
          reject(error)
        }
      },
      fail: reject,
      complete() {
        completed = true
        // Some uni adapters can complete synchronously.
        if (task) requests.delete(task)
      }
    })
    if (!completed && task?.abort) requests.add(task)
  })
}

// 首次使用时先等待微信隐私弹窗。系统定位授权也可能在 getFuzzyLocation 内弹出。
async function getApproximatePosition() {
  const platform = typeof wx !== 'undefined' ? wx : uni
  if (typeof platform.getFuzzyLocation !== 'function') throw new Error('Location unavailable')
  if (typeof platform.requirePrivacyAuthorize === 'function') {
    await new Promise((success, fail) => platform.requirePrivacyAuthorize({ success, fail }))
    if (!active) return
  }
  let authorized = false
  if (typeof platform.getSetting === 'function') {
    const setting = await new Promise((success, fail) => platform.getSetting({ success, fail })).catch(() => null)
    if (!active) return
    authorized = setting?.authSetting?.['scope.userFuzzyLocation'] === true
  }
  return new Promise((resolve, reject) => {
    let pending = true
    const done = (callback, value) => {
      if (!pending) return
      pending = false
      clearTimeout(timer)
      cancelLocation = null
      callback(value)
    }
    const fail = error => done(reject, error)
    const timer = setTimeout(() => fail(new Error('Location timed out')), authorized ? 10000 : 60000)
    cancelLocation = () => fail(new Error('Location cancelled'))
    try {
      platform.getFuzzyLocation({ type: 'wgs84', success: value => done(resolve, value), fail })
    } catch (error) { fail(error) }
  })
}

async function useCurrentLocation() {
  if (locating.value) return
  locating.value = true
  locationIssue.value = ''
  let requestingWeather = false
  try {
    const coords = await getApproximatePosition()
    if (!active) return
    const position = approximateWeatherLocation(coords)
    requestingWeather = true
    const result = await fetchCurrentWeather(position)
    if (active) localWeather.value = result
  } catch (error) {
    if (!active || failureKind(error) === 'cancel') return
    localWeather.value = null
    const kind = failureKind(error)
    if (requestingWeather) locationIssue.value = '当地天气请求失败，请稍后重试'
    else if (kind === 'timeout') locationIssue.value = '定位超时，请重试'
    else if (['denied', 'undeclared', 'privacy'].includes(kind)) {
      locationIssue.value = kind === 'denied' ? '未授权使用位置' : '未取得位置隐私授权'
      showFailure(error, 'location', '无法获取位置')
    } else locationIssue.value = '当前位置不可用，请检查定位服务'
  } finally {
    if (active) locating.value = false
  }
}

function copySource() {
  copyText(WEATHER_SOURCE_URL)
}

onMounted(async () => {
  dateTimer = setInterval(() => {
    now.value = new Date()
    emit('tick', now.value.getTime())
  }, 30000)
  try {
    // 只复用默认社区天气，不存储用户定位。
    const key = 'ocap_weather_default_v1'
    let cached
    try { cached = uni.getStorageSync(key) } catch {}
    const age = Date.now() - cached?.at
    const fresh = cached?.value && age >= 0 && age < 900000
    const result = fresh ? cached.value : await fetchCurrentWeather(DEFAULT_COORDS)
    if (!fresh && result) {
      try { uni.setStorageSync(key, { at: Date.now(), value: result }) } catch {}
    }
    if (active) defaultWeather.value = result
  } catch {
    // The calendar is independent of the weather request.
  } finally {
    if (active) loading.value = false
  }
})

onUnmounted(() => {
  active = false
  clearInterval(dateTimer)
  cancelLocation?.()
  for (const request of requests) request.abort()
  requests.clear()
})
</script>

<style scoped src="../../shared/home-weather.css"></style>

<style scoped>
.home-weather-locate { min-height: 0; margin: 0; line-height: inherit; border-radius: 0; }
.home-weather-locate::after { border: 0; }
.home-weather-toggle { width: auto; display: inline-block; }
.home-weather-temperature { font-weight: 700; }
.home-weather-sun { position: relative; }
.sun-center { position: absolute; inset: 30%; border-radius: 50%; background: currentColor; }
.sun-ray { position: absolute; inset: 6% 47%; }
.sun-ray::before, .sun-ray::after { content: ''; position: absolute; left: 0; width: 100%; height: 15%; border-radius: 2px; background: currentColor; }
.sun-ray::before { top: 0; }
.sun-ray::after { bottom: 0; }
.sun-ray-horizontal { transform: rotate(90deg); }
.sun-ray-forward { transform: rotate(45deg); }
.sun-ray-back { transform: rotate(-45deg); }
.home-weather.weather-banner { width:100%; margin:0; color:var(--text); --weather-icon:var(--sun-color) }
.weather-banner .home-weather-capsule {
  display:grid; grid-template-columns:36px minmax(0,1fr); gap:1px 8px;
  width:61%;
  padding:0; border:0; border-radius:0; background:none; box-shadow:none; backdrop-filter:none;
}
.welcome-avatar { grid-column:1; grid-row:1/3; align-self:center }
.weather-banner .home-calendar { grid-column:2; grid-row:2; color:var(--muted) }
.weather-banner .home-calendar-main { gap:6px; line-height:1.45 }
.weather-banner .home-calendar-date,.weather-banner .home-calendar-weekday { font-size:12px; color:inherit; border:0; padding:0 }
.weather-banner .home-calendar-lunar { display:none }
.calendar-icon { width:14px; height:13px; border:1.5px solid currentColor; border-radius:3px; position:relative }
.calendar-icon::before { content:""; position:absolute; top:-3px; left:3px; right:3px; height:5px; border-left:1.5px solid; border-right:1.5px solid }
.calendar-icon::after { content:""; position:absolute; top:4px; left:0; right:0; border-top:1px solid }
.weather-banner .home-greeting {
  grid-column:2; grid-row:1; display:flex; align-items:center; font-size:18px; font-weight:750;
  line-height:1.4; margin:0; min-width:0; white-space:nowrap; color:var(--text);
}
.welcome-name { min-width:0; overflow:hidden; text-overflow:ellipsis; color:var(--accent) }
.weather-banner .home-weather-summary {
  grid-column:1/-1; grid-row:3; justify-self:start; margin-top:7px; max-width:100%;
  width:auto; padding:0; border:0; color:var(--muted); font-size:12px; line-height:22px;
}
.weather-banner .home-weather-reading { gap:6px; color:var(--text) }
.weather-banner .home-weather-icon { width:22px; height:22px; line-height:22px; font-size:20px }
.weather-banner .home-weather-temperature { font-size:16px; color:var(--accent-text) }
.weather-banner .home-weather-unit { font-size:13px }
.weather-banner .home-weather-description { font-size:13px }
.weather-banner .home-weather-location { display:inline-block; margin-left:6px; font-size:12px; color:var(--muted) }
.weather-banner .weather-identity { grid-column:1/-1; grid-row:4; justify-self:start; margin-top:5px; max-width:100% }
.weather-banner .home-weather-panel { text-align:left; font-size:11px; color:var(--muted); margin-top:3px }
.weather-banner .home-weather-actions { justify-content:flex-start; flex-wrap:wrap }
.weather-banner .home-weather-note { color:inherit }
@media (max-width:385px) {
  .weather-banner .calendar-icon { display:none }
  .weather-banner .home-calendar-main { gap:2px 5px }
}
@media (max-width:357px) {
  .weather-banner .home-weather-capsule { grid-template-columns:32px minmax(0,1fr); column-gap:5px }
  .weather-banner .home-calendar-date,.weather-banner .home-calendar-weekday { font-size:11px }
  .weather-banner .home-greeting { font-size:16px }
}
</style>
