<!-- MOD-233：欢迎卡的日历及当前位置天气 -->
<template>
  <div class="home-weather">
    <div class="home-weather-capsule" role="group" aria-label="日期、农历与天气">
      <div class="home-calendar">
        <div class="home-calendar-main">
          <time class="home-calendar-date" :datetime="calendar.key" aria-current="date">{{ calendar.solar }}</time>
          <span class="home-calendar-weekday">{{ calendar.weekday }}</span>
        </div>
        <div v-if="calendar.lunar" class="home-calendar-lunar">{{ calendar.lunar }}</div>
      </div>
      <div class="home-weather-summary" role="status">
        <span class="sr-only">{{ localWeather ? '当前位置' : '成都市成华区' }}</span>
        <div v-if="weather" class="home-weather-reading">
          <svg v-if="weather.icon === '☀'" class="home-weather-icon" viewBox="0 0 40 40" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true">
            <circle cx="20" cy="20" r="8" fill="currentColor" stroke="none" />
            <path d="M20 3v4m0 26v4M3 20h4m26 0h4M8 8l3 3m18 18 3 3M8 32l3-3M29 11l3-3" />
          </svg>
          <span v-else class="home-weather-icon" aria-hidden="true">{{ weather.icon }}</span>
          <strong>{{ weather.temperature }}<span>°C</span></strong>
          <div class="home-weather-description"><span>{{ weather.condition }}</span><small>{{ localWeather ? '当前位置' : '成都市成华区' }}</small></div>
        </div>
        <span v-else>{{ loading ? '正在获取天气' : '天气暂不可用' }}</span>
      </div>
    </div>
    <div class="home-weather-panel">
      <details class="home-weather-details">
        <summary>定位与数据来源</summary>
        <div class="home-weather-actions">
          <button type="button" :disabled="locating" aria-describedby="home-weather-location-help" @click="useCurrentLocation">
            {{ locating ? '正在获取当前位置' : '使用当前位置' }}
          </button>
          <a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">天气数据 Open-Meteo</a>
        </div>
        <small id="home-weather-location-help">允许后将向天气服务发送近似位置</small>
      </details>
      <small v-if="locationFailed" role="status">当前位置天气不可用，已切回成华区</small>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'

import {
  CURRENT_FIELDS, DEFAULT_COORDS, WEATHER_ENDPOINT, WEATHER_TIMEOUT_MS,
  welcomeDate, readCurrentWeather
} from '../../../shared/home-weather.mjs'

const now = ref(new Date())
const calendar = computed(() => welcomeDate(now.value))
let dateTimer

const defaultWeather = ref(null)
const localWeather = ref(null)
const weather = computed(() => localWeather.value || defaultWeather.value)
const loading = ref(true)
const locating = ref(false)
const locationFailed = ref(false)
const requests = new Set()
let mounted = true

function validateCoords({ latitude, longitude }) {
  if (!Number.isFinite(latitude) || Math.abs(latitude) > 90
      || !Number.isFinite(longitude) || Math.abs(longitude) > 180) {
    throw new Error('Invalid location')
  }
}

async function fetchCurrentWeather({ latitude, longitude }) {
  validateCoords({ latitude, longitude })
  const url = new URL(WEATHER_ENDPOINT)
  url.search = new URLSearchParams({ latitude, longitude, current: CURRENT_FIELDS })
  const controller = new AbortController()
  requests.add(controller)
  const timeout = setTimeout(() => controller.abort(), WEATHER_TIMEOUT_MS)
  try {
    const response = await fetch(url, {
      signal: controller.signal, credentials: 'omit', referrerPolicy: 'no-referrer'
    })
    if (!response.ok) throw new Error('Weather request failed')
    const { current } = await response.json()
    return readCurrentWeather(current)
  } finally {
    clearTimeout(timeout)
    requests.delete(controller)
  }
}

function getPosition() {
  return new Promise((resolve, reject) => {
    navigator.geolocation.getCurrentPosition(resolve, reject, {
      enableHighAccuracy: false, maximumAge: 0, timeout: WEATHER_TIMEOUT_MS
    })
  })
}

