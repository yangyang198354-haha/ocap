const forecast = new URL('https://api.open-meteo.com/v1/forecast')
const originalFetch = globalThis.fetch

globalThis.fetch = (input, options) => {
  const url = new URL(input?.url ?? input, location.href)
  if (url.origin === forecast.origin && url.pathname === forecast.pathname) {
    return Promise.resolve(Response.json({ current: { temperature_2m: 19, weather_code: 2 } }))
  }
  return originalFetch(input, options)
}
