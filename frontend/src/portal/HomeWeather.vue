<!-- MOD-233：欢迎卡的日历及当前位置天气 -->
<template>
  <div class="home-weather">
    <div class="home-weather-capsule" role="group" aria-label="日期、农历与天气">
      <div class="home-calendar">
        <div class="home-calendar-main">
          <UiIcon name="calendar" />
          <time class="home-calendar-date" :datetime="calendar.key" aria-current="date">{{ calendar.solar }}</time>
          <span class="home-calendar-weekday">{{ calendar.weekday }}</span>
        </div>
        <div v-if="calendar.lunar" class="home-calendar-lunar">{{ calendar.lunar }}</div>
      </div>
      <slot :hour="now.getHours()" />
      <div v-if="!calendarOnly" class="home-weather-summary" role="status">
        <span class="sr-only">{{ localWeather ? '当前位置' : '成都市成华区' }}</span>
        <div v-if="weather" class="home-weather-reading">
          <svg v-if="weather.icon === '☀'" class="home-weather-icon" viewBox="0 0 40 40" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true">
            <circle cx="20" cy="20" r="8" fill="currentColor" stroke="none" />
            <path d="M20 3v4m0 26v4M3 20h4m26 0h4M8 8l3 3m18 18 3 3M8 32l3-3M29 11l3-3" />
          </svg>
          <span v-else class="home-weather-icon" aria-hidden="true">{{ weather.icon }}</span>
          <strong class="home-weather-temperature">{{ weather.temperature }}<span class="home-weather-unit">°C</span></strong>
          <div class="home-weather-description"><span>{{ weather.condition }}</span><small class="home-weather-location">{{ localWeather ? '当前位置' : '成都市成华区' }}</small></div>
        </div>
        <span v-else>{{ loading ? '正在获取天气' : '天气暂不可用' }}</span>
      </div>
    </div>
    <div v-if="!calendarOnly" class="home-weather-panel">
      <details class="home-weather-details">
        <summary class="home-weather-toggle">定位与数据来源</summary>
        <div class="home-weather-actions">
          <button class="home-weather-locate" type="button" :disabled="locating" aria-describedby="home-weather-location-help" @click="useCurrentLocation">
            {{ locating ? '正在获取当前位置' : '使用当前位置' }}
          </button>
          <a class="home-weather-source" :href="WEATHER_SOURCE_URL" target="_blank" rel="noopener noreferrer">天气数据 Open-Meteo</a>
        </div>
        <small class="home-weather-note" id="home-weather-location-help">允许后将向天气服务发送近似位置</small>
      </details>
      <small class="home-weather-note" v-if="locationFailed" role="status">当前位置天气不可用，已切回成华区</small>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'

import {
  CURRENT_FIELDS, DEFAULT_COORDS, WEATHER_ENDPOINT, WEATHER_SOURCE_URL, WEATHER_TIMEOUT_MS,
  approximateWeatherLocation, welcomeDate, readCurrentWeather
} from '../../../shared/home-weather.mjs'

import UiIcon from './UiIcon.vue'
const props = defineProps({ calendarOnly: Boolean })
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
    const result = await fetchCurrentWeather(approximateWeatherLocation(coords))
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
  if (props.calendarOnly) return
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

<style scoped src="../../../shared/home-weather.css"></style>

<style scoped>
.home-weather-locate:disabled { cursor: wait; }
</style>
