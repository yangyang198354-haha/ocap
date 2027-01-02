<template>
  <div v-if="route?.query?.tab==='signature'" class="page">
    <SignatureManager />
  </div>
  <div v-else-if="mobile" class="page">
    <MobileSecurity v-if="route?.query?.tab==='security'" />
    <template v-else>
      <MobileThemes />
      <div class="card community-line"><label for="motion">减少动态效果（本设备）</label>
        <el-switch id="motion" v-model="reduced" @change="setMotion" />
      </div>
    </template>
  </div>
  <div v-else class="page">
    <PersonalNav />
    <PageHead title="系统设置" />
    <div class="personal-split">
      <aside class="personal-panel settings-index">
        <button v-for="(item,i) in items" :key="item.label" :aria-pressed="section===i" @click="section=i">
          <UiIcon :name="item.icon" />{{ item.label }}
        </button>
      </aside>
      <section class="personal-panel personal-stack personal-enter" :key="section">
        <template v-if="section===0">
          <h2>账号与安全</h2>
          <router-link class="personal-link" to="/me/phone">手机号码 <span>{{ auth.me?.profile?.phone || '去绑定' }} ›</span></router-link>
          <router-link class="personal-link" to="/me/email">电子邮箱 <span>验证与更换 ›</span></router-link>
          <router-link class="personal-link" to="/me/password">登录密码 <span>修改 ›</span></router-link>
        </template>
        <template v-if="section===1">
          <el-tabs model-value="style" class="me-settings-tabs">
            <el-tab-pane label="界面风格" name="style"><ThemePicker /></el-tab-pane>
          </el-tabs>
          <div class="community-line"><label for="motion">减少动态效果（本设备）</label>
            <el-switch id="motion" v-model="reduced" @change="setMotion" />
          </div>
        </template>
        <template v-if="section===2">
          <h2>{{ PRIVACY_TITLE }}</h2>
          <p class="personal-hint">公开名片可展示头像、昵称、身份和签名档。已关联房屋的产权业主可以在个人资料中控制实名展示。</p>
          <router-link to="/me/profile?edit=1">管理名片与实名展示 ›</router-link>
          <router-link to="/me/privacy">阅读{{ PRIVACY_BOOK }} ›</router-link>
        </template>
        <template v-if="section===3">
          <h2>账号注销</h2>
          <p>注销后将无法使用此账号登录，历史记录保留。请先确认是否有未处理的申请。</p>
          <router-link to="/me/cancel">查看注销条件与验证步骤 ›</router-link>
        </template>
      </section>
    </div>
  </div>
</template>
<script setup>
import { PRIVACY_TITLE, PRIVACY_BOOK } from './privacyContent'
import { inject, ref } from 'vue'
import MobileThemes from './MobileThemes.vue'
import MobileSecurity from './MobileSecurity.vue'
import SignatureManager from '../SignatureManager.vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import PageHead from '@/shared/PageHead.vue'
import ThemePicker from '@/theme/ThemePicker.vue'
import UiIcon from '../UiIcon.vue'
import PersonalNav from '../parts/PersonalNav.vue'
defineProps({ initialTab: { type:String, default:'style' } })
const auth = useAuthStore()
const mobile = inject('mobileAccount', false)
const route = useRoute()
const section = ref(route?.query?.tab === 'security' ? 0 : 1)
const items = [
  {label:'账号与安全',icon:'key'}, {label:'界面风格',icon:'settings'},
  {label:PRIVACY_TITLE,icon:'user'}, {label:'账号注销',icon:'close'}
]
const reduced = ref(document.documentElement.classList.contains('reduce-portal-motion'))
function setMotion(value) {
  document.documentElement.classList.toggle('reduce-portal-motion',value)
  try { localStorage.setItem('ocap_reduce_motion',value?'1':'0') } catch { /* 仅当前页面生效 */ }
}
</script>
