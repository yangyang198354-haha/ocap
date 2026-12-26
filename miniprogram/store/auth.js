import { defineStore } from 'pinia'
import { api, setToken, getToken } from '@/utils/api'
import { setRememberedSession } from '@/utils/http'
import { acceptScope, revision } from '@/utils/sessionCache'

export const useAuthStore = defineStore('auth', {
  state: () => ({ token: getToken(), me: null, sync: null, prepared: null, loading: false, pendingPhoneGuide: false }),
  getters: {
    // 业委会成员：主任、副主任、委员（业主代表不是成员），与接口权限一致（IFC-262 / REQ-FUNC-146）
    isCommittee: (s) => ['CHAIR', 'VICE_CHAIR', 'MEMBER'].includes(s.me?.identities?.committee?.position),
    isChairOrVice: (s) => ['CHAIR', 'VICE_CHAIR'].includes(s.me?.identities?.committee?.position),
    // 业主代表（MOD-218 / IFC-442，与 Web 能力 getter 同口径）
    isRepresentative: (s) => s.me?.identities?.committee?.position === 'REPRESENTATIVE',
    // 户主/产权业主房屋；用于“待我处理”与是否请求 /me/housing
    ownerUnits: (s) => (s.me?.identities?.units || []).filter((u) => u.role === 'HEAD' || u.role === 'OWNER'),
    hasOwnerUnit() { return this.ownerUnits.length > 0 },
    isGuest: (s) => Boolean(s.me?.identities?.is_guest),
    // 汇总身份（IFC-262）：与 Web、管理端目录同口径
    // 无 summary 时回退到单一身份 labels（C-34：labels 恒为单元素，与 summary 同口径）
    identitySummary: (s) => s.me?.identities?.summary ?? { code: 'GUEST', label: (s.me?.identities?.labels || []).join('、') || '游客' }
  },
  actions: {
    setAuth(token, user, rememberMe) {
      this.sync = this.prepared = null
      this.pendingPhoneGuide = false
      this.token = token
      this.me = user || null
      setToken(token)
      if (rememberMe !== undefined) setRememberedSession(rememberMe)
    },
    async fetchMe(mode = '') {
      if (!this.token) return null
      const token = this.token
      const prepared = this.prepared
      this.prepared = null
      if (mode === 'home' && prepared && prepared.revision === revision() &&
          Date.now() - prepared.at < 10000 && token === getToken()) return this.me
      this.loading = true
      try {
        const known = mode === 'home' && this.me && this.sync?.profile
        const data = await api.me(mode ? { sync: 1, ...(known ? { known } : {}) } : undefined)
        if (token !== getToken() || this.token !== token) return null
        this.sync = data.sync || null
        acceptScope(this.sync?.permissions)
        if (!known || known !== this.sync?.profile || data.profile) this.me = data
        if (mode === 'login') this.prepared = { at: Date.now(), revision: revision() }
        return this.me
      } catch (e) {
        if (!getToken()) this.clear()
        throw e
      } finally {
        this.loading = false
      }
    },
    clear() {
      this.sync = this.prepared = null
      this.pendingPhoneGuide = false
      this.token = ''
      this.me = null
      setToken('')
    }
  }
})
