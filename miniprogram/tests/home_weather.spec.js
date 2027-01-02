import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import HomeWeather from '../components/HomeWeather.vue'
import { DEFAULT_COORDS, WEATHER_ENDPOINT, WEATHER_SOURCE_URL } from '../../shared/home-weather.mjs'

const response = (temperature_2m, weather_code) => ({ statusCode: 200, data: { current: { temperature_2m, weather_code } } })
let wrapper

function showWeather(...responses) {
  const queue = [...responses]
  uni.request.mockImplementation(({ success, complete }) => {
    success(queue.shift())
    complete()
    return { abort: vi.fn() }
  })
  wrapper = mount(HomeWeather)
  return flushPromises()
}

async function openLocationControls() {
  await wrapper.get('.home-weather-toggle').trigger('click')
  return wrapper.get('.home-weather-actions button')
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date', 'setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] })
  vi.setSystemTime(new Date('2027-01-08T15:59:50Z'))
  vi.stubGlobal('wx', { getFuzzyLocation: vi.fn() })
})

afterEach(() => {
  wrapper?.unmount()
  wrapper = null
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('欢迎卡与窄屏 Web 的天气展示', () => {
  it('同一胶囊内显示中国日期、星期、农历及成华区实况，首次进入不定位', async () => {
    await showWeather(response(11.3, 0))
    const capsule = wrapper.get('.home-weather-capsule')
    expect(capsule.get('.home-calendar-date').text()).toBe('2027年1月8日')
    expect(capsule.get('.home-calendar-weekday').text()).toBe('星期五')
    expect(capsule.get('.home-calendar-lunar').text()).toContain('腊月初一')
    expect(capsule.get('.home-weather-temperature').text()).toBe('11.3°C')
    expect(capsule.get('.home-weather-location').text()).toBe('成都市成华区')
    expect(capsule.get('.home-weather-sun').exists()).toBe(true)
    expect(uni.request.mock.calls[0][0]).toMatchObject({
      url: WEATHER_ENDPOINT, data: { ...DEFAULT_COORDS, current: 'temperature_2m,weather_code' }
    })
    expect(wrapper.find('.home-weather-actions').exists()).toBe(false)
    expect(wx.getFuzzyLocation).not.toHaveBeenCalled()
    vi.advanceTimersByTime(30000)
    await flushPromises()
    expect(capsule.get('.home-calendar-date').text()).toBe('2027年1月9日')
    expect(capsule.get('.home-calendar-lunar').text()).toContain('腊月初二')
  })

  it('点击后使用模糊定位，只向天气服务发送两位小数坐标', async () => {
    wx.getFuzzyLocation.mockImplementation(({ success }) => success({ latitude: 31.2345, longitude: 121.4889 }))
    await showWeather(response(19, 2), response(8, 63))
    const button = await openLocationControls()
    expect(wrapper.text()).toContain('允许后将向天气服务发送近似位置')
    await button.trigger('click')
    await flushPromises()
    expect(wx.getFuzzyLocation).toHaveBeenCalledWith(expect.objectContaining({ type: 'wgs84' }))
    expect(uni.request.mock.calls[1][0].data).toEqual({ latitude: 31.23, longitude: 121.49, current: 'temperature_2m,weather_code' })
    expect(wrapper.get('.home-weather-location').text()).toBe('当前位置')
    expect(wrapper.get('.home-weather-temperature').text()).toBe('8°C')
    expect(wrapper.get('.home-weather-description').text()).toContain('中雨')
  })

  it('拒绝定位时保留成华区天气，也不发送定位请求', async () => {
    wx.getFuzzyLocation.mockImplementation(({ fail }) => fail({ errMsg: 'denied' }))
    await showWeather(response(19, 2))
    const button = await openLocationControls()
    await button.trigger('click')
    await flushPromises()
    expect(uni.request).toHaveBeenCalledTimes(1)
    expect(wrapper.get('.home-weather-location').text()).toBe('成都市成华区')
    expect(wrapper.text()).toContain('未授权使用位置，已切回成华区')
  })

  it('首次阅读隐私指引和系统授权分别用时超过五秒，允许后能显示当前位置', async () => {
    wx.requirePrivacyAuthorize = vi.fn()
    wx.getSetting = vi.fn(({ success }) => success({ authSetting: {} }))
    await showWeather(response(19, 2), response(9, 3))
    await (await openLocationControls()).trigger('click')
    vi.advanceTimersByTime(65000)
    expect(wx.getFuzzyLocation).not.toHaveBeenCalled()
    wx.requirePrivacyAuthorize.mock.calls[0][0].success()
    await flushPromises()
    vi.advanceTimersByTime(12000)
    wx.getFuzzyLocation.mock.calls[0][0].success({ latitude: 30, longitude: 104 })
    await flushPromises()
    expect(wrapper.get('.home-weather-location').text()).toBe('当前位置')
  })

  it('已获授权的定位超时和天气服务失败分别提示', async () => {
    wx.getSetting = vi.fn(({ success }) => success({ authSetting: { 'scope.userFuzzyLocation': true } }))
    await showWeather(response(19, 2), { statusCode: 503 })
    const button = await openLocationControls()
    await button.trigger('click')
    await flushPromises()
    vi.advanceTimersByTime(10000)
    await flushPromises()
    expect(wrapper.text()).toContain('定位超时')
    wx.getFuzzyLocation.mockImplementation(({ success }) => success({ latitude: 30, longitude: 104 }))
    await button.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('当地天气请求失败')
    expect(wrapper.text()).toContain('成都市成华区')
  })

  it('定位超时后允许重试，前一次迟到的回调不会影响本次结果', async () => {
    await showWeather(response(19, 2), response(8, 3))
    const button = await openLocationControls()
    await button.trigger('click')
    vi.advanceTimersByTime(60000)
    await flushPromises()
    await button.trigger('click')
    wx.getFuzzyLocation.mock.calls[0][0].success({ latitude: 10, longitude: 10 })
    wx.getFuzzyLocation.mock.calls[1][0].success({ latitude: 30, longitude: 104 })
    await flushPromises()
    expect(uni.request).toHaveBeenCalledTimes(2)
    expect(uni.request.mock.calls[1][0].data).toMatchObject({ latitude: 30, longitude: 104 })
  })

  it('无效温度及缺少 Intl 时仍显示日期，数据来源可以复制', async () => {
    vi.stubGlobal('Intl', undefined)
    await showWeather(response('19', 2))
    expect(wrapper.get('.home-calendar-date').text()).toBe('2027年1月8日')
    expect(wrapper.get('.home-weather-summary').text()).toBe('天气暂不可用')
    expect(wrapper.find('.home-calendar-lunar').exists()).toBe(false)
    uni.setClipboardData = vi.fn()
    try {
      await openLocationControls()
      await wrapper.get('.home-weather-source').trigger('click')
      expect(uni.setClipboardData).toHaveBeenCalledWith(expect.objectContaining({ data: WEATHER_SOURCE_URL, fail: expect.any(Function) }))
    } finally {
      delete uni.setClipboardData
    }
  })

  it('离开首页时取消尚未完成的天气请求', () => {
    const abort = vi.fn()
    uni.request.mockReturnValue({ abort })
    wrapper = mount(HomeWeather)
    wrapper.unmount()
    wrapper = null
    expect(abort).toHaveBeenCalledOnce()
  })
})
