<template>
  <view class="home-weather">
    <view class="home-weather-capsule" role="group" aria-label="日期、农历与天气">
      <view class="home-calendar">
        <view class="home-calendar-main">
          <text class="home-calendar-date" aria-current="date">{{ calendar.solar }}</text>
          <text class="home-calendar-weekday">{{ calendar.weekday }}</text>
        </view>
        <view v-if="calendar.lunar" class="home-calendar-lunar">{{ calendar.lunar }}</view>
      </view>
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
      <text v-if="locationFailed" class="home-weather-note" role="status">当前位置天气不可用，已切回成华区</text>
    </view>
  </view>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import {
  CURRENT_FIELDS, DEFAULT_COORDS, WEATHER_ENDPOINT, WEATHER_SOURCE_URL, WEATHER_TIMEOUT_MS,
  approximateWeatherLocation, readCurrentWeather, welcomeDate
} from '../../shared/home-weather.mjs'

const now = ref(new Date())
const calendar = computed(() => welcomeDate(now.value))
const defaultWeather = ref(null)
const localWeather = ref(null)
const weather = computed(() => localWeather.value || defaultWeather.value)
const locationLabel = computed(() => localWeather.value ? '当前位置' : '成都市成华区')
const loading = ref(true)
const locating = ref(false)
const locationFailed = ref(false)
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

function getApproximatePosition() {
  return new Promise((resolve, reject) => {
    let pending = true
    const done = (callback, value) => {
      if (!pending) return
      pending = false
      clearTimeout(timer)
      cancelLocation = null
      callback(value)
    }
    const fail = (error) => done(reject, error)
    const timer = setTimeout(() => fail(new Error('Location timed out')), WEATHER_TIMEOUT_MS)
    cancelLocation = () => fail(new Error('Location cancelled'))

    try {
      // The WeChat API exposes approximate location without requesting precise coordinates.
      const platform = typeof wx !== 'undefined' ? wx : uni
      if (typeof platform.getFuzzyLocation !== 'function') return fail(new Error('Location unavailable'))
      platform.getFuzzyLocation({ type: 'wgs84', success: (value) => done(resolve, value), fail })
    } catch (error) {
      fail(error)
    }
  })
}

async function useCurrentLocation() {
  if (locating.value) return
  locating.value = true
  locationFailed.value = false
  try {
    const coords = await getApproximatePosition()
    if (!active) return
    const result = await fetchCurrentWeather(approximateWeatherLocation(coords))
    if (active) localWeather.value = result
  } catch {
    if (active) {
      localWeather.value = null
      locationFailed.value = true
    }
  } finally {
    if (active) locating.value = false
  }
}

function copySource() {
  uni.setClipboardData({ data: WEATHER_SOURCE_URL })
}

onMounted(async () => {
  dateTimer = setInterval(() => { now.value = new Date() }, 30000)
  try {
    const result = await fetchCurrentWeather(DEFAULT_COORDS)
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
</style>
