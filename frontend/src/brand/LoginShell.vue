<template>
  <div class="maple-login" :class="{ 'admin-login-shell': admin }" :data-theme="key">
    <div class="login-art" :class="'login-art--' + key" aria-hidden="true">
      <picture>
        <source :media="WIDE_QUERY" :srcset="desktop[key]" />
        <img class="landscape" :src="portrait[key]" fetchpriority="high" alt="">
      </picture>
      <div v-if="!wide && !admin && !terminal" class="login-land"><img :src="portrait[key]" alt=""></div>
      <div v-if="!wide && !admin && terminal" class="login-rain">
        <i v-for="i in 13" :key="i" :style="{ left: (i * 7.5 - 5) + '%', animationDelay: -(i * 3.23 % 9) + 's' }">0110100101100101101</i>
      </div>
      <div class="login-brand">
        <CyberMaple class="leaf" :theme="key" />
        <img class="wordmark" :src="marks[key]" alt="赛博红枫 CYBER MAPLE" />
        <span v-if="wide" class="login-tag">{{ admin ? '社区事务，有序共建。' : '科技驱动社区发展' }}</span>
        <strong v-else-if="!admin">{{ terminal ? '> 欢迎接入_' : '欢迎回家' }}</strong>
      </div>
    </div>
    <section class="login-panel" aria-label="赛博红枫">
      <h1 v-if="!admin" class="auth-brand brand-wordmark"><BrandWordmark /></h1>
      <div class="login-content">
        <header v-if="wide || admin">
          <small>{{ admin ? 'ADMINISTRATOR ACCESS' : terminal ? 'IDENTITY VERIFICATION' : 'WELCOME TO CYBER MAPLE' }}</small>
          <h1 v-if="admin" id="admin-login-heading">管理后台登录</h1>
          <h2 v-else>{{ terminal ? '欢迎接入' : '欢迎回家' }}</h2>
          <p>{{ admin ? '使用管理员账号进入社区管理平台。' : terminal ? '验证身份，连接你的社区空间。' : '登录你的社区，连接每一份关心。' }}</p>
        </header>
        <slot />
        <router-link v-if="admin" to="/" class="portal-link">← 返回用户登录</router-link>
      </div>
      <a class="login-icp" href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">蜀ICP备2026035823号-4</a>
    </section>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useThemeStore } from '@/theme/store'
import { useAdminThemeStore } from '@/theme/adminStore'
import { WIDE_QUERY } from '@/layout/useBreakpoint'
import BrandWordmark from './BrandWordmark.vue'
import CyberMaple from './CyberMaple.vue'
import neon from './desktop/neon.jpg'
import bento from './desktop/bento.jpg'
import terminalArt from './desktop/terminal.jpg'
import neonPortrait from '../../../miniprogram/static/login/neon-portrait.jpg'
import bentoPortrait from '../../../miniprogram/static/login/bento-portrait.jpg'
import terminalPortrait from '../../../miniprogram/static/login/terminal-portrait.jpg'
import neonMark from '../../../miniprogram/static/login/neon-wordmark.png'
import bentoMark from '../../../miniprogram/static/login/bento-wordmark.png'
import terminalMark from '../../../miniprogram/static/login/terminal-wordmark.png'

const props = defineProps({ surface: { type: String, required: true }, wide: Boolean })
const admin = props.surface === 'admin'
const store = admin ? useAdminThemeStore() : useThemeStore()
const key = computed(() => store.current)
const terminal = computed(() => key.value === 'terminal')
const desktop = { neon, bento, terminal: terminalArt }
const portrait = { neon: neonPortrait, bento: bentoPortrait, terminal: terminalPortrait }
const marks = { neon: neonMark, bento: bentoMark, terminal: terminalMark }
</script>
<style src="./maple-login.css"></style>
