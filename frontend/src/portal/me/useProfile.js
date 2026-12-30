// MOD-122 / IFC-325：个人中心各页共用的资料加载（行为同原 Me.vue loadProfile）。
import { reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { meApi } from '@/shared/api'
import { errorText } from '@/shared/format'

export function useProfile() {
  const profile = reactive({
    id: null, nickname: '', gender: 0, birthday: null, phone: '', email: '', avatar_url: '',
    signature: '', real_name: '', real_name_visible: false, can_show_real_name: false
  })

  const loading = ref(true), failure = ref('')
  async function loadProfile() {
    failure.value = ''
    loading.value = true
    try {
      Object.assign(profile, await meApi.profile())
    } catch (e) {
      failure.value = errorText(e)
      ElMessage.error(failure.value)
    } finally {
      loading.value = false
    }
  }

  return { profile, loadProfile, loading, failure }
}
