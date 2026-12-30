<!-- MOD-301 / IFC-452：Web 隐私保护页面，与小程序共用同一版本说明。 -->
<template>
  <div class="page">
    <PersonalNav v-if="!mobile" />
    <small v-if="mobile" class="muted">赛博红枫 · 版本 {{ PRIVACY_VERSION }}</small>
    <PageHead v-else :title="PORTAL_USER_TITLES.privacy" :description="`赛博红枫 · 版本 ${PRIVACY_VERSION}`" />
    <div v-for="section in PRIVACY_SECTIONS" :key="section.title" class="card">
      <h2 class="privacy-title">{{ section.title }}</h2>
      <p class="privacy-copy">{{ section.text }}</p>
    </div>
  </div>
</template>

<script setup>
import { inject } from 'vue'
const mobile = inject('mobileAccount', false)
import PersonalNav from '../parts/PersonalNav.vue'
import PageHead from '@/shared/PageHead.vue'
import { PORTAL_USER_TITLES } from '@/layout/menus'
import { PRIVACY_SECTIONS, PRIVACY_VERSION } from './privacyContent'
</script>

<style scoped>
.privacy-title { margin: 0; font-size: 16px; line-height: 1.5; }
.privacy-copy { margin-top: 8px; font-size: 14px; line-height: 1.9; color: var(--text); overflow-wrap: break-word; }
</style>
