<template>
  <div class="preview-blocks">
    <template v-for="(block, index) in blocks" :key="index">
      <div v-if="block.type === 'paragraph' || block.type === 'heading'"
           :class="{ 'preview-paragraph': block.type === 'paragraph', 'first-line-indent': block.firstLineIndent === true }"
           :style="{ textAlign: block.align, lineHeight: block.lh }">
        <span v-for="(inline, i) in block.inlines" :key="i" :style="inlineStyle(inline, block)">{{ inline.text }}</span>
      </div>
      <div v-else-if="block.type === 'bullet_list' || block.type === 'ordered_list'">
        <div v-for="(item, i) in block.items" :key="i" class="preview-list">
          <span>{{ block.type === 'ordered_list' ? `${(block.start || 1) + i}.` : '•' }}</span>
          <ContentPreviewBlocks :blocks="item" />
        </div>
      </div>
      <blockquote v-else-if="block.type === 'quote'">
        <ContentPreviewBlocks :blocks="block.children" />
      </blockquote>
      <hr v-else-if="block.type === 'hr'" />
      <img v-else-if="block.type === 'image'" :src="block.src" :alt="block.alt || ''" />
      <video v-else-if="block.type === 'video'" :src="block.src" controls playsinline />
    </template>
  </div>
</template>

<script setup>
defineProps({ blocks: { type: Array, default: () => [] } })

function inlineStyle(inline, block) {
  const decorations = []
  if (inline.underline || inline.href) decorations.push('underline')
  if (inline.strike) decorations.push('line-through')
  return {
    fontWeight: inline.bold || block.level ? '700' : undefined,
    fontStyle: inline.italic ? 'italic' : undefined,
    textDecoration: decorations.join(' '),
    color: inline.color,
    backgroundColor: inline.bg,
    fontSize: block.level ? `${26 - block.level * 2}px` : inline.size ? `${inline.size}px` : undefined,
    lineHeight: inline.lh
  }
}
</script>

<style scoped>
.preview-blocks { font-size: 15px; line-height: 1.8; white-space: pre-wrap; }
.preview-paragraph { margin-bottom: 6px; }
.first-line-indent { text-indent: 2em; }
.preview-list { display: flex; gap: 4px; }
blockquote { margin: 0; padding-inline-start: 8px; border-inline-start: 3px solid var(--line); }
hr { margin-block: 12px; border-width: 0; border-top: 1px solid var(--line); }
img, video { display: block; width: 100%; margin-block: 8px; }
</style>
