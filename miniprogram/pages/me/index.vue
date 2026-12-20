<template>
  <ThemeRoot :motion="motion">
    <ProfilePane v-if="revision" :revision="revision" :edit-requested="editRequested" />
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { usePortalMotion } from '@/utils/portalMotion'
import ProfilePane from '../account/panes/ProfilePane.vue'
import { takeProfileEditRequest } from '@/utils/menu'

const revision = ref(0)
const editRequested = ref(false)
onShow(() => {
  editRequested.value = takeProfileEditRequest()
  revision.value++
})
const motion = usePortalMotion('/pages/me/index')
</script>
