import { PRIVACY_REQUIRED } from '../../shared/privacy.mjs'
import { imageExtension, withUploadPath } from './localFiles'
import { shareDestination } from './share'
import { clearSession, invalidate, singleFlight } from './sessionCache'
const BASE = import.meta.env.VITE_API_BASE || '/api/v1'
export const TOKEN_KEY = 'ocap_token'
export const REMEMBER_UNTIL_KEY = 'ocap_remember_until'
const LOGIN_ROUTE = 'pages/login/index'
let openingLogin = false

export function apiUrl(path) { return `${BASE}${path}` }

export function mediaUrl(path, base = BASE) {
  if (!path) return ''
  if (/^https?:\/\//i.test(path)) return path
  const normalizedBase = String(base || '').replace(/\/$/, '')
  // 后端相对地址可能带部署前缀与接口前缀（如 /ocap/api/v1/content/media/... 或 /api/v1/attachments/...），
  // 而 BASE 已包含 origin + 部署前缀 + /api/v1，这里统一去掉/补齐前缀，避免拼出重复路径。
  const API_ROOT = '/api/v1'
  const match = /^(https?:\/\/[^/]+)?(.*)$/.exec(normalizedBase) || []
  const origin = match[1] || ''
  const basePath = (match[2] || '').replace(/\/$/, '')
  const deployPrefix = basePath.endsWith(API_ROOT) ? basePath.slice(0, -API_ROOT.length) : basePath
  if (deployPrefix && path.startsWith(`${deployPrefix}${API_ROOT}/`)) return `${origin}${path}`
  if (/^\/[^/]+\/api\/v1\//.test(path)) return `${origin}${path}`
  if (path.startsWith(`${API_ROOT}/`)) return `${origin}${deployPrefix}${path}`
  return `${normalizedBase}${path}`
}

export function getToken() {
  const until = Number(uni.getStorageSync(REMEMBER_UNTIL_KEY))
  if (until && Date.now() >= until) {
    setToken('')
    return ''
  }
  return uni.getStorageSync(TOKEN_KEY) || ''
}

export function isRememberedSession() {
  return !!getToken() && Number(uni.getStorageSync(REMEMBER_UNTIL_KEY)) > Date.now()
}

export function setRememberedSession(rememberMe) {
  if (rememberMe) uni.setStorageSync(REMEMBER_UNTIL_KEY, Date.now() + 15 * 24 * 3600 * 1000)
  else uni.removeStorageSync(REMEMBER_UNTIL_KEY)
}

export function setToken(token) {
  if (!token || token !== uni.getStorageSync(TOKEN_KEY)) clearSession()
  if (!token || (uni.getStorageSync(TOKEN_KEY) && uni.getStorageSync(TOKEN_KEY) !== token)) for (const key of uni.getStorageInfoSync?.().keys || []) if (key.startsWith('ocap_cyber_')) uni.removeStorageSync(key)
  if (token) uni.setStorageSync(TOKEN_KEY, token)
  else {
    uni.removeStorageSync(TOKEN_KEY)
    uni.removeStorageSync(REMEMBER_UNTIL_KEY)
  }
}

export function redirectToLogin() {
  const pages = typeof getCurrentPages === 'function' ? getCurrentPages() : []
  if (openingLogin || pages[pages.length - 1]?.route === LOGIN_ROUTE) return
  openingLogin = true
  const finished = () => { openingLogin = false }
  try {
    uni.reLaunch({ url: shareDestination(`/${LOGIN_ROUTE}`), complete: finished })
  } catch {
    finished()
  }
}

const userMessages = {
  PRIVACY_CONSENT_REQUIRED: PRIVACY_REQUIRED,
  OWNER_NOT_MATCHED: '当前信息暂无法自动关联该房屋，请检查填写的信息或提交证明材料。',
  MATCH_NOT_PENDING: '暂无待确认的房屋，请刷新后查看。',
  PROOF_REQUIRED: '请提交房屋证明材料',
  APPEAL_PENDING: '该房屋已有待审核的关联申请',
  INVALID_PREVIOUS_RECORD: '原申请记录不可用于重新提交'
}

function handleFailure(resp, reject, requestToken, path) {
  const body = resp.data || {}
  const err = new Error(Object.prototype.hasOwnProperty.call(userMessages, body.code) ? userMessages[body.code] : body.message || '请求失败')
  err.code = body.code || 'HTTP_ERROR'
  err.details = body.details || {}
  err.status = resp.statusCode
  reject(err)

  if (resp.statusCode !== 401 || path.startsWith('/auth/')) return
  // 旧请求的 401 不能清除新登录的令牌，也不能在退出后重复跳转。
  if (requestToken !== (uni.getStorageSync(TOKEN_KEY) || '')) return
  if (requestToken) setToken('')
  redirectToLogin()
}

export function request(method, url, data) {
  const token = getToken()
  if (method === 'GET' && token) {
    return singleFlight(JSON.stringify([token, url, data]), () => send(method, url, data, token))
  }
  return send(method, url, data, token)
}

function send(method, url, data, token) {
  return new Promise((resolve, reject) => {
    const header = { 'content-type': 'application/json' }
    if (token) header.Authorization = `Bearer ${token}`
    uni.request({
      url: `${BASE}${url}`,
      method,
      data,
      header,
      success: (resp) => {
        if (resp.statusCode >= 200 && resp.statusCode < 300) {
          if (method !== 'GET' && token === getToken()) invalidate(url)
          resolve(resp.data)
          return
        }
        handleFailure(resp, reject, token, url)
      },
      fail: (error) => reject(new Error(error.errMsg || '网络异常'))
    })
  })
}

// 上传附件：POST /attachments（multipart：file + purpose），返回 { id, name, size, content_type }
export async function upload(filePath, purpose, extension) {
  const token = getToken()
  const ext = purpose === 'AVATAR' ? await imageExtension(filePath) : extension
  return withUploadPath(filePath, ext, path => {
    if (token !== getToken()) throw new Error('登录状态已变化，请重新选择')
    return uploadForm('/attachments', path, { purpose })
  })
}

export function uploadForm(path, filePath, formData) {
  return new Promise((resolve, reject) => {
    const header = {}
    const token = getToken()
    if (token) header.Authorization = `Bearer ${token}`
    uni.uploadFile({
      url: apiUrl(path),
      filePath,
      name: 'file',
      formData,
      header,
      success: (resp) => {
        let body = {}
        try {
          body = typeof resp.data === 'string' ? JSON.parse(resp.data) : resp.data || {}
        } catch (e) {
          body = {}
        }
        if (resp.statusCode >= 200 && resp.statusCode < 300) {
          resolve(body)
          return
        }
        handleFailure({ statusCode: resp.statusCode, data: body }, reject, token, path)
      },
      fail: error => {
        const message = error?.errMsg || ''
        reject(new Error(/domain|合法域名/i.test(message) ? '上传域名未配置，请联系管理员'
          : /timeout/i.test(message) ? '上传超时，请重试' : '上传失败，请检查网络或重新选择文件'))
      }
    })
  })
}

export const http = {
  get: (url, data) => request('GET', url, data),
  post: (url, data) => request('POST', url, data),
  put: (url, data) => request('PUT', url, data),
  patch: (url, data) => request('PATCH', url, data),
  delete: (url, data) => request('DELETE', url, data)
}
