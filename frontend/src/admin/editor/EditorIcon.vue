<template>
  <svg class="editor-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path :d="paths[name] || paths.clear" /></svg>
</template>
<script setup>
defineProps({ name: { type: String, required: true } })
const paths = {
  "undo": "M9 5 4 10l5 5 M4 10h10a6 6 0 0 1 0 12",
  "redo": "m15 5 5 5-5 5 M20 10H10a6 6 0 0 0 0 12",
  "clear": "m4 13 8-9 9 8-8 9H9z M8 9l9 8 M13 21h8",
  "bold": "M7 4h6a4 4 0 0 1 0 8H7V4 M7 12h7a4 4 0 0 1 0 8H7v-8",
  "italic": "M10 4h8 M6 20h8 M14 4l-4 16",
  "underline": "M6 4v8a6 6 0 0 0 12 0V4 M5 21h14",
  "strike": "M18 6c-2-3-11-3-11 2 0 2 2 3 5 4 M6 18c2 3 11 3 11-2 M3 12h18",
  "color": "m5 18 7-15 7 15 M8 12h8 M4 22h16",
  "background": "M3 4h18v16H3z M6 16l3-8 3 8 M7 13h4 M15 7v9h2a3 3 0 1 0-2-5",
  "left": "M3 5h18 M3 10h12 M3 15h18 M3 20h12",
  "center": "M3 5h18 M6 10h12 M3 15h18 M6 20h12",
  "right": "M3 5h18 M9 10h12 M3 15h18 M9 20h12",
  "justify": "M3 5h18 M3 10h18 M3 15h18 M3 20h18",
  "indent": "M3 5h18 M11 10h10 M11 15h10 M3 20h18 M3 9l4 3-4 3",
  "lineHeight": "M10 5h11 M10 12h11 M10 19h11 M4 3v18 M1 6l3-3 3 3 M1 18l3 3 3-3",
  "bullet": "M9 5h12 M9 12h12 M9 19h12 M3 5h1 M3 12h1 M3 19h1",
  "ordered": "M10 5h11 M10 12h11 M10 19h11 M3 3h1v5 M2 11c4-3 4 2 0 5h4 M2 19h3l-2 2h2",
  "quote": "M4 5h6v7H4z M10 12c0 4-2 6-4 7 M15 5h6v7h-6z M21 12c0 4-2 6-4 7",
  "rule": "M3 12h18",
  "emoji": "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M7 9h.5 M16.5 9h.5 M7 14c2 5 8 5 10 0z",
  "image": "M3 3h18v18H3z M3 17l6-7 5 5 3-3 4 5 M16 7h.5",
  "video": "M3 5h12v14H3z M15 10l6-4v12l-6-4",
  "link": "m10 14 4-4 M8 15l-1 1a4 4 0 0 1-6-6l4-4a4 4 0 0 1 6 0 M16 9l1-1a4 4 0 0 1 6 6l-4 4a4 4 0 0 1-6 0",
  "page": "M5 3h14v6 M5 9V3 M5 15v6h14v-6 M2 12h3 M9 12h6 M19 12h3"
}
</script>
<style scoped>
.editor-icon { width: 20px; height: 20px; flex-shrink: 0; display: inline-block; vertical-align: middle; }
</style>
