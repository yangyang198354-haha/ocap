export const DEFAULT_COORDS = { latitude: 30.6624, longitude: 104.0991 }
export const WEATHER_ENDPOINT = 'https://api.open-meteo.com/v1/forecast'
export const WEATHER_TIMEOUT_MS = 5000
export const CURRENT_FIELDS = 'temperature_2m,weather_code'
const WEEKDAYS = ['一', '二', '三', '四', '五', '六', '日']
// Open-Meteo Forecast API 的 WMO 天气代码。https://open-meteo.com/en/docs
const CONDITIONS = {
  0: '晴', 1: '少云', 2: '多云', 3: '阴', 45: '雾', 48: '雾凇',
  51: '小毛毛雨', 53: '中毛毛雨', 55: '大毛毛雨', 56: '小冻毛毛雨', 57: '大冻毛毛雨',
  61: '小雨', 63: '中雨', 65: '大雨', 66: '小冻雨', 67: '大冻雨',
  71: '小雪', 73: '中雪', 75: '大雪', 77: '米雪', 80: '小阵雨', 81: '中阵雨',
  82: '强阵雨', 85: '小阵雪', 86: '强阵雪', 95: '雷雨', 96: '雷雨伴小冰雹', 97: '强雷雨', 99: '雷雨伴大冰雹'
}

export function dateKey(date) {
  return [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map((part) => String(part).padStart(2, '0')).join('-')
}

export function currentWeek(today = new Date()) {
  const dayIndex = (today.getDay() + 6) % 7
  const dateLabel = `${today.getFullYear()}年${today.getMonth() + 1}月${today.getDate()}日 星期${WEEKDAYS[dayIndex]}`
  const week = WEEKDAYS.map((weekday, index) => {
    const day = new Date(today)
    day.setDate(today.getDate() - dayIndex + index)
    return { key: dateKey(day), date: day.getDate(), weekday, current: index === dayIndex }
  })
  return { today, dateLabel, week }
}

export function readCurrentWeather(current) {
  if (!Number.isFinite(current?.temperature_2m)) throw new Error('Missing temperature')
  const code = Number.isInteger(current.weather_code) ? current.weather_code : -1
  const condition = CONDITIONS[code] || '天气状况未知'
  const icon = code === 0 ? '☀' : code >= 95 ? 'ϟ' : condition.includes('雪') ? '❄'
    : condition.includes('雨') ? '☂' : '☁'
  return { temperature: current.temperature_2m, condition, icon }
}
