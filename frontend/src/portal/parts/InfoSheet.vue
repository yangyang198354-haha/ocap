<template>
  <dialog ref="sheet" class="info-sheet" :aria-label="title" @cancel.prevent="$emit('dismiss')" @click.self="$emit('dismiss')">
    <div class="sheet-inner">
      <header><strong>{{ title }}</strong><button type="button" @click="$emit('dismiss')">关闭</button></header>
      <slot />
    </div>
  </dialog>
</template>

<script setup>
import { onMounted, onBeforeUnmount, ref } from 'vue'
defineProps({ title:String })
defineEmits(['dismiss'])
const sheet = ref(null)
const viewport = window.visualViewport
function resize() {
  if (!viewport) return
  sheet.value.style.bottom = Math.max(0, window.innerHeight - viewport.height - viewport.offsetTop) + 'px'
  sheet.value.style.maxHeight = viewport.height * .94 + 'px'
}
onMounted(() => {
  sheet.value.showModal()
  resize()
  viewport?.addEventListener('resize', resize)
  viewport?.addEventListener('scroll', resize)
})
onBeforeUnmount(() => {
  viewport?.removeEventListener('resize', resize)
  viewport?.removeEventListener('scroll', resize)
  sheet.value.close()
})
</script>

<style scoped>
:global(html:has(.info-sheet[open])) { overflow:hidden }
.info-sheet { position:fixed; inset:auto 0 0; width:100%; max-width:540px; max-height:90dvh; margin:0 auto; padding:0; border:none;
  background:var(--surface); color:var(--text); border-radius:var(--panel-radius) var(--panel-radius) 0 0; overscroll-behavior:contain }
.info-sheet::backdrop { background:var(--phone-sheet-backdrop)}
.sheet-inner { padding:8px 16px calc(16px + env(safe-area-inset-bottom)) }
header { display:flex; align-items:center; justify-content:space-between; font-size:17px }
button { border:0; background:none; color:var(--accent-text); min-height:44px; font-size:14px }
</style>