async function useCurrentLocation() {
  if (locating.value) return
  locating.value = true
  locationFailed.value = false
  try {
    const { coords } = await getPosition()
    if (!mounted) return
    validateCoords(coords)
    const result = await fetchCurrentWeather({
      latitude: Number(coords.latitude.toFixed(2)),
      longitude: Number(coords.longitude.toFixed(2))
    })
    if (mounted) localWeather.value = result
  } catch {
    if (mounted) {
      localWeather.value = null
      locationFailed.value = true
    }
  } finally {
    if (mounted) locating.value = false
  }
}

onMounted(async () => {
  dateTimer = setInterval(() => { now.value = new Date() }, 30000)
  try {
    const result = await fetchCurrentWeather(DEFAULT_COORDS)
    if (mounted) defaultWeather.value = result
  } catch {
    // 天气不可用时，欢迎卡仍展示日历与默认地点。
  } finally {
    if (mounted) loading.value = false
  }
})

onUnmounted(() => {
  mounted = false
  clearInterval(dateTimer)
  for (const request of requests) request.abort()
})
</script>

<style scoped>
.home-weather { position: relative; z-index: 2; align-self: flex-end; max-width: 100%; margin-top: auto; color: var(--weather-text, var(--on-hero)); }
.home-weather-capsule { display: flex; align-items: center; flex-wrap: wrap; justify-content: space-between; gap: 16px 24px; padding: 16px 24px; border: 1px solid var(--weather-line); border-radius: var(--weather-radius, 999px); background: var(--weather-panel); box-shadow: var(--weather-shadow, none); backdrop-filter: blur(var(--weather-blur, 0px)); }
.home-calendar { min-width: 0; }
.home-calendar-main { display: flex; align-items: center; flex-wrap: wrap; gap: 12px 18px; }
.home-calendar-date { font-size: clamp(16px, 1.3vw, 23px); font-weight: 550; white-space: nowrap; }
.home-calendar-weekday { padding-left: 18px; border-left: 1px solid var(--weather-line); font-size: clamp(16px, 1.2vw, 21px); white-space: nowrap; }
.home-calendar-lunar { font-size: 14px; color: var(--weather-muted, var(--weather-text, var(--on-hero))); margin-top: 4px; }
.home-weather-summary { font-size: 14px; }
.home-weather-reading { display: flex; align-items: center; gap: 12px; }
.home-weather-icon { display: inline-block; width: 34px; height: 34px; color: var(--weather-icon); font-size: 30px; line-height: 34px; text-align: center; flex: none; }
.home-weather-reading strong { font-size: clamp(25px, 2vw, 34px); line-height: 1.15; font-variant-numeric: tabular-nums; white-space: nowrap; }
.home-weather-reading strong span { font-size: 17px; margin-left: 2px; }
.home-weather-description { font-size: 18px; }
.home-weather-description small { display: block; font-size: 13px; color: var(--weather-muted, inherit); }
.home-weather-panel { margin-top: 6px; text-align: right; font-size: 13px; }
.home-weather-details summary { cursor: pointer; color: inherit; margin-left: auto; width: fit-content; }
.home-weather-actions { display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 4px 12px; margin-top: 6px; }
.home-weather-actions button, .home-weather-actions a { padding: 4px 0; color: inherit; font: inherit; text-decoration: underline; border: 0; background: transparent; }
.home-weather-actions button { cursor: pointer; }
.home-weather-actions button:disabled { cursor: wait; }
.home-weather-panel small { display: block; margin-top: 4px; font-size: 12px; }
@media (max-width: 600px) {
  .home-weather { width: 100%; }
  .home-weather-capsule { padding: 14px 18px; border-radius: var(--weather-mobile-radius, 20px); }
}
@media (max-width: 380px) {
  .home-weather-summary { width: 100%; padding-top: 12px; border-top: 1px solid var(--weather-line); }
  .home-calendar-main { gap: 10px; }
  .home-calendar-weekday { padding-left: 10px; }
}
</style>
