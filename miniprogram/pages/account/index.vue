<template>
  <ThemeRoot>
    <view v-if="tab === 'security'" class="account-list">
      <view v-for="item in security" :key="item.key" class="account-row" role="button"
            hover-class="account-pressed" @click="navigatePortal('/pages/account/index?tab=' + item.key)">
        <text :class="{ 'account-danger': item.key === 'cancel' }">{{ item.label }}</text>
        <text v-if="item.key === 'phone'" class="account-value">{{ details.phone || '未绑定' }}</text>
        <text v-if="item.key === 'email'" class="account-value">{{ details.email || '未填写' }}</text>
        <view class="account-arrow" />
      </view>
    </view>
    <PhonePane v-else-if="tab === 'phone'" />
    <PasswordPane v-else-if="tab === 'password'" />
    <EmailPane v-else-if="tab === 'email'" />
    <CancelPane v-else-if="tab === 'cancel'" />
    <SignatureManager v-else-if="tab === 'signature'" />
    <view v-else class="card" role="button" @click="openProfileEditor">编辑资料</view>
  </ThemeRoot>
</template>

<script setup>
import { ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import SignatureManager from '@/components/SignatureManager.vue'
import { api } from '@/utils/api'
import PhonePane from './panes/PhonePane.vue'
import PasswordPane from './panes/PasswordPane.vue'
import EmailPane from './panes/EmailPane.vue'
import CancelPane from './panes/CancelPane.vue'
import { MP_ACCOUNT_TABS, navigatePortal, openProfileEditor } from '@/utils/menu'

const tab = ref('')
const details = ref({})
const security = MP_ACCOUNT_TABS.filter(item => item.key !== 'profile')
onLoad(query => {
  const items = [...security, { key: 'security', label: '账号与安全' }, { key: 'signature', label: '审批手写签字' }]
  const item = items.find(entry => entry.key === query?.tab)
  if (!item) return openProfileEditor()
  tab.value = item.key
  uni.setNavigationBarTitle({ title: item.label })
})
onShow(async () => {
  if (tab.value !== 'security') return
  try {
    details.value = await api.profile()
  } catch (error) {
    uni.showToast({ title: error.message || '账号信息加载失败', icon: 'none' })
  }
})
</script>
