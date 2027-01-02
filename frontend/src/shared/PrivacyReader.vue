<template>
  <button type="button" class="privacy-link" aria-haspopup="dialog" @click="open">{{ compact ? PRIVACY_BOOK : '阅读' + PRIVACY_BOOK }}</button>
  <dialog v-if="reading" ref="dialog" class="privacy-reader" :aria-label="PRIVACY_TITLE" @close="reading = false">
    <div class="reader-heading">
      <div>
        <h2>{{ PRIVACY_TITLE }}</h2>
        <small>赛博红枫 · 版本 {{ PRIVACY_VERSION }}</small>
      </div>
      <button type="button" autofocus class="reader-close" aria-label="关闭隐私保护" @click="dialog.close()">关闭</button>
    </div>
    <section v-for="section in PRIVACY_SECTIONS" :key="section.title">
      <h3>{{ section.title }}</h3>
      <p>{{ section.text }}</p>
    </section>
  </dialog>
</template>

<script setup>
import { nextTick, ref } from 'vue'
import { PRIVACY_BOOK, PRIVACY_TITLE, PRIVACY_VERSION, PRIVACY_SECTIONS } from '@/portal/me/privacyContent'

defineProps({ compact: Boolean })
const dialog = ref(null)
const reading = ref(false)
async function open() {
  reading.value = true
  await nextTick()
  dialog.value?.showModal()
}
</script>

<style scoped>
.privacy-link, .reader-close {
  border: 0; padding: 0; background: transparent; font: inherit; cursor: pointer;
  color: var(--accent-text, var(--accent)); min-height: 32px;
}
.privacy-link:hover, .reader-close:hover { text-decoration: underline; text-underline-offset: 3px }
dialog.privacy-reader {
  box-sizing: border-box; width: min(92vw, 640px); max-height: 85vh; max-height: 85dvh;
  margin: auto; padding: 0 clamp(16px, 4vw, 28px) 24px; overflow: auto; overscroll-behavior: contain;
  border: 1px solid var(--line); border-radius: var(--radius-md, 12px);
  background: var(--surface, var(--bg)); color: var(--text); text-align: left;
  font-size: 14px; line-height: 1.8; white-space: normal; overflow-wrap: anywhere;
}
.privacy-reader::backdrop { background: var(--el-overlay-color-lighter) }
.reader-heading {
  display: flex; justify-content: space-between; align-items: center; position: sticky; top: 0;
  padding: 16px 0 12px; background: var(--surface, var(--bg)); border-bottom: 1px solid var(--line);
}
.reader-heading h2 { margin: 0; font-size: 20px }
.reader-heading small { color: var(--muted) }
.reader-close { min-width: 44px; min-height: 44px }
.privacy-reader h3 { font-size: 16px; margin: 18px 0 4px }
.privacy-reader p { margin: 0; line-height: 1.85 }
</style>
