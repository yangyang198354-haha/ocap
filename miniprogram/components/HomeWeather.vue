<template>
  <view class="welcome-weather">
    <view class="weather-panel">
      <text class="weather-heading">{{ dateLabel }}</text>
      <view class="weather-week">
        <view v-for="day in week" :key="day.key" class="weather-day" :class="{ 'weather-today': day.current }">
          <text>{{ day.weekday }}</text>
          <text class="weather-number">{{ day.date }}</text>
        </view>
      </view>
    </view>
    <view class="weather-panel">
      <text class="weather-heading">成都市成华区</text>
      <view v-if="weather" class="weather-reading">
        <text class="weather-icon">{{ weather.icon }}</text>
        <view class="weather-temp">{{ weather.temperature }}<text class="weather-unit">°C</text></view>
        <text>{{ weather.condition }}</text>
      </view>
      <view v-else class="weather-status">{{ loading ? '正在获取天气' : '天气暂不可用' }}</view>
      <text class="weather-source">天气数据 Open-Meteo</text>
    </view>
  </view>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import {
  CURRENT_FIELDS, DEFAULT_COORDS, WEATHER_ENDPOINT, WEATHER_TIMEOUT_MS,
  currentWeek, readCurrentWeather
} from '../../shared/home-weather.mjs'

const { dateLabel, week } = currentWeek()
const weather = ref(null)
const loading = ref(true)
let request
let active = true

onMounted(() => {
  request = uni.request({
    url: WEATHER_ENDPOINT,
    data: { ...DEFAULT_COORDS, current: CURRENT_FIELDS },
    timeout: WEATHER_TIMEOUT_MS,
    success(response) {
      if (!active || response.statusCode < 200 || response.statusCode >= 300) return
      try {
        weather.value = readCurrentWeather(response.data?.current)
      } catch {
        // 无有效数据时仍保留日历和默认地点。
      }
    },
    complete() {
      if (active) loading.value = false
    }
  })
})

onUnmounted(() => {
  active = false
  request?.abort?.()
})
</script>

<style scoped>
.welcome-weather {
  margin-top: 24rpx;
  color: var(--on-hero);
}
.weather-panel {
  padding: 20rpx 24rpx;
  border: 1px solid var(--weather-line);
  border-radius: var(--radius-md);
  background: var(--weather-panel);
}
.weather-panel + .weather-panel { margin-top: 14rpx; }
.weather-heading { font-weight: 650; font-size: 27rpx; }
.weather-week { display: flex; margin-top: 12rpx; }
.weather-day {
  flex: 1;
  min-width: 0;
  padding: 6rpx 0;
  text-align: center;
  border-radius: var(--radius-sm);
  font-size: 23rpx;
}
.weather-number { display: block; font-weight: 650; }
.weather-today { background: var(--weather-accent); color: var(--weather-on-accent); }
.weather-reading { display: flex; align-items: center; flex-wrap: wrap; margin-top: 4rpx; font-size: 25rpx; }
.weather-icon { margin-right: 16rpx; font-size: 48rpx; color: var(--weather-icon); }
.weather-temp { margin-right: 16rpx; font-size: 58rpx; line-height: 1.15; font-weight: 650; }
.weather-unit { margin-left: 4rpx; font-size: 26rpx; vertical-align: super; }
.weather-status { margin: 10rpx 0; font-size: 25rpx; }
.weather-source { display: block; margin-top: 6rpx; font-size: 22rpx; color: var(--weather-accent); }
</style>
