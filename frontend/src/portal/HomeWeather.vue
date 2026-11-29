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
        <template v-if="weather">
          <strong class="mono">{{ weather.temperature }}°C</strong>
          <span>{{ weather.condition }}</span>
        </template>
        <span v-else>{{ loading ? '正在获取天气' : '天气暂不可用' }}</span>
      </div>
      <div class="home-weather-actions">
        <button type="button" :disabled="locating" aria-describedby="home-weather-location-help" @click="useCurrentLocation">
          {{ locating ? '正在获取当前位置' : '使用当前位置' }}
        </button>
        <a href="https://open-meteo.com/" target="_blank" rel="noopener noreferrer">天气数据 Open-Meteo</a>
      </div>
      <small id="home-weather-location-help">允许后将向天气服务发送近似位置</small>
      <small v-if="locationFailed" role="status">当前位置天气不可用，已切回成华区</small>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'

const DEFAULT_COORDS = { latitude: 30.6624, longitude: 104.0991 }
const WEATHER_ENDPOINT = 'https://api.open-meteo.com/v1/forecast'
const WEATHER_TIMEOUT_MS = 5000
const WEEKDAYS = ['一', '二', '三', '四', '五', '六', '日']
// Open-Meteo Forecast API 的 WMO 天气代码。https://open-meteo.com/en/docs
const CONDITIONS = {
  0: '晴', 1: '少云', 2: '多云', 3: '阴', 45: '雾', 48: '雾凇',
  51: '小毛毛雨', 53: '中毛毛雨', 55: '大毛毛雨', 56: '小冻毛毛雨', 57: '大冻毛毛雨',
  61: '小雨', 63: '中雨', 65: '大雨', 66: '小冻雨', 67: '大冻雨',
  71: '小雪', 73: '中雪', 75: '大雪', 77: '米雪', 80: '小阵雨', 81: '中阵雨',
  82: '强阵雨', 85: '小阵雪', 86: '强阵雪', 95: '雷雨', 96: '雷雨伴小冰雹', 97: '强雷雨', 99: '雷雨伴大冰雹'
}

function dateKey(date) {
  return [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map((part) => String(part).padStart(2, '0')).join('-')
}

const today = new Date()
const dayIndex = (today.getDay() + 6) % 7
const dateLabel = `${today.getFullYear()}年${today.getMonth() + 1}月${today.getDate()}日 星期${WEEKDAYS[dayIndex]}`
const week = WEEKDAYS.map((weekday, index) => {
  const day = new Date(today)
  day.setDate(today.getDate() - dayIndex + index)
  return { key: dateKey(day), date: day.getDate(), weekday, current: index === dayIndex }
})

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
  url.search = new URLSearchParams({ latitude, longitude, current: 'temperature_2m,weather_code' })
  const controller = new AbortController()
  requests.add(controller)
  const timeout = setTimeout(() => controller.abort(), WEATHER_TIMEOUT_MS)
  try {
    const response = await fetch(url, {
      signal: controller.signal, credentials: 'omit', referrerPolicy: 'no-referrer'
    })
    if (!response.ok) throw new Error('Weather request failed')
    const { current } = await response.json()
    if (!Number.isFinite(current?.temperature_2m)) throw new Error('Missing temperature')
    const condition = Number.isInteger(current.weather_code) ? CONDITIONS[current.weather_code] : undefined
    return { temperature: current.temperature_2m, condition: condition || '天气状况未知' }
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
  --weather-overlay: var(--surface-tint, var(--glass));
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 208px), 1fr));
  gap: 8px;
  color: var(--text);
}
.home-calendar, .home-weather-panel {
  min-width: 0;
  border-radius: var(--radius-md);
  padding: 8px 10px;
  background: var(--surface);
}
.home-calendar-date { font-size: 14px; font-weight: 650; }
.home-calendar-week {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 3px;
  list-style: none;
  padding: 0;
  margin: 4px 0 0;
}
.home-calendar-week time { display: grid; justify-items: center; padding: 2px 0; font-size: 12px; }
.home-calendar-week time[aria-current="date"] {
  border-radius: var(--radius-sm);
  box-shadow: inset 0 0 0 1px currentColor;
  background: var(--weather-overlay);
}
.home-weather-panel { display: grid; align-content: center; gap: 4px; }
.home-weather-summary, .home-weather-actions { display: flex; align-items: baseline; flex-wrap: wrap; gap: 3px 8px; }
.home-weather-summary { font-size: 14px; }
.home-weather-summary strong { font-size: 19px; }
.home-weather-actions button, .home-weather-actions a {
  padding: 2px 4px;
  color: inherit;
  font: inherit;
  font-size: 12px;
  text-decoration: underline;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
}
.home-weather-actions button { cursor: pointer; }
.home-weather-actions button:disabled { cursor: wait; }
.home-weather-actions :is(button, a):is(:hover, :focus-visible) { background: var(--weather-overlay); }
.home-weather-panel small { font-size: 11px; }
</style>
