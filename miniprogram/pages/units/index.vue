<!-- MOD-179 / IFC-398：房屋信息、身份核验和同住信息页签。 -->
<template>
  <ThemeRoot>
  <view>
    <RegistryMatchCard ref="matchCard" @resolved="onMatchResolved" />
    <view class="housing-tabs">
      <view
        v-for="t in MP_HOUSING_TABS"
        :key="t.key"
        class="housing-tab"
        :class="{ 'is-active': tab === t.key }"
        @click="tab = t.key"
      >
        {{ t.label }}
      </view>
    </view>
    <IdentityPane
      v-show="tab === 'identity'"
      :housing="housing"
      :owns-any-unit="ownsAnyUnit"
      :initial-review="reviewRequested"
      @refresh="loadHousing"
      @appeal="onAppealRequested"
    />
    <AppealPane v-show="tab === 'appeal'" :prefill-name="appealPrefillName" />
    <ResidentPane v-show="tab === 'applications'" @refresh="loadHousing" />
  </view>
  </ThemeRoot>
</template>

<script setup>
import ThemeRoot from '@/components/ThemeRoot.vue'
import RegistryMatchCard from '@/components/RegistryMatchCard.vue'
import IdentityPane from './components/IdentityPane.vue'
import AppealPane from './components/AppealPane.vue'
import ResidentPane from './components/ResidentPane.vue'
import { computed, reactive, ref, watch } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import { api } from '@/utils/api'
import { MP_HOUSING_TABS } from '@/utils/menu'
import { useAuthStore } from '@/store/auth'

const auth = useAuthStore()
const tab = ref('identity')
const reviewRequested = ref(false)
const appealPrefillName = ref('')
const housing = reactive({ summary: { code: 'GUEST', label: '游客' }, units: [], pending_review_count: 0 })

watch(tab, (active) => {
  uni.setNavigationBarTitle({ title: MP_HOUSING_TABS.find((item) => item.key === active).label })
})

const isOwner = (unit) => unit.role === 'HEAD' || unit.role === 'OWNER'
// 仅产权业主显示“待我审批”子 Tab（仅展示控制；权限由后端 403 把关）
const ownsAnyUnit = computed(() => housing.units.some((unit) => isOwner(unit)))

async function onMatchResolved() {
  await auth.fetchMe().catch(() => null)
  await loadHousing()
}

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

async function loadHousing() {
  try {
    Object.assign(housing, await api.housing())
  } catch (e) {
    toast(e.message)
  }
}

function onAppealRequested(name) {
  appealPrefillName.value = typeof name === 'string' ? name : ''
  tab.value = 'appeal'
}

onLoad((query) => {
  const flag = String(query?.review ?? '')
  if (flag === '1' || flag === 'true') {
    tab.value = 'identity'
    reviewRequested.value = true
  }
})

onShow(loadHousing)
</script>
