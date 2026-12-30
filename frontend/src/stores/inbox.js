import { computed, ref, watch } from 'vue'
import { defineStore } from 'pinia'
import { approvalApi, claimApi, pollApi, resolutionApi } from '@/shared/api'
import { useAuthStore } from './auth'
import { useHousingStore } from './housing'
import { buildInbox, committeeInbox } from '../../../shared/inbox.mjs'

const api = {
  tasks: params => approvalApi.tasks('', params),
  resolutions: (...args) => resolutionApi.list(...args),
  claims: params => claimApi.list(params)
}

export const useInboxStore = defineStore('inbox', () => {
  const auth = useAuthStore()
  const housing = useHousingStore()
  const data = ref({})
  const now = ref(Date.now())
  const loading = ref(false)
  const failed = ref(false)
  const identity = computed(() => [auth.token, auth.me?.profile?.id, auth.position, auth.hasOwnerUnit, auth.isGuest].join('|'))
  let version = 0
  let pending
  let last = 0
  watch(identity, () => {
    version++
    pending = null
    data.value = {}
    if (!auth.token) housing.$reset()
    loading.value = failed.value = false
    last = 0
  }, { flush: 'sync' })

  const inbox = computed(() => buildInbox({
    ...data.value, now: now.value, committee: auth.isCommittee, representative: auth.isRepresentative,
    reviews: auth.hasOwnerUnit ? housing.pendingReviewCount : 0, units: housing.housing.units
  }))

  function refresh(force = false) {
    now.value = Date.now()
    if (!auth.me?.identities || auth.isGuest) return
    if (!force && (pending || now.value - last < 15000)) return pending
    const id = ++version
    loading.value = true
    pending = Promise.allSettled([
      pollApi.list({ home: 1 }),
      auth.isCommittee ? committeeInbox(api) : {},
      housing.refreshPendingBadge()
    ]).then(([polls, work, home]) => {
      if (id !== version) return
      data.value = { ...work.value, polls: polls.value?.results || [], pollError: polls.status === 'rejected' }
      failed.value = [polls, work, home].some(r => r.status === 'rejected') ||
        !!work.value?.failed || (auth.hasOwnerUnit && housing.housingError)
      last = Date.now()
    }).finally(() => {
      if (id === version) {
        loading.value = false
        pending = null
      }
    })
    return pending
  }
  return { inbox, failed, loading, refresh, now, data }
})
