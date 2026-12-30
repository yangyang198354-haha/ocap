import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { attachmentApi, meApi } from '@/shared/api'
import { errorText } from '@/shared/format'

export function useAvatarEditor(onSaved) {
  const auth = useAuthStore()
  const cropFile = ref(null)
  function startCrop({file}) {
    cropFile.value = file
    return Promise.resolve()
  }
  function useCrop(file) {
    cropFile.value = null
    uploadAvatar({ file })
  }
  const avatarUploading = ref(false)

  // 先校验类型；尺寸与体积在上传前优化，再检查处理后的文件大小。
  function checkAvatar(file) {
    const okType = ['image/jpeg', 'image/png'].includes(file.type) || /\.(jpe?g|png)$/i.test(file.name || '')
    if (!okType) {
      ElMessage.error('头像仅支持 jpg/png 格式')
      return false
    }
    return true
  }

  async function uploadAvatar({ file }) {
    if (avatarUploading.value) return
    avatarUploading.value = true
    try {
      const uploaded = await attachmentApi.upload(file, 'AVATAR')
      const updated = await meApi.updateProfile({ avatar_attachment_id: uploaded.id })
      onSaved(updated?.avatar_url || (await meApi.profile()).avatar_url)
      await auth.fetchMe().catch(() => null)
      ElMessage.success('头像已更新')
    } catch (e) {
      ElMessage.error(errorText(e))
    } finally {
      avatarUploading.value = false
    }
  }
  return { cropFile, avatarUploading, startCrop, useCrop, checkAvatar }
}
