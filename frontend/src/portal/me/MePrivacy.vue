<!-- MOD-301 / IFC-452：Web 隐私保护指引只读展示，与小程序同版本（REQ-FUNC-419） -->
<template>
  <div class="page">
    <PageHead title="隐私保护指引" :description="`赛博@红枫岭 · 版本 ${PRIVACY_VERSION}`" />
    <div v-for="section in PRIVACY_SECTIONS" :key="section.title" class="card">
      <h2 class="privacy-title">{{ section.title }}</h2>
      <p class="privacy-copy">{{ section.text }}</p>
    </div>
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import { PRIVACY_SECTIONS, PRIVACY_VERSION } from './privacyContent'
</script>

<style scoped>
.privacy-title { margin: 0; font-size: 16px; line-height: 1.5; }
.privacy-copy { margin-top: 8px; font-size: 14px; line-height: 1.9; color: var(--text); overflow-wrap: break-word; }
</style>
