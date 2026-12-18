<template>
  <ThemeRoot>
    <ProfilePane ref="pane" />
  </ThemeRoot>
</template>
<script setup>
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import ProfilePane from './panes/ProfilePane.vue'
const pane = ref(null)
onShow(() => pane.value?.reload())
</script>
