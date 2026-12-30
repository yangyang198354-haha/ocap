import axios from 'axios'

const BASE = import.meta.env.BASE_URL || '/'

export const TOKEN_KEY = 'ocap_token'
export const ADMIN_TOKEN_KEY = 'ocap_admin_token'

export const API_BASE = import.meta.env.VITE_API_BASE || '/api/v1'

export function apiUrl(path) {
  return `${API_BASE}${path}`
}

export function getToken(admin = false) {
  return localStorage.getItem(admin ? ADMIN_TOKEN_KEY : TOKEN_KEY) || ''
}

export function setToken(token, admin = false) {
  if (!admin && (!token || (getToken() && getToken() !== token))) for (const entry of Object.keys(localStorage)) if (entry.startsWith('ocap_cyber_')) localStorage.removeItem(entry)
  const key = admin ? ADMIN_TOKEN_KEY : TOKEN_KEY
  if (token) localStorage.setItem(key, token)
  else localStorage.removeItem(key)
}

function adminFallback(status, code) {
  if (status === 401) return '身份验证失败，请重新登录'
  if (status === 403) return '无权访问该资源'
  if (status === 404) return '未找到该资源'
  if (status >= 500) return '服务暂时不可用，请稍后重试'
  if (code === 'ECONNABORTED') return '请求超时，请重试'
  return status ? '请求失败，请重试' : '网络连接失败，请检查网络后重试'
}

function makeClient(admin) {
  const client = axios.create({ baseURL: API_BASE, timeout: 15000 })
  client.interceptors.request.use((config) => {
    const token = getToken(admin)
    if (token) config.headers.Authorization = `Bearer ${token}`
    return config
  })
  client.interceptors.response.use(
    (resp) => resp.data,
    async (error) => {
      const status = error.response?.status
      let body = error.response?.data || {}
      if (typeof Blob !== 'undefined' && body instanceof Blob) {
        try { body = JSON.parse(await body.text()) } catch { body = {} }
      }
      if (status === 401) {
        setToken('', admin)
        const loginPath = admin ? `${BASE}admin/login` : `${BASE}login`
        if (!location.pathname.startsWith(loginPath)) {
          const join = !admin && location.pathname === BASE + 'join' && /^#[a-f0-9]{32}$/.test(location.hash)
          location.href = join ? loginPath + '?redirect=' + encodeURIComponent('/join' + location.hash) : loginPath
        }
      }
      const err = new Error(body.message || (admin ? adminFallback(status, error.code) : error.message || '请求失败'))
      err.code = body.code || 'NETWORK_ERROR'
      err.details = body.details || {}
      err.status = status
      throw err
    }
  )
  return client
}

export const http = makeClient(false)
export const adminHttp = makeClient(true)
