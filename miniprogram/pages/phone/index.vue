<!-- MOD-182：绑定手机独立页（兼容旧地址 /pages/phone/index）；内容见 account/panes/PhonePane.vue -->
<template>
  <ThemeRoot>
    <PhonePane :return-context="returnContext" />
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { onLoad } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import PhonePane from '../account/panes/PhonePane.vue'

const returnContext = ref(null)

function decodeQuery(value) {
  if (!value) return ''
  try {
    return decodeURIComponent(value)
  } catch {
    return String(value)
  }
}

onLoad((query) => {
  if (query?.return === 'units-certify' && Number(query?.unit_id)) {
    returnContext.value = {
      unitId: Number(query.unit_id),
      name: decodeQuery(query.name),
      unitLabel: decodeQuery(query.unit)
    }
  }
})
</script>
