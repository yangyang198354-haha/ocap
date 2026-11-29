<!-- MOD-233：欢迎卡的日历及当前位置天气 -->
<template>
  <div class="home-weather">
    <div class="home-calendar" role="group" :aria-label="`${dateLabel}的日历`">
      <time class="home-calendar-date" :datetime="dateKey(today)">{{ dateLabel }}</time>
      <ol class="home-calendar-week" aria-label="本周">
        <li v-for="day in week" :key="day.key">
          <time :datetime="day.key" :aria-current="day.current ? 'date' : undefined">
            <span>{{ day.weekday }}</span>
            <b>{{ day.date }}</b>
          </time>
        </li>
      </ol>
    </div>
    <div class="home-weather-panel">
      <div class="home-weather-summary" role="status">
        <span>{{ localWeather ? '当前位置' : '成都市成华区' }}</span>
        <div v-if="weather" class="home-weather-reading">
          <span class="home-weather-icon" aria-hidden="true">{{ weather.icon }}</span>
          <strong>{{ weather.temperature }}<span>°C</span></strong>
          <span>{{ weather.condition }}</span>
        </div>
        <span v-else>{{ loading ? '正在获取天气' : '天气暂不可用' }}</span>
      </div>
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
  currentWeek, dateKey, readCurrentWeather
} from '../../../shared/home-weather.mjs'

const { today, dateLabel, week } = currentWeek()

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
  for (const request of requests) request.abort()
})
</script>

<style scoped>
.home-weather {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 230px), 1fr));
  gap: 10px;
  color: var(--on-hero);
}
.home-calendar, .home-weather-panel {
  min-width: 0;
  border: 1px solid var(--weather-line);
  border-radius: var(--radius-md);
  padding: 12px 14px;
  background: var(--weather-panel);
}
.home-calendar-date, .home-weather-summary > span:first-child { font-size: 14px; font-weight: 650; }
.home-calendar-week {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 3px;
  list-style: none;
  padding: 0;
  margin: 10px 0 0;
}
.home-calendar-week time { display: grid; justify-items: center; padding: 4px 0; font-size: 12px; }
.home-calendar-week time[aria-current="date"] {
  border-radius: var(--radius-sm);
  color: var(--weather-on-accent);
  background: var(--weather-accent);
}
.home-weather-summary { display: grid; gap: 4px; font-size: 13px; }
.home-weather-reading { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 10px; }
.home-weather-icon { color: var(--weather-icon); font-size: 25px; line-height: 1; }
.home-weather-reading strong { font-size: 32px; line-height: 1.15; font-variant-numeric: tabular-nums; }
.home-weather-reading strong span { font-size: 15px; vertical-align: super; }
.home-weather-details { margin-top: 4px; font-size: 12px; }
.home-weather-details summary { width: fit-content; cursor: pointer; color: var(--weather-accent); }
.home-weather-actions { display: flex; flex-wrap: wrap; gap: 4px 10px; margin-top: 6px; }
.home-weather-actions button, .home-weather-actions a {
  padding: 3px 0;
  color: inherit;
  font: inherit;
  text-decoration: underline;
  border: 0;
  background: transparent;
}
.home-weather-actions button { cursor: pointer; }
.home-weather-actions button:disabled { cursor: wait; }
.home-weather-panel small { display: block; margin-top: 4px; font-size: 11px; }
</style>
